from uuid import UUID
from enum import Enum
from pydantic import BaseModel, Field

from app.legal.models import AuthorityClass


class TemporalStatus(str, Enum):
    APPLICABLE = "applicable"
    POSSIBLY_APPLICABLE = "possibly_applicable"
    UNKNOWN_VERSION_COVERAGE = "unknown_version_coverage"
    NOT_APPLICABLE = "not_applicable"


class PassageRole(str, Enum):
    HOLDING_OR_RATIO = "holding_or_ratio"
    REASONING = "reasoning"
    FACTS = "facts"
    PROCEDURAL = "procedural"
    DICTA = "dicta"
    UNKNOWN = "unknown"


class LegalEffect(str, Enum):
    SUPPORTS = "supports"
    ADVERSE = "adverse"
    MIXED = "mixed"
    UNCLEAR = "unclear"
    UNKNOWN = "unknown"


class RetrievedCandidate(BaseModel):
    chunk_id: UUID
    document_id: str
    version_id: UUID
    node_id: UUID
    exact_text: str
    retrieval_context: str
    legal_path: str
    authority_class: AuthorityClass
    temporal_status: TemporalStatus
    provenance: dict[str, str] = Field(default_factory=dict)
    
    # Generic scoring
    lexical_score: float | None = None
    dense_score: float | None = None
    rrf_score: float = 0.0
    final_score: float = 0.0
    exact_reference_score: float = 0.0
    authority_rank: int = 0
    ranking_features: dict[str, float] = Field(default_factory=dict)


class StatuteCandidate(RetrievedCandidate):
    # Add any statute specific dimensions here
    pass


class PrecedentCandidate(RetrievedCandidate):
    issue_relevance: float = 0.0
    statutory_overlap: float = 0.0
    factual_overlap: float = 0.0
    
    # Categorical metadata
    court: str = "UNKNOWN"
    jurisdiction: str = "UNKNOWN"
    judgment_date: str | None = None
    bench_strength: str = "UNKNOWN"
    later_treatment: str = "UNKNOWN"
    passage_role: PassageRole = PassageRole.UNKNOWN
    
    # Position neutral evaluation
    legal_effect: LegalEffect = LegalEffect.UNKNOWN


class ValidatedAuthority(BaseModel):
    """An authority that has been deterministically verified to exist and be valid."""
    authority_id: UUID
    chunk_id: UUID
    document_id: str
    legal_path: str
    exact_text: str
    authority_class: AuthorityClass
    validation_timestamp: str
