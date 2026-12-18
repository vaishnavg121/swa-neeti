"""Process-wide runtime resources.

The legal corpus, case-law corpus, evidence store, embedding provider and routed model
provider are expensive to build (the corpus alone is loaded fully into memory), so they are
created once per process and shared by every request. Previously each HTTP request
re-loaded the whole corpus and rebuilt HTTP clients and circuit breakers, which made every
request slow and reset provider health tracking on each call.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import Settings, get_settings
from app.domain.execution import run_in_database_worker

logger = logging.getLogger("app.runtime")


@dataclass
class CorpusStatus:
    path: str
    available: bool
    statute_documents: int = 0
    statute_chunks: int = 0
    judgments: int = 0
    judgment_chunks: int = 0
    dense_profile: str | None = None
    warnings: list[str] = field(default_factory=list)


class Runtime:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.Lock()
        self._database_lock = threading.Lock()
        self._legal_repository = None
        self._case_law_repository = None
        self._evidence_repository = None
        self._embedding_provider = None
        self._embedding_resolved = False
        self._provider = None
        self._pool = None
        self._documents = None

    # ---- paths ---------------------------------------------------------------------
    @property
    def corpus_path(self) -> Path:
        return Path(self.settings.swaneeti_corpus_path)

    @property
    def evidence_path(self) -> Path:
        path = Path(self.settings.swaneeti_data_dir) / "cases" / "evidence.sqlite3"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    # ---- repositories ----------------------------------------------------------------
    def legal_repository(self):
        with self._lock:
            if self._legal_repository is None:
                from app.legal.repositories import InMemoryLegalCorpusRepository, SqliteLegalCorpusRepository
                if self.corpus_path.exists():
                    self._legal_repository = SqliteLegalCorpusRepository(self.corpus_path)
                else:
                    logger.error("[CORPUS_MISSING] statute corpus not found at configured path")
                    self._legal_repository = InMemoryLegalCorpusRepository()
            return self._legal_repository

    def case_law_repository(self):
        with self._lock:
            if self._case_law_repository is None:
                from app.legal.case_repositories import InMemoryCaseLawRepository, SqliteCaseLawRepository
                self._case_law_repository = SqliteCaseLawRepository(self.corpus_path) if self.corpus_path.exists() else InMemoryCaseLawRepository()
            return self._case_law_repository

    def database(self):
        """The hosted database, or None when case data lives in local SQLite files."""
        if not self.settings.database_url:
            return None
        from app.domain.postgres import PostgresDatabase, migrate, open_pool
        with self._database_lock:
            if self._pool is None:
                pool = open_pool(self.settings.database_url.get_secret_value())
                try:
                    migrate(pool)
                except BaseException:
                    pool.close()
                    raise
                self._pool = pool
            return PostgresDatabase(self._pool)

    async def database_async(self):
        if not self.settings.database_url:
            return None
        if self._pool is not None:
            from app.domain.postgres import PostgresDatabase
            return PostgresDatabase(self._pool)
        return await run_in_database_worker(self.database)

    def document_storage(self):
        from app.services.supabase import create_document_storage
        with self._lock:
            if self._documents is None:
                self._documents = create_document_storage(self.settings)
            return self._documents

    def evidence_repository(self, owner_id: str | None = None):
        """Documents and passages. On the hosted database the view is limited to one owner."""
        database = self.database()
        if database is not None:
            from app.legal.evidence_repositories import PostgresEvidenceRepository
            if owner_id is None:
                raise RuntimeError("An owner is required to read documents.")
            return PostgresEvidenceRepository(database.for_user(owner_id))
        with self._lock:
            if self._evidence_repository is None:
                from app.legal.evidence_repositories import SqliteEvidenceRepository
                self._evidence_repository = SqliteEvidenceRepository(self.evidence_path)
            return self._evidence_repository

    def embedding_provider(self):
        with self._lock:
            if not self._embedding_resolved:
                from app.legal.embeddings import create_embedding_provider
                try:
                    self._embedding_provider = create_embedding_provider(self.settings)
                except Exception as exc:  # misconfiguration must not take the API down
                    logger.warning("[EMBEDDING_UNAVAILABLE] %s", type(exc).__name__)
                    self._embedding_provider = None
                self._embedding_resolved = True
            return self._embedding_provider

    def provider(self):
        with self._lock:
            if self._provider is None:
                from app.providers.factory import create_provider
                self._provider = create_provider(self.settings)
            return self._provider

    def corpus_status(self) -> CorpusStatus:
        legal = self.legal_repository()
        cases = self.case_law_repository()
        status = CorpusStatus(
            path=str(self.corpus_path.name),
            available=self.corpus_path.exists(),
            statute_documents=len(getattr(legal, "documents", {})),
            statute_chunks=len(getattr(legal, "chunks", {})),
            judgments=len(getattr(cases, "judgments", {})),
            judgment_chunks=len(getattr(cases, "chunks", {})),
        )
        embedding = self.embedding_provider()
        status.dense_profile = getattr(embedding, "profile_id", None)
        if not status.available:
            status.warnings.append("Legal corpus database is missing; legal research cannot run.")
        if status.statute_chunks == 0:
            status.warnings.append("No statutory provisions are loaded.")
        if embedding is None:
            status.warnings.append("Dense (BGE-M3) retrieval is unavailable; lexical retrieval only.")
        return status

    def reset(self) -> None:
        with self._lock:
            for repo in (self._legal_repository, self._case_law_repository, self._evidence_repository):
                close = getattr(repo, "close", None)
                if close:
                    try:
                        close()
                    except Exception:
                        pass
            self._legal_repository = self._case_law_repository = self._evidence_repository = None
            self._embedding_provider = None
            self._embedding_resolved = False
            self._provider = None
            self._documents = None
        with self._database_lock:
            if self._pool is not None:
                self._pool.close()
                self._pool = None


_runtime: Runtime | None = None
_runtime_lock = threading.Lock()


def get_runtime() -> Runtime:
    global _runtime
    with _runtime_lock:
        if _runtime is None:
            _runtime = Runtime(get_settings())
        return _runtime


def reset_runtime() -> None:
    global _runtime
    with _runtime_lock:
        if _runtime is not None:
            _runtime.reset()
        _runtime = None
