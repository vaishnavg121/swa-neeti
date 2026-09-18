import pytest
import asyncio
from typing import Optional, Any
from app.agent.routing.router import ModelRouter
from app.agent.routing.models import ModelRole, ModelProfile, RoleModelPolicy, FailureType, CostClass, StructuredOutputMode
from app.agent.routing.provider import ReasoningProvider, ProviderResponse, ProviderException
from pydantic import BaseModel

class DummySchema(BaseModel):
    value: str

class MockTimeoutProvider(ReasoningProvider):
    def __init__(self, failure_sequence):
        self.failure_sequence = failure_sequence
        self.call_count = 0
        
    async def generate_text(self, profile: ModelProfile, prompt: str) -> ProviderResponse: pass
    async def check_health(self) -> bool: return True

    async def generate_structured(self, profile: ModelProfile, prompt: str, schema: Any) -> ProviderResponse:
        seq_idx = min(self.call_count, len(self.failure_sequence) - 1)
        action = self.failure_sequence[seq_idx]
        self.call_count += 1
        
        if action == "TIMEOUT":
            raise ProviderException(FailureType.TIMEOUT, "Mock timeout")
        elif action == "RATE_LIMIT":
            raise ProviderException(FailureType.RATE_LIMIT, "Mock rate limit", retry_after=0.01)
        elif action == "AUTH_FAIL":
            raise ProviderException(FailureType.AUTHENTICATION, "Mock auth fail")
        elif action == "SUCCESS":
            return ProviderResponse(
                raw_content='{"value": "success"}',
                structured_data={"value": "success"},
                latency_ms=10,
                attempt_count=1,
                provider_id=profile.provider,
                model_id=profile.model_id
            )

@pytest.mark.asyncio
async def test_read_timeout_classified_correctly():
    profiles = {
        "m1": ModelProfile(profile_id="m1", provider="mock", model_id="m1", cost_class=CostClass.FREE, structured_output_mode=StructuredOutputMode.JSON_OBJECT, max_attempts=1)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="m1")
    }
    
    # 1 timeout, then exhausted
    provider = MockTimeoutProvider(["TIMEOUT"])
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    resp, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    
    assert resp is None
    assert record.status == "EXHAUSTED"

@pytest.mark.asyncio
async def test_read_timeout_then_success_retry():
    profiles = {
        "m1": ModelProfile(profile_id="m1", provider="mock", model_id="m1", cost_class=CostClass.FREE, structured_output_mode=StructuredOutputMode.JSON_OBJECT, max_attempts=3)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="m1")
    }
    
    # 1 timeout, then success (retry on same model)
    provider = MockTimeoutProvider(["TIMEOUT", "SUCCESS"])
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    resp, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    
    assert resp is not None
    assert resp.value == "success"
    assert record.status == "SUCCESS"
    assert record.attempts == 2
    assert record.fallback_used is False

@pytest.mark.asyncio
async def test_read_timeout_repeated_fallback_attempted():
    profiles = {
        "m1": ModelProfile(profile_id="m1", provider="mock", model_id="m1", cost_class=CostClass.FREE, structured_output_mode=StructuredOutputMode.JSON_OBJECT, max_attempts=2),
        "m2": ModelProfile(profile_id="m2", provider="mock", model_id="m2", cost_class=CostClass.FREE, structured_output_mode=StructuredOutputMode.JSON_OBJECT, max_attempts=1)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(
            role=ModelRole.ISSUE_SPOTTING, 
            primary_profile_id="m1",
            fallback_profile_ids=["m2"]
        )
    }
    
    # m1 times out 2 times, falls back to m2 which succeeds
    provider = MockTimeoutProvider(["TIMEOUT", "TIMEOUT", "SUCCESS"])
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    resp, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    
    assert resp is not None
    assert resp.value == "success"
    assert record.status == "SUCCESS"
    assert record.fallback_used is True
    assert record.model == "m2"
    assert provider.call_count == 3

@pytest.mark.asyncio
async def test_all_fallbacks_timeout_exhausted():
    profiles = {
        "m1": ModelProfile(profile_id="m1", provider="mock", model_id="m1", cost_class=CostClass.FREE, structured_output_mode=StructuredOutputMode.JSON_OBJECT, max_attempts=1),
        "m2": ModelProfile(profile_id="m2", provider="mock", model_id="m2", cost_class=CostClass.FREE, structured_output_mode=StructuredOutputMode.JSON_OBJECT, max_attempts=1)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(
            role=ModelRole.ISSUE_SPOTTING, 
            primary_profile_id="m1",
            fallback_profile_ids=["m2"]
        )
    }
    
    provider = MockTimeoutProvider(["TIMEOUT", "TIMEOUT"])
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    resp, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    
    assert resp is None
    assert record.status == "EXHAUSTED"
    assert provider.call_count == 2
