import pytest
import asyncio
from pydantic import BaseModel
from app.agent.routing.models import ModelRole, ModelProfile, CostClass, RoleModelPolicy, StructuredOutputMode, FailureType
from app.agent.routing.provider import ProviderException
from app.agent.routing.adapters import MockProvider
from app.agent.routing.router import ModelRouter
from app.agent.routing.benchmark import RoleBenchmarkHarness

class DummySchema(BaseModel):
    extracted_value: str

@pytest.fixture
def mock_router():
    provider = MockProvider(mock_responses={"DummySchema": {"extracted_value": "success"}})
    profiles = {
        "mock_primary": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_primary", provider="mock", model_id="m1", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, max_attempts=2),
        "mock_fallback": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_fallback", provider="mock", model_id="m2", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="mock_primary", fallback_profile_ids=["mock_fallback"])
    }
    return ModelRouter({"mock": provider}, profiles, policies)

@pytest.mark.asyncio
async def test_router_success(mock_router):
    result, record = await mock_router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    assert result.extracted_value == "success"
    assert record.status == "SUCCESS"
    assert record.fallback_used is False
    assert record.validation_status == "VALID"

@pytest.mark.asyncio
async def test_router_fallback_on_schema_failure():
    # Primary profile returns bad data
    provider = MockProvider(mock_responses={"DummySchema": {"wrong_key": "data"}}) 
    profiles = {
        "mock_primary": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_primary", provider="mock", model_id="m1", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, max_attempts=1),
        "mock_fallback": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_fallback", provider="mock", model_id="m2", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, max_attempts=1)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="mock_primary", fallback_profile_ids=["mock_fallback"])
    }
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    result, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    # Both fail schema validation, exhaust
    assert result is None
    assert record.status == "EXHAUSTED"
    assert record.fallback_used is True

@pytest.mark.asyncio
async def test_router_rate_limit_retry():
    provider = MockProvider(mock_responses={"DummySchema": {"extracted_value": "success"}})
    profiles = {
        "mock_primary": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_primary", provider="mock", model_id="m1", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, max_attempts=2),
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="mock_primary", fallback_profile_ids=[])
    }
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    # We pass 'sim_rate_limit' to trigger the exception, but since it's hardcoded to always throw on that string, 
    # it will exhaust the 2 attempts and fail. We just test that the retry logic fires.
    result, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "sim_rate_limit", DummySchema)
    assert record.attempts == 2
    assert record.status == "EXHAUSTED"

def test_benchmark_harness():
    # Synchronous test of model layout
    harness = RoleBenchmarkHarness(None, "mock_primary")
    result = asyncio.run(harness.run_benchmark())
    assert result.safety_metrics["fabricated_fact_ids"] == 0
    assert result.structured_output_metrics["first_pass_schema_success_rate"] == 0.0


