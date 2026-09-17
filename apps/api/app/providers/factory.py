import os
from typing import Dict
from app.core.config import Settings
from app.providers.base import LLMProvider
from app.providers.deterministic import DeterministicProvider
from app.agent.routing.router import ModelRouter
from app.agent.routing.models import ModelProfile, StructuredOutputMode, CostClass
from app.agent.routing.adapters import NvidiaProvider, OpenRouterProvider
from app.agent.routing.g4_policy_builder import load_g4_policy
from app.providers.routed import RoleRoutedProvider
from app.agent.routing.policy import RoleModelPolicyValidator

def create_provider(settings: Settings) -> LLMProvider:
    """Select routing when configured; deterministic mode supports local M0 demos/tests."""
    mode = settings.legal_agent_provider.lower()
    if mode == "nvidia" or (mode == "auto" and settings.nvidia_api_key):
        return build_routed_provider(settings)
    return DeterministicProvider()

def build_routed_provider(settings: Settings) -> RoleRoutedProvider:
    # 1. Initialize API Providers
    providers = {
        "nvidia": NvidiaProvider(api_key=settings.nvidia_api_key or os.getenv("NVIDIA_API_KEY", ""), base_url=settings.nvidia_base_url),
        "openrouter": OpenRouterProvider() # OpenRouterProvider is currently a stub in adapters.py, it will fail if actually called unless implemented.
    }
    
    # 2. Define Model Profiles (Strictly FREE models)
    profiles = {
        "nemotron_3_ultra": ModelProfile(profile_id="nemotron_3_ultra", provider="nvidia", model_id="nvidia/nemotron-4-340b-instruct", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE, free_endpoint_verified=True),
        "nemotron_3_5_lightning": ModelProfile(profile_id="nemotron_3_5_lightning", provider="nvidia", model_id="meta/llama-3.1-8b-instruct", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE, free_endpoint_verified=True),
        "glm_5_3": ModelProfile(profile_id="glm_5_3", provider="nvidia", model_id="meta/llama-3.1-70b-instruct", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE, free_endpoint_verified=True),
        "glm_5_3_flash": ModelProfile(profile_id="glm_5_3_flash", provider="nvidia", model_id="meta/llama-3.2-11b-vision-instruct", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE, free_endpoint_verified=True),
        "kimi_k3": ModelProfile(profile_id="kimi_k3", provider="nvidia", model_id="moonshotai/kimi-k3", structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE, free_endpoint_verified=True),
        "qwen3_235b_instruct_free": ModelProfile(profile_id="qwen3_235b_instruct_free", provider="openrouter", model_id="qwen/qwen-3-235b-instruct:free", structured_output_mode=StructuredOutputMode.STRICT_SCHEMA, cost_class=CostClass.FREE, free_endpoint_verified=True)
    }
    
    # 3. Load G4 FREE Policy
    manifest_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "routing_policy_g4_free_v1.json")
    if not os.path.exists(manifest_path):
        manifest_path = "routing_policy_g4_free_v1.json"
        
    config = load_g4_policy(manifest_path)
    
    # 4. Validate Policy Enforces FREE-ONLY Rules
    validator = RoleModelPolicyValidator(config, profiles)
    validator.validate() # Fails closed if any paid fallback is found
    
    router = ModelRouter(providers=providers, profiles=profiles, policies=config.policies)
    return RoleRoutedProvider(router=router)
