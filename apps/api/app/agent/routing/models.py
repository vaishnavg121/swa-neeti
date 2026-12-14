from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from uuid import UUID, uuid4

class ModelRole(str, Enum):
    ISSUE_SPOTTING = "ISSUE_SPOTTING"
    REQUIREMENT_EXTRACTION = "REQUIREMENT_EXTRACTION"
    STATUTE_RELEVANCE = "STATUTE_RELEVANCE"
    PRECEDENT_RELEVANCE = "PRECEDENT_RELEVANCE"
    LEGAL_PROPOSITION_EXTRACTION = "LEGAL_PROPOSITION_EXTRACTION"
    EVIDENCE_PROPOSITION_EXTRACTION = "EVIDENCE_PROPOSITION_EXTRACTION"
    EVIDENCE_RELATION_CLASSIFICATION = "EVIDENCE_RELATION_CLASSIFICATION"
    FACTUAL_RECONCILIATION = "FACTUAL_RECONCILIATION"
    FACT_EXTRACTION = "FACT_EXTRACTION"
    PRIMARY_ARGUMENT_GENERATION = "PRIMARY_ARGUMENT_GENERATION"
    COUNTERARGUMENT_GENERATION = "COUNTERARGUMENT_GENERATION"
    REBUTTAL_GENERATION = "REBUTTAL_GENERATION"
    PRELIMINARY_SYNTHESIS = "PRELIMINARY_SYNTHESIS"
    FOLLOW_UP_RESPONSE = "FOLLOW_UP_RESPONSE"

class StructuredOutputMode(str, Enum):
    STRICT_SCHEMA = "STRICT_SCHEMA"
    JSON_OBJECT = "JSON_OBJECT"
    TEXT_PARSING = "TEXT_PARSING"

class CostClass(str, Enum):
    FREE = "FREE"
    PAID = "PAID"
    UNKNOWN = "UNKNOWN"
    LOCAL = "LOCAL"

class ModelProfile(BaseModel):
    profile_id: str
    provider: str
    model_id: str
    supported_roles: List[ModelRole] = Field(default_factory=list)
    structured_output_mode: StructuredOutputMode
    cost_class: CostClass = CostClass.UNKNOWN
    free_endpoint_verified: bool = False
    free_endpoint_verified_at: Optional[str] = None
    timeout_connect: float = 15.0
    timeout_read: float = 180.0
    timeout_write: float = 30.0
    timeout_pool: float = 15.0
    max_attempts: int = 3
    temperature: float = 0.0
    max_output_tokens: int = 4096
    enabled: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)

class RoleModelPolicy(BaseModel):
    role: ModelRole
    primary_profile_id: str
    fallback_profile_ids: List[str] = Field(default_factory=list)

class FailureType(str, Enum):
    TIMEOUT = "TIMEOUT"
    RATE_LIMIT = "RATE_LIMIT"
    AUTHENTICATION = "AUTHENTICATION"
    QUOTA_EXHAUSTED = "QUOTA_EXHAUSTED"
    UNAVAILABLE = "UNAVAILABLE"
    MALFORMED_OUTPUT = "MALFORMED_OUTPUT"
    SCHEMA_VALIDATION_FAILURE = "SCHEMA_VALIDATION_FAILURE"
    CONTEXT_TOO_LARGE = "CONTEXT_TOO_LARGE"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    INVALID_REQUEST = "INVALID_REQUEST"
    TRUNCATED = "TRUNCATED"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"

# Failures that will not succeed by repeating the identical request on the same model.
PERMANENT_FAILURES = {"AUTHENTICATION", "QUOTA_EXHAUSTED", "MODEL_UNAVAILABLE", "INVALID_REQUEST", "CONTEXT_TOO_LARGE"}

class StructuredOutputRepairPolicy(BaseModel):
    repair_attempted: bool = False
    repair_type: Optional[str] = None
    repair_succeeded: bool = False

class ModelCallRecord(BaseModel):
    call_id: UUID = Field(default_factory=uuid4)
    analysis_run_id: Optional[UUID] = None
    role: ModelRole
    provider: str
    model: str
    started_at: str
    latency_ms: int = 0
    attempts: int = 1
    status: str
    fallback_used: bool = False
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    validation_status: str
    finish_reason: Optional[str] = None
    truncated: bool = False
    repair_policy: Optional[StructuredOutputRepairPolicy] = None
    timeout_seconds: Optional[float] = None
    failure_reason: Optional[str] = None
    failure_type: Optional[str] = None
    http_status: Optional[int] = None
    attempt_log: List[Dict[str, Any]] = Field(default_factory=list)

class ProviderResponse(BaseModel):
    raw_content: str
    structured_data: Optional[Dict[str, Any]] = None
    latency_ms: int
    attempt_count: int
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    provider_id: str
    model_id: str
    finish_reason: Optional[str] = None
    truncated: bool = False
    http_status: Optional[int] = None
