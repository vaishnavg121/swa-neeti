from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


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
    
    nvidia_connect_timeout_seconds: float = 15.0
    nvidia_read_timeout_seconds: float = 180.0
    nvidia_write_timeout_seconds: float = 30.0
    nvidia_pool_timeout_seconds: float = 15.0
    nvidia_max_retries: int = 3
    
    # Resolves to project root / .swaneeti_data
    swaneeti_data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[4] / ".swaneeti_data")


@lru_cache
def get_settings() -> Settings:
    return Settings()
