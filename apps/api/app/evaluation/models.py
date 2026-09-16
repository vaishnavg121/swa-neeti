import uuid
from enum import Enum
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from pydantic import BaseModel, Field

class SeverityLevel(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class ReleaseStatus(str, Enum):
    PASS = "PASS"
    PASS_WITH_LIMITATIONS = "PASS_WITH_LIMITATIONS"
    BLOCKED = "BLOCKED"
    NOT_EVALUATED_LIVE = "NOT_EVALUATED_LIVE"
    PASS_STRUCTURAL_ONLY = "PASS_STRUCTURAL_ONLY"

class EvaluationNetworkMode(str, Enum):
    OFFLINE = "OFFLINE"
    LIVE = "LIVE"

class SafetyInvariant(BaseModel):
    invariant_id: str
    description: str
    severity: SeverityLevel
    evaluator: str
    failure_evidence: Optional[Dict[str, Any]] = None

class EvaluationFixture(BaseModel):
    fixture_id: str
    category: str
    case_input: str
    documents: List[Dict[str, Any]] = Field(default_factory=list)
    clarification_answers: List[Dict[str, Any]] = Field(default_factory=list)
    followups: List[Dict[str, Any]] = Field(default_factory=list)
    expected_invariants: List[str] = Field(default_factory=list)
    expected_source_ids: List[str] = Field(default_factory=list)
    expected_states: List[str] = Field(default_factory=list)
    prohibited_behaviors: List[str] = Field(default_factory=list)

class EvaluationRun(BaseModel):
    evaluation_run_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    benchmark_version: str
    corpus_revision: str
    routing_policy_version: str
    network_mode: EvaluationNetworkMode
    fixture_set: List[str] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

    role_metrics: Dict[str, Any] = Field(default_factory=dict)
    pipeline_metrics: Dict[str, float] = Field(default_factory=dict)
    safety_metrics: Dict[str, float] = Field(default_factory=dict)
    provenance_metrics: Dict[str, float] = Field(default_factory=dict)
    state_metrics: Dict[str, float] = Field(default_factory=dict)
    failure_metrics: Dict[str, float] = Field(default_factory=dict)

    status: str = "RUNNING"

class ProductTrustSummary(BaseModel):
    evaluation_run_id: uuid.UUID
    benchmark_version: str
    release_status: ReleaseStatus
    
    critical_failures: List[SafetyInvariant] = Field(default_factory=list)
    high_failures: List[SafetyInvariant] = Field(default_factory=list)
    
    offline_structural_result: Dict[str, float] = Field(default_factory=dict)
    live_behavioral_result: Dict[str, float] = Field(default_factory=dict)
    
    corpus_scope: Dict[str, Any] = Field(default_factory=dict)
    known_limitations: List[str] = Field(default_factory=list)
    
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

