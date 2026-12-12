from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ENV_FILE, extra="ignore")

    nvidia_api_key: str | None = None
    nvidia_llm_model: str = "meta/llama-3.1-70b-instruct"
    nvidia_embed_model: str = "nvidia/nemotron-3-embed-1b"
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    # "auto" uses local BGE-M3 when torch/transformers are installed, otherwise lexical retrieval.
    legal_embedding_profile: str = "auto"
    legal_agent_provider: str = "auto"
    llm_timeout_seconds: float = 30

    nvidia_connect_timeout_seconds: float = 15.0
    nvidia_read_timeout_seconds: float = 180.0
    nvidia_write_timeout_seconds: float = 30.0
    nvidia_pool_timeout_seconds: float = 15.0
    nvidia_max_retries: int = 3

    # Bounded deadlines for the analysis pipeline (seconds).
    analysis_deadline_seconds: float = 600.0
    role_deadline_seconds: float = 150.0
    max_parallel_model_calls: int = 3

    # Case data (cases, evidence, analysis runs). Resolves to <repo>/.swaneeti_data by default.
    swaneeti_data_dir: Path = Field(default_factory=lambda: REPOSITORY_ROOT / ".swaneeti_data")
    # Public legal corpus (statutes + judgments). Read-only at runtime.
    swaneeti_corpus_path: Path = Field(default_factory=lambda: REPOSITORY_ROOT / "data" / "legal" / "corpus.sqlite3")


@lru_cache
def get_settings() -> Settings:
    return Settings()
