from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator


class SourceType(str, Enum):
    PRIMARY_OFFICIAL = "primary_official"
    PRIMARY_COURT = "primary_court"
    OFFICIAL_GAZETTE = "official_gazette"
    OFFICIAL_PORTAL = "official_portal"
    SECONDARY_REPUTABLE = "secondary_reputable"
    SECONDARY_UNVERIFIED = "secondary_unverified"
    MIRROR = "mirror"


class AuthorityClass(str, Enum):
    CONSTITUTION = "constitution"
    PRIMARY_LEGISLATION = "primary_legislation"
    DELEGATED_LEGISLATION = "delegated_legislation"
    SUPREME_COURT = "supreme_court"
    HIGH_COURT = "high_court"
    OFFICIAL_GUIDANCE = "official_guidance"
    SECONDARY_COMMENTARY = "secondary_commentary"


class DocumentType(str, Enum):
    CONSTITUTION = "constitution"
    ACT = "act"
    RULE = "rule"
    REGULATION = "regulation"
    AMENDMENT = "amendment"
    NOTIFICATION = "notification"
    JUDGMENT = "judgment"
    ORDER = "order"
    OTHER = "other"


class NodeType(str, Enum):
    PART = "part"
    CHAPTER = "chapter"
    SECTION = "section"
    ARTICLE = "article"
    SUBSECTION = "subsection"
    CLAUSE = "clause"
    SUBCLAUSE = "subclause"
    PROVISO = "proviso"
    EXPLANATION = "explanation"
    ILLUSTRATION = "illustration"
    SCHEDULE = "schedule"
    OTHER = "other"


class HistoricalCoverage(str, Enum):
    CURRENT_ONLY = "current_only"
    PARTIAL_HISTORY = "partial_history"
    FULL_HISTORY = "full_history"
    UNKNOWN = "unknown"


class VersionConfidence(str, Enum):
    OFFICIAL_TEXT = "official_text"
    OFFICIAL_METADATA_ONLY = "official_metadata_only"
    UNKNOWN = "unknown"


class IngestionOutcome(str, Enum):
    NEW = "new"
    UNCHANGED = "unchanged"
    UPDATED = "updated"
    FAILED = "failed"


class LegalSource(BaseModel):
    source_id: str
    name: str
    publisher: str
    source_type: SourceType
    jurisdiction: str = "IN-CENTRAL"
    base_url: str
    authority_rank: int = Field(ge=1, le=100)
    authority_class: AuthorityClass
    is_official: bool
    transport_source: str | None = None
    upstream_source: str | None = None
    transport_uri: str | None = None
    notes: str | None = None


class LegalDocument(BaseModel):
    document_id: str
    jurisdiction: str = "IN-CENTRAL"
    document_type: DocumentType
    title: str
    short_title: str
    official_identifier: str | None = None
    act_number: str | None = None
    year: int | None = None
    language: str = "en"
    source_id: str
    canonical_url: str
    status: str = "active"


class LegalDocumentVersion(BaseModel):
    version_id: UUID = Field(default_factory=uuid4)
    document_id: str
    version_label: str
    effective_from: date | None = None
    effective_to: date | None = None
    publication_date: date | None = None
    commencement_date: date | None = None
    repealed_date: date | None = None
    source_url: str
    source_hash: str
    content_hash: str
    official_source_locator: str | None = None
    official_metadata_match_status: str | None = None
    official_metadata_match_method: str | None = None
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    supersedes_version_id: UUID | None = None
    historical_coverage: HistoricalCoverage = HistoricalCoverage.UNKNOWN
    version_confidence: VersionConfidence = VersionConfidence.OFFICIAL_TEXT

    def is_effective_on(self, when: date) -> bool:
        """Conservative date filter: unknown bounds do not assert a version was effective."""
        if self.effective_from is None:
            return False
        if when < self.effective_from:
            return False
        return self.effective_to is None or when <= self.effective_to


class LegalNode(BaseModel):
    node_id: UUID = Field(default_factory=uuid4)
    document_version_id: UUID
    parent_node_id: UUID | None = None
    node_type: NodeType
    ordinal: str | None = None
    label: str
    heading: str | None = None
    exact_text: str
    legal_path: str
    depth: int = Field(ge=0)
    sequence: int = Field(ge=0)


class EmbeddingSpace(BaseModel):
    profile_id: str
    provider: str
    model: str
    dimension: int = Field(gt=0)
    configuration_version: str = "1"


class StoredEmbedding(BaseModel):
    space: EmbeddingSpace
    vector: list[float]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def dimension_matches(self):
        if len(self.vector) != self.space.dimension:
            raise ValueError("Embedding vector dimension does not match its embedding space.")
        return self


class LegalChunk(BaseModel):
    chunk_id: UUID = Field(default_factory=uuid4)
    document_id: str
    version_id: UUID
    node_id: UUID
    chunk_type: str
    exact_text: str
    retrieval_context: str
    token_count: int
    jurisdiction: str
    document_type: DocumentType
    section_or_article: str | None
    legal_path: str
    effective_from: date | None = None
    effective_to: date | None = None
    source_id: str
    canonical_url: str
    authority_rank: int
    content_hash: str
    embedding: list[float] | None = None
    embedding_model: str | None = None
    embeddings: dict[str, StoredEmbedding] = Field(default_factory=dict)


class LegalCitationRef(BaseModel):
    document_id: str
    version_id: UUID
    node_id: UUID
    citation_label: str
    legal_path: str


class LegalRelationship(BaseModel):
    relationship_id: UUID = Field(default_factory=uuid4)
    from_document_id: str
    to_document_id: str
    relationship_type: str
    source_note: str | None = None


class IngestionError(BaseModel):
    stage: str
    message: str
    details: str | None = None


class IngestionRun(BaseModel):
    run_id: UUID = Field(default_factory=uuid4)
    source_id: str
    document_id: str
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    outcome: IngestionOutcome = IngestionOutcome.FAILED
    errors: list[IngestionError] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)


@dataclass(slots=True)
class ChunkProvenance:
    chunk: LegalChunk
    node: LegalNode
    version: LegalDocumentVersion
    document: LegalDocument
    source: LegalSource


def sha256_text(value: str | bytes) -> str:
    payload = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(payload).hexdigest()
