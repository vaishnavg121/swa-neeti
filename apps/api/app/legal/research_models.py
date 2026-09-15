from uuid import UUID, uuid4
from enum import Enum
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, UTC

from app.legal.models import AuthorityClass, DocumentType


class ResearchQuestionStatus(str, Enum):
    OPEN = "OPEN"
    SEARCHING = "SEARCHING"
    ANSWERED = "ANSWERED"
    PARTIALLY_ANSWERED = "PARTIALLY_ANSWERED"
    NO_RELEVANT_AUTHORITY = "NO_RELEVANT_AUTHORITY"
    CORPUS_COVERAGE_GAP = "CORPUS_COVERAGE_GAP"
    PROVIDER_FAILURE = "PROVIDER_FAILURE"
    UNRESOLVED = "UNRESOLVED"


class IssueStatus(str, Enum):
    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
    INAPPLICABLE = "INAPPLICABLE"
    SUPERSEDED = "SUPERSEDED"


class QueryCategory(str, Enum):
    EXACT_REFERENCE = "EXACT_REFERENCE"
    LEGAL_CONCEPT = "LEGAL_CONCEPT"
    FACT_PATTERN = "FACT_PATTERN"
    CROSS_REFERENCE = "CROSS_REFERENCE"


class ResearchGapType(str, Enum):
    NO_RELEVANT_AUTHORITY = "NO_RELEVANT_AUTHORITY"
    CORPUS_COVERAGE_GAP = "CORPUS_COVERAGE_GAP"
    RETRIEVAL_FAILURE = "RETRIEVAL_FAILURE"
    PROVIDER_FAILURE = "PROVIDER_FAILURE"
    INSUFFICIENT_RELEVANCE = "INSUFFICIENT_RELEVANCE"


class LegalConcept(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    provenance: str = "curated"


class ResearchQuery(BaseModel):
    query_id: UUID = Field(default_factory=uuid4)
    canonical_query: str
    query_category: QueryCategory = QueryCategory.LEGAL_CONCEPT
    filters: dict = Field(default_factory=dict)
    source_domain: Optional[str] = None
    originating_research_question_id: UUID
    originating_issue_id: UUID


class ResearchQuestion(BaseModel):
    research_question_id: UUID = Field(default_factory=uuid4)
    issue_id: UUID
    text: str
    semantic_key: str = ""
    source_domain: Optional[str] = None
    query_type: str = "general"
    required_authority_type: Optional[AuthorityClass] = None
    legal_concepts: List[str] = Field(default_factory=list)
    relevant_fact_ids: List[UUID] = Field(default_factory=list)
    relevant_fact_keys: List[str] = Field(default_factory=list)
    status: ResearchQuestionStatus = ResearchQuestionStatus.OPEN
    provenance: str = "llm_generated"
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class CandidateLegalIssue(BaseModel):
    """
    An issue proposed by an LLM, pending deterministic semantic deduplication and validation
    before becoming active.
    """
    issue_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    analysis_run_id: Optional[UUID] = None
    semantic_key: str
    label: str
    description: str
    why_candidate: str = ""
    relevant_fact_ids: List[UUID] = Field(default_factory=list)
    required_fact_keys: List[str] = Field(default_factory=list)
    legal_concepts: List[str] = Field(default_factory=list)
    status: IssueStatus = IssueStatus.CANDIDATE
    provenance: str = "llm_generated"


class CandidateLegalProposition(BaseModel):
    proposition_id: UUID = Field(default_factory=uuid4)
    judgment_id: Optional[str] = None
    paragraph_ids: List[str] = Field(default_factory=list)
    source_provision_id: Optional[str] = None
    exact_source_span: str
    proposition_text: str
    issue_id: Optional[UUID] = None
    research_question_id: Optional[UUID] = None
    passage_role: str = "UNKNOWN"
    provenance: str
    validation_state: str = "pending"


class PrecedentResearchSeed(BaseModel):
    issue_id: UUID
    research_question_id: UUID
    relevant_provision_ids: List[str] = Field(default_factory=list)
    statute_names: List[str] = Field(default_factory=list)
    legal_concepts: List[str] = Field(default_factory=list)
    relevant_fact_keys: List[str] = Field(default_factory=list)

