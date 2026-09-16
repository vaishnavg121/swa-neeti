from enum import Enum
from typing import List, Optional, Dict
from pydantic import BaseModel, Field
from uuid import UUID, uuid4

class RequirementType(str, Enum):
    FACTUAL = "FACTUAL"
    LEGAL = "LEGAL"
    MIXED = "MIXED"
    PROCEDURAL = "PROCEDURAL"
    THRESHOLD = "THRESHOLD"

class RequirementEvaluationStatus(str, Enum):
    SATISFIED = "SATISFIED"
    UNSATISFIED = "UNSATISFIED"
    UNCERTAIN = "UNCERTAIN"
    DISPUTED = "DISPUTED"
    NOT_EVALUATED = "NOT_EVALUATED"
    INSUFFICIENT_RESEARCH = "INSUFFICIENT_RESEARCH"

class RequirementMateriality(str, Enum):
    MATERIAL = "MATERIAL"
    POTENTIALLY_MATERIAL = "POTENTIALLY_MATERIAL"
    IMMATERIAL = "IMMATERIAL"
    UNKNOWN = "UNKNOWN"

class RequirementImportance(str, Enum):
    REQUIRED = "REQUIRED"
    SUPPORTING = "SUPPORTING"
    CONTEXTUAL = "CONTEXTUAL"

class IssueAnalysisStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    MIXED = "MIXED"
    UNCERTAIN = "UNCERTAIN"
    INSUFFICIENT_RESEARCH = "INSUFFICIENT_RESEARCH"
    UNRESOLVED = "UNRESOLVED"

class LegalRequirement(BaseModel):
    requirement_id: UUID = Field(default_factory=uuid4)
    issue_id: UUID
    label: str
    description: str
    requirement_type: RequirementType = RequirementType.MIXED
    importance: RequirementImportance = RequirementImportance.REQUIRED
    
    required_fact_keys: List[str] = Field(default_factory=list)
    required_fact_proposition_ids: List[UUID] = Field(default_factory=list)
    
    required_legal_concepts: List[str] = Field(default_factory=list)
    supporting_legal_proposition_ids: List[UUID] = Field(default_factory=list)
    
    provenance: str = "unvalidated_requirement"
    status: RequirementEvaluationStatus = RequirementEvaluationStatus.NOT_EVALUATED

class RequirementEvaluation(BaseModel):
    evaluation_id: UUID = Field(default_factory=uuid4)
    requirement_id: UUID
    status: RequirementEvaluationStatus
    
    supporting_fact_ids: List[UUID] = Field(default_factory=list)
    conflicting_fact_ids: List[UUID] = Field(default_factory=list)
    supporting_legal_proposition_ids: List[UUID] = Field(default_factory=list)
    adverse_legal_proposition_ids: List[UUID] = Field(default_factory=list)
    unresolved_dependencies: List[str] = Field(default_factory=list)
    
    rationale: str
    provenance: str = "system_derived"

class ConditionalReasoningBranch(BaseModel):
    branch_id: UUID = Field(default_factory=uuid4)
    fact_proposition_id: UUID
    assumed_value: str
    requirement_evaluations: List[RequirementEvaluation] = Field(default_factory=list)

class ArgumentStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    CONDITIONAL = "CONDITIONAL"
    UNDERMINED = "UNDERMINED"
    UNCERTAIN = "UNCERTAIN"
    INSUFFICIENT_RESEARCH = "INSUFFICIENT_RESEARCH"

class AttackType(str, Enum):
    FACT_PREMISE = "FACT_PREMISE"
    LEGAL_PREMISE = "LEGAL_PREMISE"
    AUTHORITY_APPLICABILITY = "AUTHORITY_APPLICABILITY"
    REQUIREMENT_MAPPING = "REQUIREMENT_MAPPING"
    MISSING_DEPENDENCY = "MISSING_DEPENDENCY"
    FACTUAL_CONTRADICTION = "FACTUAL_CONTRADICTION"
    AUTHORITY_CONFLICT = "AUTHORITY_CONFLICT"
    DISTINGUISHABILITY = "DISTINGUISHABILITY"
    RESEARCH_GAP = "RESEARCH_GAP"

class ArgumentType(str, Enum):
    MAIN = "MAIN"
    COUNTERARGUMENT = "COUNTERARGUMENT"
    REBUTTAL = "REBUTTAL"

class LegalArgument(BaseModel):
    argument_id: UUID = Field(default_factory=uuid4)
    argument_type: ArgumentType
    title: str
    rationale: str
    status: ArgumentStatus = ArgumentStatus.UNCERTAIN
    limitations: List[str] = Field(default_factory=list)
    conclusion: str = ""
    
    supporting_requirement_evaluations: List[UUID] = Field(default_factory=list)
    supporting_authorities: List[UUID] = Field(default_factory=list)
    conditional_branch_id: Optional[UUID] = None
    evidence_references: List[UUID] = Field(default_factory=list)
    
    rebuttals: List['LegalArgument'] = Field(default_factory=list)
    attacks_premise: Optional[str] = None

class ArgumentAttack(BaseModel):
    attack_id: UUID = Field(default_factory=uuid4)
    source_argument_id: UUID
    target_argument_id: UUID
    target_type: AttackType
    target_id: Optional[UUID] = None
    basis_ids: List[UUID] = Field(default_factory=list)
    rationale: str

