import logging
import os
from pathlib import Path
from typing import Dict

from app.core.config import Settings, REPOSITORY_ROOT
from app.legal.embeddings import cloudflare_base_url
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
# Written from a benchmark run on Cloudflare. Until it exists, the cloudflare mode does not start.
CLOUDFLARE_POLICY_FILE = "routing_policy_cloudflare_v1.json"


class ProviderConfigurationError(RuntimeError):
    """Live mode was requested but cannot be configured. Never silently replaced by a mock."""


def create_provider(settings: Settings) -> LLMProvider:
    """Select the inference provider.

    * ``SWANEETI_E2E_MODE=deterministic`` or ``LEGAL_AGENT_PROVIDER=deterministic``: the
      deterministic test provider (explicit opt-in only).
    * ``cloudflare``: the role-routed Cloudflare Workers AI provider, for public deployments.
    * ``nvidia`` or ``auto`` with a key: the role-routed free NVIDIA provider.
    * ``auto`` without a key: a provider that fails every call with a clear configuration
      error, so live mode never presents mocked legal analysis as real research.
    """
    if os.getenv("SWANEETI_E2E_MODE") == "deterministic":
        return DeterministicProvider()
    mode = settings.legal_agent_provider.lower()
    if mode == "deterministic":
        return DeterministicProvider()
    if mode == "cloudflare":
        return build_routed_provider(settings, policy_file=CLOUDFLARE_POLICY_FILE)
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
        **_cloudflare_profiles(),
    }


def _cloudflare_profiles() -> Dict[str, ModelProfile]:
    """Workers AI models inside the free daily allowance. On the free plan requests past the
    allowance fail instead of being billed. None is approved for use before it is benchmarked."""
    common = dict(provider="cloudflare", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE,
                  timeout_connect=10.0, timeout_write=20.0, timeout_pool=10.0, timeout_read=90.0, max_attempts=2, max_output_tokens=4096)
    return {
        "cf_gpt_oss_120b": ModelProfile(profile_id="cf_gpt_oss_120b", model_id="@cf/openai/gpt-oss-120b", metadata={"reasoning_effort": "low"}, **common),
        "cf_gemma_4_26b": ModelProfile(profile_id="cf_gemma_4_26b", model_id="@cf/google/gemma-4-26b-a4b-it", metadata={"thinking": False}, **common),
        "cf_glm_4_7_flash": ModelProfile(profile_id="cf_glm_4_7_flash", model_id="@cf/zai-org/glm-4.7-flash", metadata={"thinking": False}, **common),
        "cf_qwen3_30b": ModelProfile(profile_id="cf_qwen3_30b", model_id="@cf/qwen/qwen3-30b-a3b-fp8", metadata={"thinking": False}, **common),
    }


def policy_path(name: str = ROUTING_POLICY_FILE) -> str:
    for candidate in (REPOSITORY_ROOT / "config" / name, Path(name)):
        if candidate.exists():
            return str(candidate)
    raise ProviderConfigurationError(f"Routing policy {name} not found.")


def build_routed_provider(settings: Settings, policies: Dict[ModelRole, RoleModelPolicy] | None = None, policy_file: str = ROUTING_POLICY_FILE) -> RoleRoutedProvider:
    providers = {"nvidia": NvidiaProvider(api_key=settings.nvidia_api_key or os.getenv("NVIDIA_API_KEY", ""), base_url=settings.nvidia_base_url)}
    if settings.cloudflare_account_id and settings.cloudflare_api_token:
        providers["cloudflare"] = NvidiaProvider(api_key=settings.cloudflare_api_token.get_secret_value(), base_url=cloudflare_base_url(settings))
    elif policy_file == CLOUDFLARE_POLICY_FILE:
        raise ProviderConfigurationError("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are not configured.")
    profiles = build_profiles()
    if policies is None:
        config = load_g4_policy(policy_path(policy_file))
        RoleModelPolicyValidator(config, profiles).validate()  # fails closed on paid/unverified/vetoed routes
        policies = config.policies
    router = ModelRouter(providers=providers, profiles=profiles, policies=policies, role_deadline_seconds=settings.role_deadline_seconds)
    return RoleRoutedProvider(router=router)


def build_single_profile_provider(settings: Settings, profile_id: str) -> RoleRoutedProvider:
    """Every role routed to one profile without fallback (benchmarking only)."""
    policies = {role: RoleModelPolicy(role=role, primary_profile_id=profile_id) for role in ModelRole}
    return build_routed_provider(settings, policies=policies)
