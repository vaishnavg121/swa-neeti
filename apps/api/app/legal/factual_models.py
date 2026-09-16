from enum import Enum
from typing import List, Optional, Set
from uuid import UUID, uuid4
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from app.legal.evidence import CandidateFactualProposition, EvidenceRelation

class EpistemicState(str, Enum):
    UNASSESSED = "unassessed"
    SUPPORTED = "supported"
    CONTESTED = "contested"
    CONTRADICTED = "contradicted"
    UNCERTAIN = "uncertain"

class FactStatus(str, Enum):
    ACCEPTED = "accepted"
    DISPUTED = "disputed"
    UNCERTAIN = "uncertain"
    CONTRADICTED = "contradicted"
    SUPERSEDED = "superseded"

class FactCandidate(BaseModel):
    candidate_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    semantic_key: Optional[str] = None
    proposition_id: UUID
    value: str
    value_type: str = "text"
    source_assertion_ids: List[UUID] = Field(default_factory=list)
    evidence_relation_ids: List[UUID] = Field(default_factory=list)
    support_sources: List[UUID] = Field(default_factory=list)
    contradiction_sources: List[UUID] = Field(default_factory=list)
    epistemic_state: EpistemicState = EpistemicState.UNASSESSED
    provenance: str = "derived"

class DerivedFactualState(BaseModel):
    case_id: UUID
    generated_from_case_revision: int
    active_facts: List[FactCandidate] = Field(default_factory=list)
    disputed_facts: List[FactCandidate] = Field(default_factory=list)
    uncertain_facts: List[FactCandidate] = Field(default_factory=list)
    contradicted_facts: List[FactCandidate] = Field(default_factory=list)
    unresolved_fact_keys: List[str] = Field(default_factory=list)
    source_summary: dict = Field(default_factory=dict)
