from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, PrivateAttr, field_validator


class CaseStatus(str, Enum):
    DRAFT = "draft"
    ANALYZING = "analyzing"
    NEEDS_CLARIFICATION = "needs_clarification"
    ANALYZED = "analyzed"
    FAILED = "failed"
    PARTIAL = "partial"
    INTERRUPTED = "interrupted"


class ResearchStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    BLOCKED = "blocked"


class ResearchQuestionStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUFFICIENT = "sufficient"
    PARTIAL = "partial"
    BLOCKED_BY_FACT = "blocked_by_fact"
    BLOCKED_BY_CORPUS = "blocked_by_corpus"
    EXHAUSTED = "exhausted"


class ResearchGapType(str, Enum):
    RETRIEVAL_GAP = "retrieval_gap"
    SUPPORT_GAP = "support_gap"
    FACT_GAP = "fact_gap"
    CORPUS_COVERAGE_GAP = "corpus_coverage_gap"


class ResearchPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SufficiencyLevel(str, Enum):
    SUFFICIENT = "sufficient"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"


class FactStatus(str, Enum):
    # "established" in this legacy model means "stated by the user and not reported as contested";
    # it is an assertion, never verified truth. The UI labels it "User stated".
    ESTABLISHED = "established"
    DISPUTED = "disputed"
    MISSING = "missing"
    UNKNOWN = "unknown"
    SUPERSEDED = "superseded"


class Materiality(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ArgumentSide(str, Enum):
    PRIMARY = "primary"
    OPPOSING = "opposing"
    NEUTRAL = "neutral"


class ResearchAuthorityNeed(str, Enum):
    STATUTE = "statute"
    CASE_LAW = "case_law"
    CONSTITUTION = "constitution"
    PROCEDURE = "procedure"


class ContradictionType(str, Enum):
    FACT_VS_FACT = "fact_vs_fact"
    FACT_VS_EVIDENCE = "fact_vs_evidence"
    CLAIM_VS_FACT = "claim_vs_fact"
    CLAIM_VS_EVIDENCE = "claim_vs_evidence"
    CLAIM_VS_AUTHORITY = "claim_vs_authority"


class ContradictionStatus(str, Enum):
    POTENTIAL = "potential"
    CONFIRMED = "confirmed"
    UNRESOLVED = "unresolved"


class Party(BaseModel):
    id: str
    role: str
    name_or_description: str
    source_text: str


class CaseEvent(BaseModel):
    id: str
    description: str
    date_text: str | None = None
    source_text: str


class MaterialFact(BaseModel):
    id: str
    statement: str
    status: FactStatus = FactStatus.ESTABLISHED
    source_text: str
    origin: str = "intake"  # intake | clarification | follow_up | correction
    supersedes_fact_id: str | None = None
    superseded_by_fact_id: str | None = None


class MissingFact(BaseModel):
    id: str
    question: str
    reason: str
    materiality: Materiality
    related_issue_ids: list[str] = Field(default_factory=list)
    status: FactStatus = FactStatus.MISSING


class LegalIssue(BaseModel):
    id: str
    category: str
    explanation: str
    confidence: str
    preliminary: bool = True
    requires_authoritative_research: bool = True


class EvidenceItem(BaseModel):
    id: str
    description: str
    source_text: str
    availability: str = "mentioned"


class ResearchQuestion(BaseModel):
    id: str
    issue_id: str | None = None
    question: str
    purpose: str
    priority: ResearchPriority = ResearchPriority.MEDIUM
    status: ResearchQuestionStatus = ResearchQuestionStatus.PENDING
    search_queries: list[str] = Field(default_factory=list)
    authority_needs: list[ResearchAuthorityNeed] = Field(default_factory=list)

    # Models vary their enum spelling ("High", "precedent", "statutes"); normalise instead of
    # rejecting an otherwise sound research plan.
    @field_validator("priority", mode="before")
    @classmethod
    def _priority(cls, value):
        text = str(value or "").strip().lower()
        return {"critical": "high", "urgent": "high", "normal": "medium", "moderate": "medium"}.get(text, text if text in {"high", "medium", "low"} else "medium")

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, value):
        text = str(getattr(value, "value", value) or "").strip().lower()
        return text if text in {s.value for s in ResearchQuestionStatus} else "pending"

    @field_validator("authority_needs", mode="before")
    @classmethod
    def _needs(cls, value):
        aliases = {"statutes": "statute", "statutory": "statute", "legislation": "statute", "act": "statute", "precedent": "case_law", "precedents": "case_law",
                   "case law": "case_law", "caselaw": "case_law", "judgment": "case_law", "judgments": "case_law", "constitutional": "constitution", "procedural": "procedure", "rules": "procedure"}
        out = []
        for item in value or []:
            text = str(getattr(item, "value", item)).strip().lower()
            text = aliases.get(text, text)
            if text in {n.value for n in ResearchAuthorityNeed} and text not in out:
                out.append(text)
        return out

    @field_validator("search_queries", mode="before")
    @classmethod
    def _queries(cls, value):
        if isinstance(value, str):
            value = [value]
        return [str(q) for q in (value or []) if str(q).strip()][:6]


