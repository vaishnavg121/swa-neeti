from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.legal.evidence import DocumentExtractionStatus, DocumentInspectionStatus, EvidenceRelation, EvidenceType
from app.legal.reasoning_graph import CandidateFactReconciliation, GraphValidationResult, IssueSupportMatrix


class PublicCaseDocument(BaseModel):
    document_id: UUID
    version_id: UUID
    case_id: UUID
    display_name: str
    original_filename: str
    media_type: str
    size_bytes: int
    uploaded_at: datetime
    extraction_status: DocumentExtractionStatus
    inspection_status: DocumentInspectionStatus
    page_count: int | None = None
    warnings: list[str] = Field(default_factory=list)


class DocumentUploadPublicResponse(BaseModel):
    document_id: UUID
    version_id: UUID
    extraction_status: DocumentExtractionStatus
    inspection_status: DocumentInspectionStatus
    warnings: list[str] = Field(default_factory=list)
    document: PublicCaseDocument


class DocumentListResponse(BaseModel):
    documents: list[PublicCaseDocument]


class SourceSection(BaseModel):
    chunk_id: UUID
    sequence: int
    page_start: int | None
    page_end: int | None
    line_start: int | None
    line_end: int | None
    exact_text: str
    evidence_type: EvidenceType


class DocumentSourceResponse(BaseModel):
    document: PublicCaseDocument
    source_sections: list[SourceSection]


class EvidenceCard(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_name: str
    page_start: int | None
    page_end: int | None
    line_start: int | None
    line_end: int | None
    exact_text: str
    evidence_type: EvidenceType
    relations: list[EvidenceRelation]


class EvidenceCardsResponse(BaseModel):
    evidence: list[EvidenceCard]


class GraphPerformance(BaseModel):
    build_ms: float
    validation_ms: float
    support_matrix_ms: float


class ReasoningGraphSummaryResponse(BaseModel):
    graph_version: str
    source_revision: str
    stale: bool
    node_count: int
    edge_count: int
    node_counts: dict[str, int]
    edge_counts: dict[str, int]
    source_counts: dict[str, int]
    validation: GraphValidationResult
    reconciliations: list[CandidateFactReconciliation]
    support_matrices: list[IssueSupportMatrix]
    performance: GraphPerformance
