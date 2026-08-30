from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ENV_FILE, extra="ignore")

    nvidia_api_key: str | None = None
    nvidia_llm_model: str = "meta/llama-3.1-70b-instruct"
    nvidia_embed_model: str = "nvidia/nemotron-3-embed-1b"
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    legal_embedding_profile: str = "nvidia"
    legal_agent_provider: str = "auto"
    llm_timeout_seconds: float = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