class LegalAuthority(BaseModel):
    id: str
    title: str
    provenance: str
    citation: str | None = None
    source_type: str = "statute"
    judgment_id: str | None = None
    paragraph_ids: list[str] = Field(default_factory=list)
    court: str | None = None
    decision_date: str | None = None
    binding_status: str | None = None
    exact_text: str | None = None


class Argument(BaseModel):
    id: str
    position: str
    summary: str


class Contradiction(BaseModel):
    id: str
    description: str
    related_fact_ids: list[str] = Field(default_factory=list)
    contradiction_type: ContradictionType | None = None
    left_ref: str | None = None
    right_ref: str | None = None
    materiality: Materiality = Materiality.MEDIUM
    issue_ids: list[str] = Field(default_factory=list)
    authority_ids: list[str] = Field(default_factory=list)
    status: ContradictionStatus = ContradictionStatus.POTENTIAL
    explanation: str | None = None


class ScenarioBranch(BaseModel):
    id: str
    condition: str
    possible_effect: str


class ResearchPlan(BaseModel):
    summary: str
    questions: list[ResearchQuestion] = Field(default_factory=list)


class ResearchGap(BaseModel):
    id: str
    issue_id: str | None = None
    research_question_id: str | None = None

    gap_type: ResearchGapType = ResearchGapType.RETRIEVAL_GAP
    description: str
    reason: str
    retryable: bool = True
    blocking: bool = False

    required_document_or_domain: str | None = None
    suggested_query: str | None = None
    next_queries: list[str] = Field(default_factory=list)

    status: str = "open"
    first_detected_iteration: int = 1
    last_detected_iteration: int = 1
    occurrence_count: int = 1


class AuthoritySupport(BaseModel):
    proposition: str
    chunk_ids: list[str]
    citation_labels: list[str]
    support_strength: str


class LegalArgument(BaseModel):
    id: str
    issue_id: str
    side: ArgumentSide
    claim: str
    supporting_fact_ids: list[str] = Field(default_factory=list)
    adverse_fact_ids: list[str] = Field(default_factory=list)
    authority_support: list[AuthoritySupport] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unresolved_dependencies: list[str] = Field(default_factory=list)
    strength: str = "conditional"
    warnings: list[str] = Field(default_factory=list)


class ArgumentPair(BaseModel):
    id: str
    issue_id: str
    primary_argument_id: str
    opposing_argument_id: str


class ArgumentAssessment(BaseModel):
    issue_id: str
    strongest_supporting_points: list[str] = Field(default_factory=list)
    strongest_weakening_points: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)