class LegalPosition(BaseModel):
    position_id: UUID = Field(default_factory=uuid4)
    stance: str
    arguments: List[LegalArgument] = Field(default_factory=list)

class CaseTurn(BaseModel):
    turn_id: UUID = Field(default_factory=uuid4)
    description: str
    pivotal_fact_ids: List[UUID] = Field(default_factory=list)
    pivotal_legal_proposition_ids: List[UUID] = Field(default_factory=list)

class IssueAnalysis(BaseModel):
    analysis_id: UUID = Field(default_factory=uuid4)
    issue_id: UUID
    status: IssueAnalysisStatus
    
    requirement_evaluations: List[RequirementEvaluation] = Field(default_factory=list)
    conditional_branches: List[ConditionalReasoningBranch] = Field(default_factory=list)
    
    supporting_legal_propositions: List[UUID] = Field(default_factory=list)
    adverse_legal_propositions: List[UUID] = Field(default_factory=list)
    
    unresolved_requirements: List[UUID] = Field(default_factory=list)
    factual_conflicts: List[UUID] = Field(default_factory=list)
    legal_conflicts: List[UUID] = Field(default_factory=list)
    research_gaps: List[str] = Field(default_factory=list)
    positions: List[LegalPosition] = Field(default_factory=list)
    case_turns: List[CaseTurn] = Field(default_factory=list)



class ArgumentSet(BaseModel):
    issue_id: UUID
    primary_arguments: List[LegalArgument] = Field(default_factory=list)
    counterarguments: List[LegalArgument] = Field(default_factory=list)
    rebuttals: List[LegalArgument] = Field(default_factory=list)
    attacks: List[ArgumentAttack] = Field(default_factory=list)
    case_turns: List[CaseTurn] = Field(default_factory=list)
    unresolved_gaps: List[str] = Field(default_factory=list)
    validation_warnings: List[str] = Field(default_factory=list)


class SourceRef(BaseModel):
    source_ref_id: UUID = Field(default_factory=uuid4)
    source_type: str # 'factual' or 'legal'
    document_id: Optional[UUID] = None
    evidence_chunk_id: Optional[UUID] = None
    factual_proposition_id: Optional[UUID] = None
    authority_id: Optional[UUID] = None
    legal_proposition_id: Optional[UUID] = None
    source_span: str = ""
    display_label: str = ""

class SynthesisClaim(BaseModel):
    claim_id: UUID = Field(default_factory=uuid4)
    section: str
    text: str
    fact_ids: List[UUID] = Field(default_factory=list)
    requirement_ids: List[UUID] = Field(default_factory=list)
    argument_ids: List[UUID] = Field(default_factory=list)
    legal_proposition_ids: List[UUID] = Field(default_factory=list)
    authority_ids: List[UUID] = Field(default_factory=list)
    research_gap_ids: List[str] = Field(default_factory=list)
    case_turn_ids: List[UUID] = Field(default_factory=list)
    claim_state: str = "SUPPORTED" # Maps to RequirementEvaluationStatus or ArgumentStatus

class IssueAssessmentSummary(BaseModel):
    issue_id: UUID
    label: str
    status: IssueAnalysisStatus
    supported_requirement_ids: List[UUID] = Field(default_factory=list)
    disputed_requirement_ids: List[UUID] = Field(default_factory=list)
    unresolved_requirement_ids: List[UUID] = Field(default_factory=list)
    supporting_argument_ids: List[UUID] = Field(default_factory=list)
    counterargument_ids: List[UUID] = Field(default_factory=list)
    relevant_fact_ids: List[UUID] = Field(default_factory=list)
    legal_proposition_ids: List[UUID] = Field(default_factory=list)
    authority_ids: List[UUID] = Field(default_factory=list)
    summary: str
    uncertainty_summary: str

class PreliminaryAssessment(BaseModel):
    assessment_id: UUID = Field(default_factory=uuid4)
    case_id: UUID
    input_case_revision: int
    overview: str
    issue_summaries: List[IssueAssessmentSummary] = Field(default_factory=list)
    supporting_points: List[SynthesisClaim] = Field(default_factory=list)
    weakening_points: List[SynthesisClaim] = Field(default_factory=list)
    uncertainties: List[SynthesisClaim] = Field(default_factory=list)
    missing_information: List[SynthesisClaim] = Field(default_factory=list)
    relevant_law: List[SourceRef] = Field(default_factory=list)
    relevant_precedent: List[SourceRef] = Field(default_factory=list)
    case_turns: List[SynthesisClaim] = Field(default_factory=list)
    research_status: str
    warnings: List[str] = Field(default_factory=list)
    source_refs: List[SourceRef] = Field(default_factory=list)
    generated_at: str

class AnalysisRunResult(BaseModel):
    case_revision: int
    derived_factual_state: Optional[Dict] = None
    legal_requirements: List[LegalRequirement] = Field(default_factory=list)
    issue_analyses: List[IssueAnalysis] = Field(default_factory=list)
    argument_set: Optional[ArgumentSet] = None
    preliminary_assessment: Optional[PreliminaryAssessment] = None
