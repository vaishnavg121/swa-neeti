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
    if os.getenv('SWANEETI_E2E_MODE') == 'deterministic':
        return DeterministicProvider()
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
    
    # 2. Define Model Profiles (Strictly FREE models, verified via live probes)
    profiles = {
        "nemotron_3_5_super_vl": ModelProfile(
            profile_id="nemotron_3_5_super_vl", 
            provider="nvidia", 
            model_id="nvidia/nemotron-3.5-super-vl-120b-a12b", 
            structured_output_mode=StructuredOutputMode.JSON_OBJECT, 
            cost_class=CostClass.FREE, 
            free_endpoint_verified=True,
            timeout_read=45.0,
            timeout_connect=10.0,
            max_attempts=1,
            max_output_tokens=4096,
        ),
        "nemotron_3_ultra": ModelProfile(
            profile_id="nemotron_3_ultra", 
            provider="nvidia", 
            model_id="nvidia/nemotron-3-ultra-550b-a55b", 
            structured_output_mode=StructuredOutputMode.JSON_OBJECT, 
            cost_class=CostClass.FREE, 
            free_endpoint_verified=True,
            timeout_read=120.0,
            timeout_connect=15.0,
            max_attempts=3,
            max_output_tokens=4096,
        ),
        "nemotron_3_5_lightning": ModelProfile(
            profile_id="nemotron_3_5_lightning", 
            provider="nvidia", 
            model_id="nvidia/nemotron-3.5-lightning-30b-a3b", 
            structured_output_mode=StructuredOutputMode.JSON_OBJECT, 
            cost_class=CostClass.FREE, 
            free_endpoint_verified=True,
            timeout_read=35.0,
            timeout_connect=10.0,
            max_attempts=2,
            max_output_tokens=4096,
        ),
        "llama_3_2_vision": ModelProfile(
            profile_id="llama_3_2_vision", 
            provider="nvidia", 
            model_id="meta/llama-3.2-11b-vision-instruct", 
            structured_output_mode=StructuredOutputMode.JSON_OBJECT, 
            cost_class=CostClass.FREE, 
            free_endpoint_verified=True,
            timeout_read=35.0,
            timeout_connect=10.0,
            max_attempts=2,
            max_output_tokens=4096,
        )
    }
    
    # 3. Load G4 FREE Policy
    manifest_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "routing_policy_g4_free_v1.json")
    if not os.path.exists(manifest_path):
        manifest_path = "routing_policy_g4_free_v1.json"
        
    config = load_g4_policy(manifest_path)
    
    # 4. Validate Policy Enforces FREE-ONLY Rules
    validator = RoleModelPolicyValidator(config, profiles)
    validator.validate() # Fails closed if any paid fallback is found
    
    router = ModelRouter(providers=providers, profiles=profiles, policies=config.policies)
    return RoleRoutedProvider(router=router)