class MaterialFactAnalysis(BaseModel):
    id: str
    fact_ref: str
    issue_ids: list[str] = Field(default_factory=list)
    description: str
    current_status: FactStatus = FactStatus.MISSING
    materiality: Materiality = Materiality.MEDIUM
    why_material: str
    authority_ids: list[str] = Field(default_factory=list)
    affects_arguments: list[str] = Field(default_factory=list)
    potential_effect: str


class CaseTurnScenario(BaseModel):
    id: str
    title: str
    issue_ids: list[str] = Field(default_factory=list)
    triggering_fact: str
    assumption: str
    changed_fact_state: str
    affected_arguments: list[str] = Field(default_factory=list)
    authority_ids: list[str] = Field(default_factory=list)
    legal_impact: str
    strengthens: list[str] = Field(default_factory=list)
    weakens: list[str] = Field(default_factory=list)
    new_questions: list[str] = Field(default_factory=list)
    uncertainty: str = "Conditional scenario, not a prediction."
    warnings: list[str] = Field(default_factory=list)


class BalancedIssueAssessment(BaseModel):
    issue_id: str
    primary_theory: str
    opposing_theory: str
    strongest_supporting_points: list[str] = Field(default_factory=list)
    strongest_weakening_points: list[str] = Field(default_factory=list)
    material_fact_ids: list[str] = Field(default_factory=list)
    contradiction_ids: list[str] = Field(default_factory=list)
    scenario_ids: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    preliminary_assessment: str


class CaseAnswer(BaseModel):
    """The direct answer shown first: what the matter most likely is and where the user stands.

    Written by the synthesis step from validated findings only, and checked like the summary.
    """
    bottom_line: str
    likely_classification: str = ""
    core_problem: str = ""
    outlook: str = ""
    your_side: list[str] = Field(default_factory=list)
    other_side: list[str] = Field(default_factory=list)
    options: list[str] = Field(default_factory=list)
    turning_points: list[str] = Field(default_factory=list)
    authority_ids: list[str] = Field(default_factory=list)


class IssueAnalysis(BaseModel):
    issue_id: str
    issue: str
    applicable_principles: list[str] = Field(default_factory=list)
    supporting_facts: list[str] = Field(default_factory=list)
    adverse_facts: list[str] = Field(default_factory=list)
    unresolved_facts: list[str] = Field(default_factory=list)
    authority_support: list[AuthoritySupport] = Field(default_factory=list)
    preliminary_assessment: str
    uncertainty: str
    research_gaps: list[str] = Field(default_factory=list)


class ResearchSufficiency(BaseModel):
    level: SufficiencyLevel
    gaps: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    next_queries: list[str] = Field(default_factory=list)


class ResearchIteration(BaseModel):
    iteration: int
    question_ids: list[str] = Field(default_factory=list)
    searches: list[str] = Field(default_factory=list)
    retained_authority_ids: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    sufficiency: ResearchSufficiency | None = None


class ClarificationRecord(BaseModel):
    """A user-provided answer to a specific clarification question.

    Provenance is explicit: the answer is tied to the question it resolves,
    never inferred from free text by string matching.
    """

    id: str
    question_id: str
    question: str
    answer: str
    source_type: str = "user_clarification"
    answered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ModelUse(BaseModel):
    """Which model family did the work. Never says anything about the key itself."""
    source: Literal["own_nvidia_key", "free_model"]
    fell_back: bool = False  # the person's key was chosen, and the free model did some or all of it


class FollowUpExchange(BaseModel):
    """A grounded follow-up question asked inside an existing case workspace."""

    id: str
    question: str
    answer: str
    authority_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    asked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    intent: str = "case_assessment"
    status: str = "answered"  # answered | unavailable | recorded
    model_use: ModelUse | None = None
    case_updated: bool = False
    reanalysis_recommended: bool = False
    affected_fact_ids: list[str] = Field(default_factory=list)



