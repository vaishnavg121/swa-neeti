from uuid import UUID
from enum import Enum
from pydantic import BaseModel, Field
from typing import List

from app.legal.models import AuthorityClass


class TemporalStatus(str, Enum):
    APPLICABLE = "applicable"
    POSSIBLY_APPLICABLE = "possibly_applicable"
    UNKNOWN_VERSION_COVERAGE = "unknown_version_coverage"
    NOT_APPLICABLE = "not_applicable"


class PassageRole(str, Enum):
    HOLDING_CANDIDATE = "holding_candidate"
    REASONING = "reasoning"
    FACTS = "facts"
    PROCEDURAL = "procedural"
    DISCUSSION = "discussion"
    DICTA_CANDIDATE = "dicta_candidate"
    UNKNOWN = "unknown"


class LegalEffect(str, Enum):
    SUPPORTIVE = "supportive"
    ADVERSE = "adverse"
    MIXED = "mixed"
    NEUTRAL_OR_UNCLEAR = "neutral_or_unclear"
    UNKNOWN = "unknown"


class AuthoritySuitability(str, Enum):
    STRONG = "strong"
    RELEVANT = "relevant"
    LIMITED = "limited"
    UNSUITABLE = "unsuitable"
    UNKNOWN = "unknown"


class StatutoryOverlap(str, Enum):
    EXACT_PROVISION = "exact_provision"
    SAME_STATUTE = "same_statute"
    RELATED_CONCEPT = "related_concept"
    NONE = "none"
    UNKNOWN = "unknown"


class FactualSimilarity(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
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
    pass


class PrecedentCandidate(RetrievedCandidate):
    issue_relevance: float = 0.0
    
    # Categorical metadata
    court: str = "UNKNOWN"
    jurisdiction: str = "UNKNOWN"
    judgment_date: str | None = None
    bench_strength: str = "UNKNOWN"
    later_treatment: str = "UNKNOWN"
    passage_role: PassageRole = PassageRole.UNKNOWN
    
    # Position neutral evaluation
    legal_effect: LegalEffect = LegalEffect.UNKNOWN


class JudgmentCandidate(BaseModel):
    document_id: str
    paragraphs: List[PrecedentCandidate] = Field(default_factory=list)
    originating_query_ids: List[UUID] = Field(default_factory=list)
    
    statutory_overlap: StatutoryOverlap = StatutoryOverlap.UNKNOWN
    factual_similarity: FactualSimilarity = FactualSimilarity.UNKNOWN
    authority_suitability: AuthoritySuitability = AuthoritySuitability.UNKNOWN
    
    source_validity: bool = False


class ValidatedAuthority(BaseModel):
    """An authority that has been deterministically verified to exist and be valid."""
    authority_id: UUID
    chunk_id: UUID
    document_id: str
    legal_path: str
    exact_text: str
    authority_class: AuthorityClass
    validation_timestamp: str
