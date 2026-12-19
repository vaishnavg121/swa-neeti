from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr, field_validator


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
    # Cloudflare Workers AI: hosted BGE-M3, and language models that may serve the public.
    cloudflare_account_id: str | None = None
    cloudflare_api_token: SecretStr | None = None

    # "local" is one person on their own machine. "production" refuses to start without
    # sign-in, a hosted database and an explicit list of allowed web origins.
    swaneeti_env: Literal["local", "production"] = "local"
    swaneeti_cors_origins: str | None = None
    # Sign-in. Without SUPABASE_URL the app has a single local user and no sign-in page.
    supabase_url: str | None = None
    supabase_secret_key: SecretStr | None = None
    swaneeti_phone_sign_in: bool = False
    # Comma-separated addresses that may use a restricted deployment. Empty means everyone.
    swaneeti_allowed_emails: str = ""
    # PostgreSQL connection string. Without it case data stays in local SQLite files.
    database_url: SecretStr | None = None
    # Fernet key that encrypts the NVIDIA keys people save for themselves. Empty turns that feature off.
    swaneeti_key_encryption_secret: SecretStr | None = None
    document_bucket: str = "case-documents"

    # Limits. 0 means no limit, which is the default on a local installation.
    max_upload_mb: int = 50
    max_cases_per_user: int = 0
    analyses_per_user_per_day: int = 0
    analyses_per_day: int = 0
    messages_per_user_per_day: int = 0
    uploads_per_user_per_day: int = 0
    max_running_analyses: int = 0
    # How long a server that is told to stop waits for running analyses to finish.
    shutdown_grace_seconds: float = 0

    # Case data (cases, evidence, analysis runs). Resolves to <repo>/.swaneeti_data by default.
    swaneeti_data_dir: Path = Field(default_factory=lambda: REPOSITORY_ROOT / ".swaneeti_data")
    # Public legal corpus (statutes + judgments). Read-only at runtime.
    swaneeti_corpus_path: Path = Field(default_factory=lambda: REPOSITORY_ROOT / "data" / "legal" / "corpus-v1.sqlite3")

    @field_validator("supabase_url", "supabase_secret_key", "database_url", "swaneeti_cors_origins", "cloudflare_account_id", "cloudflare_api_token", "swaneeti_key_encryption_secret", mode="before")
    @classmethod
    def blank_is_unset(cls, value):
        """Pasted values often carry spaces, and Windows cannot hold an empty variable."""
        return (value.strip() or None) if isinstance(value, str) else value


@lru_cache
def get_settings() -> Settings:
    return Settings()