class FactVersion(BaseModel):
    version_id: UUID = Field(default_factory=uuid4)
    fact_id: str
    statement: str
    semantic_key: str | None = None
    source_type: str = "user_assertion"
    supersedes_version_id: UUID | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Correction(BaseModel):
    correction_id: UUID = Field(default_factory=uuid4)
    target_fact_id: str
    previous_version_id: UUID
    new_version_id: UUID
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AnalysisRunInfo(BaseModel):
    """The canonical run that determines the case's displayed status."""
    run_id: str
    status: str  # RUNNING | COMPLETED | PARTIAL | FAILED | INTERRUPTED
    input_revision: int
    current_revision: int
    started_at: str | None = None
    completed_at: str | None = None
    failure_type: str | None = None
    failure_message: str | None = None
    results_from_run_id: str | None = None


class CaseState(BaseModel):
    # Search records of the current run (app.legal.trace.RetrievalTrace). Stored next to the run,
    # never inside the snapshot, and served by a separate endpoint.
    _retrieval_traces: list = PrivateAttr(default_factory=list)

    case_id: UUID = Field(default_factory=uuid4)
    case_revision: int = 1
    jurisdiction: str | None = None
    case_summary: str | None = None
    raw_intake: str  # the description followed by later updates, as the analysis reads it
    original_description: str | None = None  # only what the user first wrote, for display
    parties: list[Party] = Field(default_factory=list)
    events: list[CaseEvent] = Field(default_factory=list)
    claims: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    established_facts: list[MaterialFact] = Field(default_factory=list)
    disputed_facts: list[MaterialFact] = Field(default_factory=list)
    missing_facts: list[MissingFact] = Field(default_factory=list)
    legal_issues: list[LegalIssue] = Field(default_factory=list)
    research_questions: list[ResearchQuestion] = Field(default_factory=list)
    retrieved_authorities: list[LegalAuthority] = Field(default_factory=list)
    arguments_for: list[Argument] = Field(default_factory=list)
    arguments_against: list[Argument] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)
    scenario_branches: list[ScenarioBranch] = Field(default_factory=list)
    legal_arguments: list[LegalArgument] = Field(default_factory=list)
    argument_pairs: list[ArgumentPair] = Field(default_factory=list)
    argument_assessments: list[ArgumentAssessment] = Field(default_factory=list)
    material_fact_analyses: list[MaterialFactAnalysis] = Field(default_factory=list)
    case_turn_scenarios: list[CaseTurnScenario] = Field(default_factory=list)
    balanced_assessments: list[BalancedIssueAssessment] = Field(default_factory=list)
    research_plan: ResearchPlan | None = None
    research_iterations: list[ResearchIteration] = Field(default_factory=list)
    issue_analyses: list[IssueAnalysis] = Field(default_factory=list)
    research_gaps: list[ResearchGap] = Field(default_factory=list)
    clarifications: list[ClarificationRecord] = Field(default_factory=list)
    fact_versions: list[FactVersion] = Field(default_factory=list)
    corrections: list[Correction] = Field(default_factory=list)
    follow_ups: list[FollowUpExchange] = Field(default_factory=list)
    research_warnings: list[str] = Field(default_factory=list)
    research_status: ResearchStatus = ResearchStatus.NOT_STARTED
    preliminary_synthesis: str | None = None
    case_answer: CaseAnswer | None = None
    model_use: ModelUse | None = None  # of the analysis these results come from
    synthesis_status: str = "not_started"  # not_started | generated | rejected | unavailable | skipped
    degraded_stages: list[str] = Field(default_factory=list)
    analysis_failure: str | None = None
    suggested_title: str | None = None
    title: str | None = None
    pinned: bool = False
    archived: bool = False
    run: AnalysisRunInfo | None = None
    reasoning_graph_summary: dict[str, object] = Field(default_factory=dict)
    support_matrices: list[dict[str, object]] = Field(default_factory=list)
    analysis_stale: bool = False
    warnings: list[str] = Field(default_factory=list)
    status: CaseStatus = CaseStatus.DRAFT
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def current_facts(self) -> list[MaterialFact]:
        """The user's statements that still stand; corrected ones are history, not facts."""
        return [fact for fact in self.established_facts if fact.status != FactStatus.SUPERSEDED]

