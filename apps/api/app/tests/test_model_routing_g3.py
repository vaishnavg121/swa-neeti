import pytest
import asyncio
from typing import Optional
from pydantic import BaseModel
from app.agent.routing.models import ModelRole, ModelProfile, CostClass, RoleModelPolicy, StructuredOutputMode, FailureType
from app.agent.routing.provider import ProviderException
from app.agent.routing.adapters import MockProvider
from app.agent.routing.router import ModelRouter
from app.agent.routing.policy import RoleModelPolicyValidator, RoutingPolicyConfig, RoleSafetyVeto, PolicyValidationError
from app.agent.routing.g3_policy_builder import load_g3_policy

class DummySchema(BaseModel):
    extracted_value: str

@pytest.mark.asyncio
async def test_circuit_breaker_opens():
    provider = MockProvider(mock_responses={"DummySchema": {"extracted_value": "success"}}) 
    profiles = {
        "mock_primary": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_primary", provider="mock", model_id="m1", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, max_attempts=1),
        "mock_fallback": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="mock_fallback", provider="mock", model_id="m2", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, max_attempts=1)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="mock_primary", fallback_profile_ids=["mock_fallback"])
    }
    router = ModelRouter({"mock": provider}, profiles, policies)
    
    # Directly open circuit for mock_primary
    router.breakers["mock_primary"].record_failure()
    router.breakers["mock_primary"].record_failure()
    router.breakers["mock_primary"].record_failure()
            
    result, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "test", DummySchema)
    
    assert record.fallback_used is True
    assert record.provider == "mock"
    assert record.model == "m2"

def test_policy_validator_rejects_vetoed_profile():
    profiles = {
        "qwen": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="qwen", provider="openrouter", model_id="qwen", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA),
        "gemini": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="gemini", provider="google", model_id="gemini", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA)
    }
    
    vetoes = [
        RoleSafetyVeto(role=ModelRole.LEGAL_PROPOSITION_EXTRACTION, profile_id="qwen", reason="Fabrication", benchmark_version="v1", severity="HIGH")
    ]
    
    policies = {
        ModelRole.LEGAL_PROPOSITION_EXTRACTION: RoleModelPolicy(
            role=ModelRole.LEGAL_PROPOSITION_EXTRACTION,
            primary_profile_id="qwen",
            fallback_profile_ids=["gemini"]
        )
    }
    
    config = RoutingPolicyConfig(version="v1", policies=policies, vetoes=vetoes)
    validator = RoleModelPolicyValidator(config, profiles)
    
    with pytest.raises(PolicyValidationError) as exc_info:
        validator.validate()
        
    assert "Safety veto violation" in str(exc_info.value)

def test_policy_validator_rejects_random_free_router():
    profiles = {
        "bad_profile": ModelProfile(cost_class=CostClass.FREE, free_endpoint_verified=True, profile_id="bad_profile", provider="openrouter/free", model_id="openrouter/free", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA)
    }
    policies = {
        ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="bad_profile")
    }
    config = RoutingPolicyConfig(version="v1", policies=policies)
    validator = RoleModelPolicyValidator(config, profiles)
    
    with pytest.raises(PolicyValidationError):
        validator.validate()

def test_g3_manifest_conversion():
    import os
    manifest_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "config", "history_role_model_selection_g2.json")
    config = load_g3_policy(manifest_path)
    assert config.version == "routing_policy_g3_v1"
    assert config.policies[ModelRole.ISSUE_SPOTTING].primary_profile_id == "qwen3_235b_instruct"
    assert config.policies[ModelRole.PRIMARY_ARGUMENT_GENERATION].primary_profile_id == "nemotron_3_ultra"
    assert config.policies[ModelRole.LEGAL_PROPOSITION_EXTRACTION].primary_profile_id == "gemini_3_1_pro"
    
    vetoes = config.vetoes
    assert any(v.profile_id == "qwen3_235b_instruct" and v.role == ModelRole.LEGAL_PROPOSITION_EXTRACTION for v in vetoes)
    assert any(v.profile_id == "nemotron_3_ultra" and v.role == ModelRole.PRELIMINARY_SYNTHESIS for v in vetoes)

def test_role_coverage_audit():
    import os
    manifest_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "config", "history_role_model_selection_g2.json")
    config = load_g3_policy(manifest_path)
    # The historical G2 manifest predates the follow-up role; the live policy must cover every role.
    for role in ModelRole:
        if role is ModelRole.FOLLOW_UP_RESPONSE:
            continue
        assert role in config.policies


def test_live_routing_policy_covers_every_role_without_ultra_synthesis():
    from app.agent.routing.g4_policy_builder import load_g4_policy
    from app.providers.factory import build_profiles, policy_path
    config = load_g4_policy(policy_path())
    profiles = build_profiles()
    for role in ModelRole:
        policy = config.policies[role]
        assert policy.primary_profile_id in profiles
        for fallback in policy.fallback_profile_ids:
            assert fallback in profiles
    synthesis = config.policies[ModelRole.PRELIMINARY_SYNTHESIS]
    assert "nemotron_3_ultra" not in [synthesis.primary_profile_id, *synthesis.fallback_profile_ids]
