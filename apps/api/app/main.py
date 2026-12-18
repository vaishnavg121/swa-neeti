import asyncio
import time
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.account_routes import router as account_router
from app.api.routes import router
from app.api.legal_routes import router as legal_router
from app.core.auth import check_production
from app.core.config import get_settings
from app.domain.accounts import AccountDeletedError, UsageLimitError, purge_expired
from app.services.supabase import StorageError

logging.basicConfig(level=os.getenv("SWANEETI_LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.domain.db_v2 import apply_migrations, get_v2_connection
    from app.domain.repositories_v2 import SqliteCanonicalCaseRepository
    from app.runtime import get_runtime
    from app.services.analysis_jobs import get_job_manager
    check_production(get_settings())
    conn = get_runtime().database()
    if conn is None:
        conn = get_v2_connection()
        apply_migrations(conn)
    orphaned = SqliteCanonicalCaseRepository(conn).interrupt_orphaned_runs()
    if orphaned:
        logger.warning("[STARTUP] marked %s orphaned analysis run(s) as INTERRUPTED", orphaned)
    purge_expired(conn)
    conn.close()
    try:
        await get_runtime().document_storage().prepare()
    except StorageError as exc:  # uploads fail with a clear message until it is back; the rest works
        logger.error("[STORAGE_UNAVAILABLE] %s", exc)
    warmup = asyncio.create_task(_warm_retrieval()) if _should_warm() else None
    watchdog = asyncio.create_task(_watch_event_loop()) if _should_warm() else None
    yield
    for task in (warmup, watchdog):
        if task and not task.done():
            task.cancel()
    await get_job_manager().shutdown(get_settings().shutdown_grace_seconds)


async def _watch_event_loop(interval: float = 0.5, report_after: float = 1.0) -> None:
    """Log whenever the event loop was frozen. A frozen loop cannot answer the host's health
    check, and the host then restarts the server and kills running analyses."""
    while True:
        started = time.monotonic()
        await asyncio.sleep(interval)
        lag = time.monotonic() - started - interval
        if lag >= report_after:
            logger.warning("[LOOP_BLOCKED] event loop frozen for %.1fs", lag)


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
    configured = get_settings().swaneeti_cors_origins
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (3000, 3001)]


_public = get_settings().swaneeti_env == "production"
app = FastAPI(title="Swa Neeti API", version="0.2.0", lifespan=lifespan, **({"docs_url": None, "redoc_url": None, "openapi_url": None} if _public else {}))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers.setdefault("Cache-Control", "no-store")  # answers hold private case data
    return response



app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(legal_router)
app.include_router(account_router)


@app.exception_handler(UsageLimitError)
async def usage_limit(_: Request, exc: UsageLimitError) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": {"error": "LIMIT_REACHED", "message": str(exc)}})


@app.exception_handler(AccountDeletedError)
async def account_deleted(_: Request, exc: AccountDeletedError) -> JSONResponse:
    return JSONResponse(status_code=401, content={"detail": {"error": "ACCOUNT_DELETED", "message": str(exc)}})


@app.exception_handler(StorageError)
async def storage_failed(_: Request, exc: StorageError) -> JSONResponse:
    logger.error("[STORAGE_FAILED] %s", exc)
    return JSONResponse(status_code=503, content={"detail": "The document store is not responding. Nothing was deleted or added. Please try again in a moment."})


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
    settings = get_settings()
    provider = runtime.provider()
    if isinstance(provider, DeterministicProvider):
        mode = "deterministic"
    elif isinstance(provider, UnconfiguredProvider):
        mode = "unconfigured"
    else:
        mode = "live-cloudflare" if settings.legal_agent_provider.lower() == "cloudflare" else "live-nvidia"
    corpus = runtime.corpus_status()
    return {
        "provider_mode": mode,
        "credential_present": bool(settings.cloudflare_api_token if mode == "live-cloudflare" else settings.nvidia_api_key),
        "corpus": corpus.__dict__,
        "routing_policy": {"live-nvidia": "routing_policy_live_v2", "live-cloudflare": "routing_policy_cloudflare_v1"}.get(mode),
        "analysis_deadline_seconds": settings.analysis_deadline_seconds,
    }
