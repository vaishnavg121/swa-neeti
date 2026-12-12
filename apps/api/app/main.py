import asyncio
import time
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.legal_routes import router as legal_router
from app.core.config import get_settings

logging.basicConfig(level=os.getenv("SWANEETI_LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.domain.db_v2 import apply_migrations, get_v2_connection
    from app.domain.repositories_v2 import SqliteCanonicalCaseRepository
    from app.services.analysis_jobs import get_job_manager
    conn = get_v2_connection()
    apply_migrations(conn)
    orphaned = SqliteCanonicalCaseRepository(conn).interrupt_orphaned_runs()
    if orphaned:
        logger.warning("[STARTUP] marked %s orphaned analysis run(s) as INTERRUPTED", orphaned)
    conn.close()
    warmup = asyncio.create_task(_warm_retrieval()) if _should_warm() else None
    yield
    if warmup and not warmup.done():
        warmup.cancel()
    await get_job_manager().shutdown()


def _should_warm() -> bool:
    if os.getenv("PYTEST_CURRENT_TEST") or os.getenv("SWANEETI_WARMUP", "1") == "0":
        return False
    return os.getenv("SWANEETI_E2E_MODE", "").lower() not in ("1", "true", "deterministic")


async def _warm_retrieval() -> None:
    """Load the corpus, the local embedding model and the vector indexes before the first analysis.

    Without this the first analysis after a restart spent 30-60 s loading BGE-M3 inside the
    legal-research stage.
    """
    from app.legal.case_law import CaseLawSearchQuery
    from app.legal.case_retrieval import CaseLawRetrievalService
    from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery
    from app.runtime import get_runtime
    started = time.monotonic()
    try:
        runtime = get_runtime()
        corpus = await asyncio.to_thread(runtime.legal_repository)
        case_law = await asyncio.to_thread(runtime.case_law_repository)
        embeddings = await asyncio.to_thread(runtime.embedding_provider)
        await LegalRetrievalService(corpus, embeddings).search(LegalSearchQuery(query_text="refund of security deposit under a contract", limit=1))
        await CaseLawRetrievalService(case_law, embeddings).search(CaseLawSearchQuery(query_text="breach of contract compensation", limit=1))
        logger.info("[STARTUP] retrieval warm in %.1fs", time.monotonic() - started)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.warning("[STARTUP] retrieval warm-up failed; the first analysis will load it instead", exc_info=True)


def _allowed_origins() -> list[str]:
    configured = os.getenv("SWANEETI_CORS_ORIGINS")
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (3000, 3001)]


app = FastAPI(title="Swa Neeti API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(legal_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/runtime")
async def runtime_health() -> dict[str, object]:
    """Configuration readiness without secrets: provider mode, corpus coverage, retrieval mode."""
    from app.runtime import get_runtime
    from app.providers.deterministic import DeterministicProvider
    from app.providers.factory import UnconfiguredProvider
    runtime = get_runtime()
    provider = runtime.provider()
    if isinstance(provider, DeterministicProvider):
        mode = "deterministic"
    elif isinstance(provider, UnconfiguredProvider):
        mode = "unconfigured"
    else:
        mode = "live-nvidia"
    corpus = runtime.corpus_status()
    settings = get_settings()
    return {
        "provider_mode": mode,
        "credential_present": bool(settings.nvidia_api_key),
        "corpus": corpus.__dict__,
        "routing_policy": "routing_policy_live_v2" if mode == "live-nvidia" else None,
        "analysis_deadline_seconds": settings.analysis_deadline_seconds,
    }
