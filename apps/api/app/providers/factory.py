import logging
import os
from pathlib import Path
from typing import Dict

from app.core.config import Settings, REPOSITORY_ROOT
from app.providers.base import LLMProvider
from app.providers.deterministic import DeterministicProvider
from app.agent.routing.router import ModelRouter
from app.agent.routing.models import ModelProfile, StructuredOutputMode, CostClass, ModelRole, RoleModelPolicy
from app.agent.routing.adapters import NvidiaProvider
from app.agent.routing.g4_policy_builder import load_g4_policy
from app.providers.routed import RoleRoutedProvider
from app.agent.routing.policy import RoleModelPolicyValidator

logger = logging.getLogger("app.providers.factory")

ROUTING_POLICY_FILE = "routing_policy_live_v2.json"


class ProviderConfigurationError(RuntimeError):
    """Live mode was requested but cannot be configured. Never silently replaced by a mock."""


def create_provider(settings: Settings) -> LLMProvider:
    """Select the inference provider.

    * ``SWANEETI_E2E_MODE=deterministic`` or ``LEGAL_AGENT_PROVIDER=deterministic``: the
      deterministic test provider (explicit opt-in only).
    * ``nvidia`` or ``auto`` with a key: the role-routed free NVIDIA provider.
    * ``auto`` without a key: a provider that fails every call with a clear configuration
      error, so live mode never presents mocked legal analysis as real research.
    """
    if os.getenv("SWANEETI_E2E_MODE") == "deterministic":
        return DeterministicProvider()
    mode = settings.legal_agent_provider.lower()
    if mode == "deterministic":
        return DeterministicProvider()
    if settings.nvidia_api_key or os.getenv("NVIDIA_API_KEY"):
        return build_routed_provider(settings)
    return UnconfiguredProvider()


class UnconfiguredProvider(LLMProvider):
    async def structured(self, *, system_prompt, user_prompt, schema, role=None):
        from app.agent.routing.provider import ProviderException
        from app.agent.routing.models import FailureType
        raise ProviderException(FailureType.AUTHENTICATION, "NVIDIA_API_KEY is not configured; live inference is unavailable.")


def build_profiles() -> Dict[str, ModelProfile]:
    """Free NVIDIA Build endpoints, live-benchmarked (see docs/benchmarks/).

    Reasoning ("thinking") is disabled for every profile: with it enabled the Nemotron
    endpoints spent the entire 4096-token budget on hidden reasoning, returned
    finish_reason=length and no final JSON (live benchmark, 2026-12-12).
    """
    common = dict(provider="nvidia", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE,
                  free_endpoint_verified=True, free_endpoint_verified_at="2026-12-12", timeout_connect=10.0, timeout_write=20.0, timeout_pool=10.0)
    return {
        "nemotron_3_5_super_vl": ModelProfile(profile_id="nemotron_3_5_super_vl", model_id="nvidia/nemotron-3.5-super-vl-120b-a12b",
                                              timeout_read=75.0, max_attempts=2, max_output_tokens=4096, metadata={"thinking": False}, **common),
        "nemotron_3_5_lightning": ModelProfile(profile_id="nemotron_3_5_lightning", model_id="nvidia/nemotron-3.5-lightning-30b-a3b",
                                               timeout_read=60.0, max_attempts=1, max_output_tokens=4096, metadata={"thinking": False}, **common),
        "nemotron_3_ultra": ModelProfile(profile_id="nemotron_3_ultra", model_id="nvidia/nemotron-3-ultra-550b-a55b",
                                         timeout_read=120.0, max_attempts=1, max_output_tokens=6144, metadata={"thinking": False}, **common),
        "minimax_m3_1_flash": ModelProfile(profile_id="minimax_m3_1_flash", model_id="minimaxai/minimax-m3.1-flash",
                                           timeout_read=75.0, max_attempts=1, max_output_tokens=6144, metadata={}, **common),
    }


def policy_path() -> str:
    for candidate in (REPOSITORY_ROOT / "config" / ROUTING_POLICY_FILE, Path(ROUTING_POLICY_FILE)):
        if candidate.exists():
            return str(candidate)
    raise ProviderConfigurationError(f"Routing policy {ROUTING_POLICY_FILE} not found.")


def build_routed_provider(settings: Settings, policies: Dict[ModelRole, RoleModelPolicy] | None = None) -> RoleRoutedProvider:
    providers = {"nvidia": NvidiaProvider(api_key=settings.nvidia_api_key or os.getenv("NVIDIA_API_KEY", ""), base_url=settings.nvidia_base_url)}
    profiles = build_profiles()
    if policies is None:
        config = load_g4_policy(policy_path())
        RoleModelPolicyValidator(config, profiles).validate()  # fails closed on paid/unverified/vetoed routes
        policies = config.policies
    router = ModelRouter(providers=providers, profiles=profiles, policies=policies, role_deadline_seconds=settings.role_deadline_seconds)
    return RoleRoutedProvider(router=router)


def build_single_profile_provider(settings: Settings, profile_id: str) -> RoleRoutedProvider:
    """Every role routed to one profile without fallback (benchmarking only)."""
    policies = {role: RoleModelPolicy(role=role, primary_profile_id=profile_id) for role in ModelRole}
    return build_routed_provider(settings, policies=policies)
