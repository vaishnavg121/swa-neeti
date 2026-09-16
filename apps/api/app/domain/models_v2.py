from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

# ------------------------------------------------------------
# 1. ENUMS
# ------------------------------------------------------------

class AssertionSource(str, Enum):
    USER = "USER"
    EVIDENCE_DERIVED = "EVIDENCE_DERIVED"
    SYSTEM_INFERENCE = "SYSTEM_INFERENCE"

class AssertionLifecycle(str, Enum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    WITHDRAWN = "WITHDRAWN"

class PropositionKind(str, Enum):
    FACTUAL = "FACTUAL"
    EVIDENTIARY = "EVIDENTIARY"
    LEGAL = "LEGAL"
    DERIVED = "DERIVED"

class PropositionSupportState(str, Enum):
    UNASSESSED = "UNASSESSED"
    SUPPORTED = "SUPPORTED"
    CONTESTED = "CONTESTED"
    CONTRADICTED = "CONTRADICTED"
    UNCERTAIN = "UNCERTAIN"

class FactStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    DISPUTED = "DISPUTED"
    UNCERTAIN = "UNCERTAIN"
    CONTRADICTED = "CONTRADICTED"
    SUPERSEDED = "SUPERSEDED"

class EvidenceRelation(str, Enum):
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    MENTIONS = "MENTIONS"
    UNCLEAR = "UNCLEAR"

class ClarificationQuestionStatus(str, Enum):
    OPEN = "OPEN"
    ANSWERED = "ANSWERED"
    RESOLVED = "RESOLVED"
    UNKNOWN = "UNKNOWN"
    CONTRADICTED = "CONTRADICTED"
    OBSOLETE = "OBSOLETE"
    DECLINED = "DECLINED"

class ClarificationBatchStatus(str, Enum):
    OPEN = "OPEN"
    SUBMITTED = "SUBMITTED"
    PROCESSING = "PROCESSING"
    APPLIED = "APPLIED"
    FAILED = "FAILED"
    STALE = "STALE"

class ClarificationAnswerDisposition(str, Enum):
    ASSERTED = "ASSERTED"
    UNKNOWN = "UNKNOWN"
    DECLINED = "DECLINED"
    AMBIGUOUS = "AMBIGUOUS"

class LegalIssueStatus(str, Enum):
    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
    INAPPLICABLE = "INAPPLICABLE"
    SUPERSEDED = "SUPERSEDED"

class RequirementStatus(str, Enum):
    SATISFIED = "SATISFIED"
    UNSATISFIED = "UNSATISFIED"
    UNCERTAIN = "UNCERTAIN"
    NOT_EVALUATED = "NOT_EVALUATED"

class ScenarioType(str, Enum):
    HYPOTHETICAL = "HYPOTHETICAL"
    ALTERNATIVE_FACT_PATTERN = "ALTERNATIVE_FACT_PATTERN"

class AssessmentSupportState(str, Enum):
    SUPPORTED = "SUPPORTED"
    MIXED = "MIXED"
    UNCERTAIN = "UNCERTAIN"
    INSUFFICIENT_RESEARCH = "INSUFFICIENT_RESEARCH"

class RelationType(str, Enum):
    ASSERTS = "ASSERTS"
    DERIVED_FROM = "DERIVED_FROM"
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    MENTIONS = "MENTIONS"
    SUPERSEDES = "SUPERSEDES"
    RAISES = "RAISES"
    REQUIRES = "REQUIRES"
    DEPENDS_ON = "DEPENDS_ON"
    SATISFIES = "SATISFIES"
    GOVERNED_BY = "GOVERNED_BY"
    CONTAINS = "CONTAINS"
    INTERPRETS = "INTERPRETS"
    CITES = "CITES"
    ESTABLISHES = "ESTABLISHES"
    DISCUSSES = "DISCUSSES"
    APPLIES = "APPLIES"
    DISTINGUISHES = "DISTINGUISHES"
    RESOLVES = "RESOLVES"
    ATTACKS = "ATTACKS"

class AuthorityLevel(str, Enum):
    STATUTE = "STATUTE"
    PROVISION = "PROVISION"
    JUDGMENT = "JUDGMENT"
    JUDGMENT_PARAGRAPH = "JUDGMENT_PARAGRAPH"

class ArgumentDirection(str, Enum):
    PRO = "PRO"
    CONTRA = "CONTRA"

# ------------------------------------------------------------
# 2. PROVENANCE
# ------------------------------------------------------------

class ProvenanceRef(BaseModel):
    source_id: str
    source_type: str
    description: Optional[str] = None
    exact_text: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ------------------------------------------------------------
# 3. BASE PROPOSITION
# ------------------------------------------------------------

class Proposition(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    kind: PropositionKind
    text: str
    semantic_key: Optional[str] = None
    support_state: PropositionSupportState = PropositionSupportState.UNASSESSED
    provenance: List[ProvenanceRef] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ------------------------------------------------------------
# 4. ASSERTION (User or System)
# ------------------------------------------------------------

class Assertion(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    source: AssertionSource
    lifecycle: AssertionLifecycle = AssertionLifecycle.ACTIVE
    propositions: List[UUID] = Field(default_factory=list) # IDs of Propositions
    provenance: List[ProvenanceRef] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ------------------------------------------------------------
# 5. CANONICAL FACT & HISTORY
# ------------------------------------------------------------

class FactVersion(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    fact_id: UUID
    proposition_id: UUID
    status: FactStatus = FactStatus.ACCEPTED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    superseded_by: Optional[UUID] = None # ID of another FactVersion

class Fact(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    semantic_key: Optional[str] = None
    versions: List[FactVersion] = Field(default_factory=list)
    
    @property
    def active_version(self) -> Optional[FactVersion]:
        active = [v for v in self.versions if v.superseded_by is None]
        return active[0] if active else None

# ------------------------------------------------------------
# 6. CORRECTIONS & CONTRADICTIONS
# ------------------------------------------------------------

class Correction(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    target_fact_id: UUID
    previous_version_id: UUID
    proposed_proposition_id: UUID
    provenance: ProvenanceRef
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Contradiction(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    proposition_ids: List[UUID]
    description: str
    status: str = "OPEN"

# ------------------------------------------------------------
# 7. CLARIFICATION (Stable Identity)
# ------------------------------------------------------------

class ClarificationQuestion(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    semantic_key: str
    current_wording: str
    reason: str
    required_for_issue_ids: List[UUID] = Field(default_factory=list)
    status: ClarificationQuestionStatus = ClarificationQuestionStatus.OPEN
    resolution_ref: Optional[ProvenanceRef] = None

class ClarificationAnswer(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    question_id: UUID
    text: str
    disposition: ClarificationAnswerDisposition

class ClarificationBatch(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    input_case_revision: int
    question_ids: List[UUID] = Field(default_factory=list)
    status: ClarificationBatchStatus = ClarificationBatchStatus.OPEN
    created_at: str = ""
    submitted_at: Optional[str] = None

# ------------------------------------------------------------
# 8. EVIDENCE
# ------------------------------------------------------------

class Document(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    title: str

class EvidenceChunk(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    text: str

class EvidenceLink(BaseModel):
    evidence_chunk_id: UUID
    proposition_id: UUID
    relation: EvidenceRelation

# ------------------------------------------------------------
# 9. LEGAL AUTHORITY
# ------------------------------------------------------------

class LegalAuthority(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    level: AuthorityLevel
    title: str
    citation: Optional[str] = None
    text: str

class LegalProposition(Proposition):
    kind: PropositionKind = PropositionKind.LEGAL
    authority_id: UUID

# ------------------------------------------------------------
# 10. LEGAL ISSUES & REQUIREMENTS
# ------------------------------------------------------------

class LegalRequirement(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    description: str
    status: RequirementStatus = RequirementStatus.NOT_EVALUATED
    depends_on_propositions: List[UUID] = Field(default_factory=list)
    supported_by_authorities: List[UUID] = Field(default_factory=list)

class LegalIssue(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    status: LegalIssueStatus = LegalIssueStatus.CANDIDATE
    description: str
    requirements: List[UUID] = Field(default_factory=list)

# ------------------------------------------------------------
# 11. ARGUMENTS & ASSESSMENT
# ------------------------------------------------------------

class Argument(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    issue_id: UUID
    conclusion_proposition_id: UUID
    premise_proposition_ids: List[UUID]
    direction: ArgumentDirection
    authority_refs: List[UUID]
    attack_refs: List[UUID] = Field(default_factory=list)

class Assessment(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    issue_id: UUID
    summary: str
    support_state: AssessmentSupportState
    supporting_argument_ids: List[UUID]
    opposing_argument_ids: List[UUID]
    unresolved_requirement_ids: List[UUID]
    research_gap_ids: List[UUID]

# ------------------------------------------------------------
# 12. SCENARIO OVERLAY
# ------------------------------------------------------------

class ScenarioOverlay(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    base_case_id: UUID
    scenario_type: ScenarioType
    assumptions: List[UUID] = Field(default_factory=list) # Proposition IDs
    derived_arguments: List[UUID] = Field(default_factory=list)
    derived_assessments: List[UUID] = Field(default_factory=list)

# ------------------------------------------------------------
# 13. CANONICAL VS DERIVED BOUNDARIES
# ------------------------------------------------------------

class CanonicalCase(BaseModel):
    """The source-of-truth canonical state of a case."""
    id: UUID = Field(default_factory=uuid4)
    revision: int = 1
    assertions: List[Assertion] = Field(default_factory=list)
    documents: List[Document] = Field(default_factory=list)
    evidence_chunks: List[EvidenceChunk] = Field(default_factory=list)
    clarification_questions: List[ClarificationQuestion] = Field(default_factory=list)
    clarification_answers: List[ClarificationAnswer] = Field(default_factory=list)
    facts: List[Fact] = Field(default_factory=list)
    propositions: List[Proposition] = Field(default_factory=list) # Factual and Evidentiary
    corrections: List[Correction] = Field(default_factory=list)
    contradictions: List[Contradiction] = Field(default_factory=list)

class DerivedReasoning(BaseModel):
    """Recomputable reasoning state derived from CanonicalCase and external research."""
    case_id: UUID
    issues: List[LegalIssue] = Field(default_factory=list)
    requirements: List[LegalRequirement] = Field(default_factory=list)
    retrieved_authorities: List[LegalAuthority] = Field(default_factory=list)
    legal_propositions: List[LegalProposition] = Field(default_factory=list)
    arguments: List[Argument] = Field(default_factory=list)
    assessments: List[Assessment] = Field(default_factory=list)
    scenarios: List[ScenarioOverlay] = Field(default_factory=list)




# ------------------------------------------------------------
# 14. FOLLOW-UP INTENTS & CONVERSATIONAL EVOLUTION (H2)
# ------------------------------------------------------------

class FollowUpIntent(str, Enum):
    FACT_ASSERTION = "FACT_ASSERTION"
    FACT_CORRECTION = "FACT_CORRECTION"
    FACT_WITHDRAWAL = "FACT_WITHDRAWAL"
    HYPOTHETICAL = "HYPOTHETICAL"
    SCENARIO_COMPARISON = "SCENARIO_COMPARISON"
    EVIDENCE_SUBMISSION = "EVIDENCE_SUBMISSION"
    EVIDENCE_QUESTION = "EVIDENCE_QUESTION"
    LEGAL_EXPLANATION = "LEGAL_EXPLANATION"
    AUTHORITY_EXPLANATION = "AUTHORITY_EXPLANATION"
    RESEARCH_EXPANSION = "RESEARCH_EXPANSION"
    CASE_STATUS_QUERY = "CASE_STATUS_QUERY"
    MISSING_INFORMATION_QUERY = "MISSING_INFORMATION_QUERY"
    CLARIFICATION_RESPONSE = "CLARIFICATION_RESPONSE"
    GENERAL_CASE_QUESTION = "GENERAL_CASE_QUESTION"
    AMBIGUOUS = "AMBIGUOUS"

class IntentConfidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class CorrectionTargetResult(str, Enum):
    EXACT_TARGET = "EXACT_TARGET"
    AMBIGUOUS_TARGET = "AMBIGUOUS_TARGET"
    NO_TARGET = "NO_TARGET"

class FollowUpImpact(str, Enum):
    NO_REANALYSIS = "NO_REANALYSIS"
    FACTUAL_RECONCILIATION_ONLY = "FACTUAL_RECONCILIATION_ONLY"
    ISSUE_REEVALUATION = "ISSUE_REEVALUATION"
    LEGAL_RESEARCH_REQUIRED = "LEGAL_RESEARCH_REQUIRED"
    FULL_REANALYSIS = "FULL_REANALYSIS"

class FollowUpIntentResult(BaseModel):
    intent: FollowUpIntent
    confidence_category: IntentConfidence = IntentConfidence.MEDIUM
    referenced_fact_ids: List[UUID] = Field(default_factory=list)
    referenced_question_ids: List[UUID] = Field(default_factory=list)
    referenced_document_ids: List[UUID] = Field(default_factory=list)
    referenced_authority_ids: List[UUID] = Field(default_factory=list)
    correction_target_candidates: List[UUID] = Field(default_factory=list)
    requires_canonical_mutation: bool = False
    requires_reanalysis: bool = False
    requires_research: bool = False
    ambiguity_reason: Optional[str] = None

class CaseAnalysisDelta(BaseModel):
    new_facts: List[UUID] = Field(default_factory=list)
    superseded_facts: List[UUID] = Field(default_factory=list)
    newly_disputed_facts: List[UUID] = Field(default_factory=list)
    resolved_gaps: List[UUID] = Field(default_factory=list)
    new_issues: List[UUID] = Field(default_factory=list)
    changed_requirements: List[UUID] = Field(default_factory=list)
    new_authorities: List[UUID] = Field(default_factory=list)
    changed_issue_statuses: List[UUID] = Field(default_factory=list)
    changed_case_turns: List[UUID] = Field(default_factory=list)

class FollowUpMessage(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    role: str
    text: str
    attachment_ids: List[UUID] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FollowUpResult(BaseModel):
    follow_up_id: UUID
    intent: FollowUpIntent
    mutation_result: bool = False
    analysis_run_id: Optional[UUID] = None
    scenario_id: Optional[UUID] = None
    delta: Optional[CaseAnalysisDelta] = None
    response: str
    source_refs: List[UUID] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

# ------------------------------------------------------------
# 15. ORCHESTRATION & STATE MACHINE (H3)
# ------------------------------------------------------------

class CaseLifecycleState(str, Enum):
    DRAFT = "DRAFT"
    READY_FOR_ANALYSIS = "READY_FOR_ANALYSIS"
    ANALYZING = "ANALYZING"
    AWAITING_CLARIFICATION = "AWAITING_CLARIFICATION"
    CLARIFICATION_SUBMITTED = "CLARIFICATION_SUBMITTED"
    PROCESSING_EVIDENCE = "PROCESSING_EVIDENCE"
    REANALYZING = "REANALYZING"
    READY = "READY"
    PARTIAL = "PARTIAL"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"
    SCENARIO_ANALYZING = "SCENARIO_ANALYZING"
    RESEARCH_EXPANDING = "RESEARCH_EXPANDING"

class AnalysisKind(str, Enum):
    INITIAL = "INITIAL"
    REANALYSIS = "REANALYSIS"
    SCENARIO = "SCENARIO"
    RESEARCH_EXPANSION = "RESEARCH_EXPANSION"
    EVIDENCE_DELTA = "EVIDENCE_DELTA"

class AnalysisRunStatus(str, Enum):
    PLANNED = "PLANNED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    SUPERSEDED = "SUPERSEDED"
    INTERRUPTED = "INTERRUPTED"
    RESUMABLE = "RESUMABLE"

class DocumentProcessingState(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    READY = "READY"
    OCR_REQUIRED = "OCR_REQUIRED"
    FAILED = "FAILED"

class DocumentProcessingSummary(BaseModel):
    pending: int = 0
    processing: int = 0
    ready: int = 0
    ocr_required: int = 0
    failed: int = 0
    failed_document_ids: List[UUID] = Field(default_factory=list)
    ocr_required_document_ids: List[UUID] = Field(default_factory=list)

class AnalysisPlan(BaseModel):
    case_id: UUID
    input_case_revision: int
    analysis_kind: AnalysisKind
    run_factual_reconciliation: bool = True
    run_issue_planning: bool = True
    run_statute_research: bool = True
    run_precedent_research: bool = True
    run_requirement_evaluation: bool = True
    run_argumentation: bool = True
    run_synthesis: bool = True
    affected_issue_ids: List[UUID] = Field(default_factory=list)
    research_scope: Optional[str] = None
    scenario_id: Optional[UUID] = None
    reason: str

class CaseSessionState(BaseModel):
    case_id: UUID
    case_revision: int
    lifecycle_state: CaseLifecycleState = CaseLifecycleState.DRAFT
    active_analysis_run_id: Optional[UUID] = None
    latest_completed_analysis_run_id: Optional[UUID] = None
    active_clarification_batch_id: Optional[UUID] = None
    active_scenario_id: Optional[UUID] = None
    document_processing_summary: DocumentProcessingSummary = Field(default_factory=DocumentProcessingSummary)
    pending_action: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AnalysisRunSummary(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    input_case_revision: int
    analysis_kind: AnalysisKind
    status: AnalysisRunStatus = AnalysisRunStatus.PLANNED
    plan: AnalysisPlan
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

class OrchestrationException(Exception):
    pass
