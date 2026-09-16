from uuid import UUID, uuid4
from typing import List, Dict, Optional
from app.legal.reasoning_models import (
    LegalRequirement, RequirementEvaluation, RequirementEvaluationStatus,
    ConditionalReasoningBranch, IssueAnalysis, IssueAnalysisStatus, RequirementImportance
)
from app.legal.factual_models import DerivedFactualState, EpistemicState
from app.legal.research_models import CandidateLegalProposition, ResearchGapType

class RequirementEvaluator:
    @classmethod
    def evaluate(cls,
                 requirement: LegalRequirement,
                 derived_state: DerivedFactualState,
                 legal_propositions: List[CandidateLegalProposition],
                 research_gaps: List[str],
                 adverse_legal_proposition_ids: List[UUID] = None) -> RequirementEvaluation:
        
        evaluation = RequirementEvaluation(
            requirement_id=requirement.requirement_id,
            status=RequirementEvaluationStatus.NOT_EVALUATED,
            rationale=""
        )

        # 1. Research Sufficiency Gate
        if research_gaps:
            evaluation.status = RequirementEvaluationStatus.INSUFFICIENT_RESEARCH
            evaluation.rationale = "Research is insufficient to definitively evaluate this requirement."
            return evaluation

        # 2. Fact Dependency Resolution
        missing_dependencies = []
        conflicting_facts = []
        supporting_facts = []
        
        for req_fact_id in requirement.required_fact_proposition_ids:
            fact_found = False
            for fact in derived_state.active_facts:
                if fact.proposition_id == req_fact_id or fact.candidate_id == req_fact_id:
                    supporting_facts.append(fact.proposition_id)
                    fact_found = True
                    break
            if not fact_found:
                for fact in derived_state.contradicted_facts + derived_state.disputed_facts:
                    if fact.proposition_id == req_fact_id or fact.candidate_id == req_fact_id:
                        conflicting_facts.append(fact.proposition_id)
                        fact_found = True
                        break
            if not fact_found:
                for fact in derived_state.uncertain_facts:
                    if fact.proposition_id == req_fact_id or fact.candidate_id == req_fact_id:
                        missing_dependencies.append(fact.proposition_id)
                        fact_found = True
                        break
            if not fact_found:
                missing_dependencies.append(req_fact_id)

        evaluation.supporting_fact_ids = supporting_facts
        evaluation.conflicting_fact_ids = conflicting_facts
        evaluation.unresolved_dependencies = [str(f) for f in missing_dependencies]

        # 3. Deterministic Evaluation Logic
        if adverse_legal_proposition_ids:
            evaluation.adverse_legal_proposition_ids = adverse_legal_proposition_ids
            evaluation.status = RequirementEvaluationStatus.UNCERTAIN
            evaluation.rationale = "Adverse authority exists, evaluation is uncertain or mixed."
        elif conflicting_facts:
            evaluation.status = RequirementEvaluationStatus.DISPUTED
            evaluation.rationale = "Required factual elements are disputed by conflicting evidence."
        elif missing_dependencies:
            evaluation.status = RequirementEvaluationStatus.UNCERTAIN
            evaluation.rationale = "Required factual elements are missing or unassessed."
        elif supporting_facts:
            evaluation.status = RequirementEvaluationStatus.SATISFIED
            evaluation.rationale = "Factual dependencies are supported by evidence."
        elif not requirement.required_fact_proposition_ids:
            # Pure legal requirement with no factual dependency (e.g. purely threshold question)
            if requirement.supporting_legal_proposition_ids:
                evaluation.status = RequirementEvaluationStatus.SATISFIED
                evaluation.rationale = "Legal requirement satisfied by supported authority."
            else:
                evaluation.status = RequirementEvaluationStatus.INSUFFICIENT_RESEARCH
                evaluation.rationale = "No legal authority cited for requirement."
        
        # 4. Legal Proposition Dependency
        if requirement.supporting_legal_proposition_ids:
            evaluation.supporting_legal_proposition_ids = requirement.supporting_legal_proposition_ids

        return evaluation


class IssueAnalyzer:
    @classmethod
    def analyze(cls,
                issue_id: UUID,
                evaluations: List[RequirementEvaluation],
                requirements: List[LegalRequirement],
                research_gaps: List[str]) -> IssueAnalysis:
        
        analysis = IssueAnalysis(
            issue_id=issue_id,
            status=IssueAnalysisStatus.UNRESOLVED,
            requirement_evaluations=evaluations,
            research_gaps=research_gaps
        )
        
        if research_gaps:
            analysis.status = IssueAnalysisStatus.INSUFFICIENT_RESEARCH
            return analysis
            
        req_map = {r.requirement_id: r for r in requirements}
        
        has_disputed_material = False
        has_unsatisfied_material = False
        has_uncertain_material = False
        
        for eval in evaluations:
            req = req_map.get(eval.requirement_id)
            if not req:
                continue
                
            if req.importance == RequirementImportance.REQUIRED:
                if eval.status == RequirementEvaluationStatus.UNSATISFIED:
                    has_unsatisfied_material = True
                elif eval.status == RequirementEvaluationStatus.DISPUTED:
                    has_disputed_material = True
                elif eval.status in [RequirementEvaluationStatus.UNCERTAIN, RequirementEvaluationStatus.NOT_EVALUATED]:
                    has_uncertain_material = True
                    
        if has_unsatisfied_material:
            analysis.status = IssueAnalysisStatus.NOT_SUPPORTED
        elif has_disputed_material:
            analysis.status = IssueAnalysisStatus.MIXED
        elif has_uncertain_material:
            analysis.status = IssueAnalysisStatus.UNCERTAIN
        else:
            analysis.status = IssueAnalysisStatus.SUPPORTED
            
        return analysis

