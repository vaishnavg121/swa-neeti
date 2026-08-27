from app.core.config import Settings
from app.providers.base import LLMProvider
from app.providers.deterministic import DeterministicProvider
from app.providers.nvidia import NvidiaProvider


def create_provider(settings: Settings) -> LLMProvider:
    """Select NVIDIA when configured; deterministic mode supports local M0 demos/tests."""
    mode = settings.legal_agent_provider.lower()
    if mode == "nvidia" or (mode == "auto" and settings.nvidia_api_key):
        return NvidiaProvider(settings)
    return DeterministicProvider()

