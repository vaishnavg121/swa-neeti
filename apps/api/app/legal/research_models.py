from uuid import UUID, uuid4
from enum import Enum
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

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


class ResearchQuery(BaseModel):
    canonical_query: str
    variants: List[str] = Field(default_factory=list)
    filters: dict = Field(default_factory=dict)
    source_domain: Optional[str] = None
    originating_research_question_id: UUID


class ResearchQuestion(BaseModel):
    research_question_id: UUID = Field(default_factory=uuid4)
    issue_id: UUID
    text: str
    source_domain: Optional[str] = None
    query_type: str = "general"
    required_authority_type: Optional[AuthorityClass] = None
    legal_concepts: List[str] = Field(default_factory=list)
    relevant_fact_keys: List[str] = Field(default_factory=list)
    status: ResearchQuestionStatus = ResearchQuestionStatus.OPEN
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class CandidateLegalIssue(BaseModel):
    """
    An issue proposed by an LLM, pending deterministic semantic deduplication and validation
    before becoming active.
    """
    candidate_id: UUID = Field(default_factory=uuid4)
    proposed_title: str
    proposed_summary: str
    source_facts: List[UUID] = Field(default_factory=list)
    is_authoritative: bool = False
