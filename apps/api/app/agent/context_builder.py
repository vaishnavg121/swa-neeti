from dataclasses import dataclass, field
from typing import List, Optional
from uuid import UUID

from app.domain.models import CaseState, FactStatus
from app.legal.corpus import CorpusCapabilities
from app.legal.research_models import CandidateLegalIssue, ResearchQuestion
from app.legal.reasoning_graph import SupportMatrixService, IssueSupportMatrix, EvidenceSufficiency


@dataclass(frozen=True)
class ResearchContext:
    case_id: UUID
    jurisdiction: Optional[str]
    facts: List[dict]
    active_issues: List[dict]
    answered_questions: List[dict]
    corpus_capabilities: CorpusCapabilities
    evidence_sufficiency: Optional[str] = None
    derived_factual_state: List[dict] = field(default_factory=list)


from app.legal.factual_models import DerivedFactualState, EpistemicState

class EvidenceContextBuilder:
    """
    Builds context projections specific to evidence mapping and sufficiency.
    E2 Requirement: Inject evidence-derived facts into issue and research planning.
    """
    
    @classmethod
    def for_analysis(cls, state: CaseState, support_matrix: IssueSupportMatrix, derived_factual_state: Optional[DerivedFactualState] = None) -> dict:
        """
        Extracts a consolidated view of factual state and evidence sufficiency for the whole case.
        """
        facts = []
        if derived_factual_state:
            for fact in derived_factual_state.active_facts:
                facts.append({
                    "statement": fact.value,
                    "status": "EVIDENCE_SUPPORTED" if fact.epistemic_state == EpistemicState.SUPPORTED else "USER_ASSERTED"
                })
            for fact in derived_factual_state.disputed_facts + derived_factual_state.contradicted_facts:
                facts.append({
                    "statement": fact.value,
                    "status": "EVIDENCE_CONTRADICTED"
                })
            for fact in derived_factual_state.uncertain_facts:
                facts.append({
                    "statement": fact.value,
                    "status": "USER_ASSERTED"
                })
        else:
            # Fallback to legacy SupportMatrix 
            for fact in state.established_facts:
                supported = fact.id in support_matrix.established_facts
                facts.append({
                    "statement": fact.statement,
                    "status": "EVIDENCE_SUPPORTED" if supported else "USER_ASSERTED"
                })
            for fact in state.disputed_facts:
                facts.append({
                    "statement": fact.statement,
                    "status": "EVIDENCE_CONTRADICTED"
                })
            
        return {
            "evidence_sufficiency": support_matrix.evidence_sufficiency.value if support_matrix else "UNKNOWN",
            "facts": facts,
            "unresolved_gaps": len(derived_factual_state.unresolved_fact_keys) if derived_factual_state else len(state.missing_facts)
        }


class ResearchContextBuilder:
    """
    Deterministically projects a canonical CaseState and CorpusCapabilities into a 
    bounded context for research/issue planning to prevent context bloat.
    """
    
    @classmethod
    def for_case(cls, state: CaseState, capabilities: CorpusCapabilities, support_matrix: Optional[IssueSupportMatrix] = None, derived_state: Optional[DerivedFactualState] = None) -> ResearchContext:
        """Projects the entire case for initial issue hypothesis generation."""
        facts = [
            {"fact_key": f.question, "status": f.status, "proposition": f.proposition or "Unknown"} 
            for f in getattr(state, "missing_facts", [])
        ]
        
        active_issues = []
        answered_questions = []
        
        derived = []
        sufficiency = None
        if support_matrix or derived_state:
            analysis = EvidenceContextBuilder.for_analysis(state, support_matrix, derived_state)
            derived = analysis["facts"]
            sufficiency = analysis["evidence_sufficiency"]
            
        return ResearchContext(
            case_id=state.case_id,
            jurisdiction=state.jurisdiction if hasattr(state, "jurisdiction") else "India",
            facts=facts,
            active_issues=active_issues,
            answered_questions=answered_questions,
            corpus_capabilities=capabilities,
            evidence_sufficiency=sufficiency,
            derived_factual_state=derived
        )
        
    @classmethod
    def for_issue(cls, state: CaseState, issue: CandidateLegalIssue, capabilities: CorpusCapabilities, support_matrix: Optional[IssueSupportMatrix] = None, derived_state: Optional[DerivedFactualState] = None) -> ResearchContext:
        """Projects the case specifically scoped for answering a single active issue."""
        all_facts = getattr(state, "missing_facts", [])
        facts = []
        for f in all_facts:
            facts.append({"fact_key": f.question, "status": f.status, "proposition": f.proposition or "Unknown"})
            
        derived = []
        sufficiency = None
        if support_matrix or derived_state:
            analysis = EvidenceContextBuilder.for_analysis(state, support_matrix, derived_state)
            derived = analysis["facts"]
            sufficiency = analysis["evidence_sufficiency"]
            
        return ResearchContext(
            case_id=state.case_id,
            jurisdiction=state.jurisdiction if hasattr(state, "jurisdiction") else "India",
            facts=facts,
            active_issues=[{"issue_id": str(issue.issue_id), "label": issue.label}],
            answered_questions=[],
            corpus_capabilities=capabilities,
            evidence_sufficiency=sufficiency,
            derived_factual_state=derived
        )
