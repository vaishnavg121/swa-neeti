from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from app.legal.models import StoredEmbedding
from pydantic import BaseModel, Field, field_validator, model_validator


class DocumentExtractionStatus(str, Enum):
    PENDING = "pending"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"
    OCR_REQUIRED = "ocr_required"


class DocumentInspectionStatus(str, Enum):
    REPORTED = "reported"
    UPLOADED = "uploaded"
    EXTRACTED = "extracted"
    INSPECTED = "inspected"


class EvidenceType(str, Enum):
    AGREEMENT = "agreement"
    MESSAGE = "message"
    EMAIL = "email"
    BANK_RECORD = "bank_record"
    INVOICE = "invoice"
    NOTICE = "notice"
    COURT_DOCUMENT = "court_document"
    IDENTITY_DOCUMENT = "identity_document"
    RECEIPT = "receipt"
    OTHER = "other"
    UNKNOWN = "unknown"


class CandidateFactStatus(str, Enum):
    CANDIDATE = "candidate"
    CORROBORATED = "corroborated"
    CONTRADICTED = "contradicted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class EvidenceRelation(str, Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    MENTIONS = "mentions"
    UNCLEAR = "unclear"


class DocumentValidationError(str, Enum):
    EMPTY_FILE = "empty_file"
    INVALID_MIME = "invalid_mime"
    INVALID_SIGNATURE = "invalid_signature"
    SIZE_EXCEEDED = "size_exceeded"
    PATH_TRAVERSAL = "path_traversal"
    UNSUPPORTED_TYPE = "unsupported_type"
    OCR_REQUIRED = "ocr_required"


def _hash(content: str | bytes) -> str:
    payload = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(payload).hexdigest()


def _sanitize_filename(filename: str) -> str:
    filename = Path(filename).name
    filename = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
    return filename[:200]


class DocumentProvenance(BaseModel):
    case_id: UUID
    document_id: UUID
    version_id: UUID
    upload_source: str = "user_upload"
    original_filename: str
    media_type: str
    size_bytes: int
    sha256: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    extraction_status: DocumentExtractionStatus = DocumentExtractionStatus.PENDING
    inspection_status: DocumentInspectionStatus = DocumentInspectionStatus.REPORTED
    page_count: int | None = None
    language: str | None = None
    warnings: list[str] = Field(default_factory=list)


class CaseDocument(BaseModel):
    document_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    version_id: UUID = Field(default_factory=uuid4)
    display_name: str
    original_filename: str
    media_type: str
    size_bytes: int
    sha256: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_type: str = "user_upload"
    extraction_status: DocumentExtractionStatus = DocumentExtractionStatus.PENDING
    inspection_status: DocumentInspectionStatus = DocumentInspectionStatus.REPORTED
    page_count: int | None = None
    language: str | None = None
    warnings: list[str] = Field(default_factory=list)
    provenance: DocumentProvenance | None = None

    @field_validator("original_filename")
    @classmethod
    def sanitize_filename(cls, value: str) -> str:
        return _sanitize_filename(value)


class DocumentVersion(BaseModel):
    version_id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    case_id: UUID
    version_number: int = 1
    sha256: str
    size_bytes: int
    media_type: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    extraction_status: DocumentExtractionStatus = DocumentExtractionStatus.PENDING
    inspection_status: DocumentInspectionStatus = DocumentInspectionStatus.UPLOADED
    page_count: int | None = None
    language: str | None = None
    warnings: list[str] = Field(default_factory=list)


class EvidenceChunk(BaseModel):
    chunk_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    document_id: UUID
    version_id: UUID
    sequence: int
    page_start: int | None = None
    page_end: int | None = None
    line_start: int | None = None
    line_end: int | None = None
    exact_text: str
    normalized_text: str
    content_hash: str
    evidence_type: EvidenceType = EvidenceType.OTHER
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    embeddings: dict[str, StoredEmbedding] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_chunk(self) -> "EvidenceChunk":
        if not self.exact_text.strip():
            raise ValueError("Evidence chunk must have non-empty exact_text")
        if self.normalized_text != self.exact_text.strip():
            pass
        return self


class CandidateFactualProposition(BaseModel):
    proposition_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    normalized_proposition: str
    semantic_key: str = ""
    source_document_ids: list[UUID] = Field(default_factory=list)
    source_chunk_ids: list[UUID] = Field(default_factory=list)
    source_spans: list[str] = Field(default_factory=list)
    provenance: str = "llm_extracted"
    validation_state: str = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class EvidenceDerivedProposition(BaseModel):
    assertion_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    source_chunk_ids: list[UUID] = Field(min_length=1)
    normalized_proposition: str
    source_span: str
    provenance: str = "llm_extracted"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FactEvidenceLink(BaseModel):
    link_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    target_proposition_id: UUID  # Points to a CaseFact, MissingFact, or CandidateFactualProposition
    evidence_derived_proposition_id: UUID
    evidence_source_chunk_ids: list[UUID] = Field(default_factory=list)
    relation: EvidenceRelation
    confidence: float = Field(default=0.5, ge=0, le=1)
    explanation: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EvidenceSearchQuery(BaseModel):
    query_text: str = Field(min_length=1, max_length=2000)
    case_id: UUID
    limit: int = Field(default=10, ge=1, le=50)
    evidence_types: list[EvidenceType] = Field(default_factory=list)


class EvidenceSearchResult(BaseModel):
    rank: int
    chunk_id: UUID
    document_id: UUID
    version_id: UUID
    page_start: int | None
    page_end: int | None
    line_start: int | None
    line_end: int | None
    exact_text: str
    evidence_type: EvidenceType
    inspection_status: DocumentInspectionStatus
    relevance_score: float
    provenance: dict[str, str]


class EvidenceSearchPacket(BaseModel):
    query: EvidenceSearchQuery
    results: list[EvidenceSearchResult]
    candidates_considered: int
    warnings: list[str] = Field(default_factory=list)


class DocumentUploadRequest(BaseModel):
    case_id: UUID
    file_content: bytes
    original_filename: str
    media_type: str
    display_name: str | None = None


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    version_id: UUID
    extraction_status: DocumentExtractionStatus
    inspection_status: DocumentInspectionStatus
    warnings: list[str] = Field(default_factory=list)