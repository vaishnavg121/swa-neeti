import asyncio
import logging
from typing import Dict, Any, Type, TypeVar, Tuple, Optional
from uuid import UUID
from pydantic import BaseModel, ValidationError
from .models import ModelRole, ModelProfile, RoleModelPolicy, FailureType, ModelCallRecord, StructuredOutputRepairPolicy
from .provider import ReasoningProvider, ProviderException
from .circuit_breaker import CircuitBreaker, CircuitState
import datetime

logger = logging.getLogger("app.agent.routing")

T = TypeVar('T', bound=BaseModel)

class ModelRouter:
    def __init__(self, providers: Dict[str, ReasoningProvider], profiles: Dict[str, ModelProfile], policies: Dict[ModelRole, RoleModelPolicy]):
        self.providers = providers
        self.profiles = profiles
        self.policies = policies
        self.call_records = []
        self.breakers: Dict[str, CircuitBreaker] = {pid: CircuitBreaker() for pid in profiles.keys()}

    async def execute_structured(self, role: ModelRole, prompt: str, schema: Type[T],
                                 analysis_run_id: Optional[UUID] = None) -> Tuple[Optional[T], ModelCallRecord]:
        policy = self.policies.get(role)
        if not policy:
            raise ValueError(f"No policy configured for role {role.value}")
            
        profiles_to_try = [policy.primary_profile_id] + policy.fallback_profile_ids
        
        record = ModelCallRecord(
            analysis_run_id=analysis_run_id,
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
                    logger.info(f"[ROUTING_ATTEMPT] role={role.value} model={profile.model_id} attempt={attempts}/{profile.max_attempts} timeout_read={profile.timeout_read}s")
                    response = await provider.generate_structured(profile, prompt, schema)
                    record.latency_ms = response.latency_ms
                    record.input_tokens = response.input_tokens
                    record.output_tokens = response.output_tokens
                    record.finish_reason = response.finish_reason
                    record.truncated = bool(response.truncated)
                    
                    # A truncated response (model hit token limit) is incomplete;
                    # treat as retryable rather than a hard schema failure so the
                    # same model (or a fallback) can be tried again.
                    if response.truncated:
                        record.validation_status = "TRUNCATED"
                        breaker.record_failure()
                        logger.warning(f"[ROUTING_TRUNCATED] role={role.value} model={profile.model_id} attempt={attempts} output truncated")
                        raise ProviderException(FailureType.PROVIDER_ERROR, "Model output truncated before completion")
                    
                    try:
                        parsed = schema(**response.structured_data) if response.structured_data else schema.model_validate_json(response.raw_content)
                        record.status = "SUCCESS"
                        record.validation_status = "VALID"
                        if idx > 0:
                            record.fallback_used = True
                        self.call_records.append(record)
                        breaker.record_success()
                        logger.info(f"[ROUTING_SUCCESS] role={role.value} model={profile.model_id} latency_ms={record.latency_ms} attempts={attempts} fallback={record.fallback_used}")
                        return parsed, record
                    except ValidationError as ve:
                        record.validation_status = "SCHEMA_FAILURE"
                        record.repair_policy = StructuredOutputRepairPolicy(repair_attempted=True, repair_succeeded=False)
                        breaker.record_failure()
                        logger.warning(f"[ROUTING_SCHEMA_ERROR] role={role.value} model={profile.model_id} attempt={attempts} error={ve}")
                        raise ProviderException(FailureType.SCHEMA_VALIDATION_FAILURE, str(ve))
                        
                except ProviderException as pe:
                    breaker.record_failure()
                    logger.warning(f"[ROUTING_PROVIDER_ERROR] role={role.value} model={profile.model_id} attempt={attempts} failure_type={pe.failure_type.value} error={pe}")
                    if pe.failure_type == FailureType.AUTHENTICATION:
                        record.status = f"FAILED_{pe.failure_type.value}"
                        break 
                    elif attempts >= profile.max_attempts and pe.failure_type == FailureType.SCHEMA_VALIDATION_FAILURE:
                        record.status = f"FAILED_{pe.failure_type.value}"
                        break 
                    elif pe.failure_type == FailureType.RATE_LIMIT and pe.retry_after > 0:
                        await asyncio.sleep(pe.retry_after)
                    else:
                        await asyncio.sleep(0.01)
                        
            record.fallback_used = True
            
        record.status = "EXHAUSTED"
        logger.error(f"[ROUTING_EXHAUSTED] role={role.value} all profiles exhausted.")
        self.call_records.append(record)
        return None, record
