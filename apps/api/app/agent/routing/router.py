import asyncio
from typing import Dict, Any, Type, TypeVar, Tuple, Optional
from pydantic import BaseModel, ValidationError
from .models import ModelRole, ModelProfile, RoleModelPolicy, FailureType, ModelCallRecord, StructuredOutputRepairPolicy
from .provider import ReasoningProvider, ProviderException
from .circuit_breaker import CircuitBreaker, CircuitState
import datetime

T = TypeVar('T', bound=BaseModel)

class ModelRouter:
    def __init__(self, providers: Dict[str, ReasoningProvider], profiles: Dict[str, ModelProfile], policies: Dict[ModelRole, RoleModelPolicy]):
        self.providers = providers
        self.profiles = profiles
        self.policies = policies
        self.call_records = []
        self.breakers: Dict[str, CircuitBreaker] = {pid: CircuitBreaker() for pid in profiles.keys()}

    async def execute_structured(self, role: ModelRole, prompt: str, schema: Type[T]) -> Tuple[Optional[T], ModelCallRecord]:
        policy = self.policies.get(role)
        if not policy:
            raise ValueError(f"No policy configured for role {role.value}")
            
        profiles_to_try = [policy.primary_profile_id] + policy.fallback_profile_ids
        
        record = ModelCallRecord(
            role=role, provider="", model="", started_at=datetime.datetime.now().isoformat(), status="STARTED", validation_status="PENDING"
        )
        
        for idx, profile_id in enumerate(profiles_to_try):
            profile = self.profiles.get(profile_id)
            if not profile or not profile.enabled:
                continue
                
            breaker = self.breakers[profile_id]
            if not breaker.can_execute():
                if idx == 0:
                    record.fallback_used = True
                continue 
                
            provider = self.providers.get(profile.provider)
            if not provider:
                continue
                
            record.provider = profile.provider
            record.model = profile.model_id
            
            attempts = 0
            while attempts < profile.max_attempts:
                attempts += 1
                record.attempts = attempts
                try:
                    response = await provider.generate_structured(profile, prompt, schema)
                    record.latency_ms = response.latency_ms
                    record.input_tokens = response.input_tokens
                    record.output_tokens = response.output_tokens
                    
                    try:
                        parsed = schema(**response.structured_data) if response.structured_data else schema.model_validate_json(response.raw_content)
                        record.status = "SUCCESS"
                        record.validation_status = "VALID"
                        if idx > 0:
                            record.fallback_used = True
                        self.call_records.append(record)
                        breaker.record_success()
                        return parsed, record
                    except ValidationError as ve:
                        record.validation_status = "SCHEMA_FAILURE"
                        record.repair_policy = StructuredOutputRepairPolicy(repair_attempted=True, repair_succeeded=False)
                        breaker.record_failure()
                        raise ProviderException(FailureType.SCHEMA_VALIDATION_FAILURE, str(ve))
                        
                except ProviderException as pe:
                    breaker.record_failure()
                    if pe.failure_type in [FailureType.AUTHENTICATION, FailureType.SCHEMA_VALIDATION_FAILURE]:
                        record.status = f"FAILED_{pe.failure_type.value}"
                        break 
                    elif pe.failure_type == FailureType.RATE_LIMIT and pe.retry_after > 0:
                        await asyncio.sleep(pe.retry_after)
                    else:
                        await asyncio.sleep(0.01)
                        
            record.fallback_used = True
            
        record.status = "EXHAUSTED"
        self.call_records.append(record)
        return None, record
