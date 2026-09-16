import asyncio
import json
from typing import Dict, Any, Type, TypeVar
from pydantic import BaseModel
from .models import ModelProfile, ProviderResponse, FailureType
from .provider import ReasoningProvider, ProviderException
import datetime

T = TypeVar('T', bound=BaseModel)

class MockProvider(ReasoningProvider):
    def __init__(self, mock_responses: Dict[str, Any] = None):
        self.mock_responses = mock_responses or {}
        self.call_count = 0

    async def generate_structured(self, profile: ModelProfile, prompt: str, schema: Type[T]) -> ProviderResponse:
        self.call_count += 1
        
        # Simulate rate limit
        if "sim_rate_limit" in prompt:
            raise ProviderException(FailureType.RATE_LIMIT, "Mock rate limit", retry_after=1)
            
        # Simulate timeout
        if "sim_timeout" in prompt:
            raise ProviderException(FailureType.TIMEOUT, "Mock timeout")
            
        data = self.mock_responses.get(schema.__name__, {})
        return ProviderResponse(
            raw_content=json.dumps(data),
            structured_data=data,
            latency_ms=50,
            attempt_count=1,
            provider_id=profile.provider,
            model_id=profile.model_id
        )

    async def generate_text(self, profile: ModelProfile, prompt: str) -> ProviderResponse:
        self.call_count += 1
        return ProviderResponse(
            raw_content="Mock text response",
            latency_ms=25,
            attempt_count=1,
            provider_id=profile.provider,
            model_id=profile.model_id
        )

    async def check_health(self, profile: ModelProfile) -> Dict[str, Any]:
        return {
            "provider": profile.provider,
            "credential_present": True,
            "reachable": True,
            "latency_ms": 10
        }

class OpenRouterProvider(ReasoningProvider):
    """Stub for OpenRouter to prove interface works for G1."""
    async def generate_structured(self, profile, prompt, schema):
        raise NotImplementedError("Live OpenRouter integration deferred to G2")
        
    async def generate_text(self, profile, prompt):
        raise NotImplementedError("Live OpenRouter integration deferred to G2")
        
    async def check_health(self, profile):
        return {"provider": "openrouter", "credential_present": False}

class NvidiaProvider(ReasoningProvider):
    """Stub for Nvidia."""
    async def generate_structured(self, profile, prompt, schema):
        raise NotImplementedError("Live NVIDIA integration deferred to G2")
        
    async def generate_text(self, profile, prompt):
        raise NotImplementedError("Live NVIDIA integration deferred to G2")
        
    async def check_health(self, profile):
        return {"provider": "nvidia", "credential_present": False}
