from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List
from enum import Enum

from app.core.config import get_settings


class RetrievalHealthStatus(str, Enum):
    READY_HYBRID = "READY_HYBRID"
    READY_LEXICAL_ONLY = "READY_LEXICAL_ONLY"
    CORPUS_INCOMPLETE = "CORPUS_INCOMPLETE"
    CORPUS_UNAVAILABLE = "CORPUS_UNAVAILABLE"
    PROFILE_MISMATCH = "PROFILE_MISMATCH"


@dataclass
class EmbeddingCoverage:
    profile_id: str
    model_identifier: str
    dimensions: int
    vector_count: int


@dataclass
class StatuteCapabilities:
    document_count: int
    provision_count: int
    chunk_count: int
    covered_domains: List[str]


@dataclass
class PrecedentCapabilities:
    supreme_court_count: int
    high_court_available: bool
    tribunal_available: bool
    chunk_count: int


@dataclass
class CorpusCapabilities:
    corpus_revision: str
    statutes: StatuteCapabilities
    precedent: PrecedentCapabilities
    embedding_profiles: List[EmbeddingCoverage]
    source_domains: List[str]


@dataclass
class LegalRetrievalHealth:
    status: RetrievalHealthStatus
    corpus_available: bool
    statute_corpus_available: bool
    precedent_corpus_available: bool
    configured_embedding_profile: str
    dense_coverage: bool
    dense_enabled: bool
    warnings: List[str]
    fatal_errors: List[str]


class LegalCorpusLocation:
    @staticmethod
    def get_absolute_path() -> Path:
        """
        Deterministically resolve the authoritative legal corpus path.
        Returns absolute path to corpus.sqlite3 using the configured SWANEETI_DATA_DIR.
        """
        settings = get_settings()
        # Resolve to <swaneeti_data_dir>/legal/corpus.sqlite3
        corpus_dir = settings.swaneeti_data_dir / "legal"
        corpus_dir.mkdir(parents=True, exist_ok=True)
        return corpus_dir / "corpus.sqlite3"
