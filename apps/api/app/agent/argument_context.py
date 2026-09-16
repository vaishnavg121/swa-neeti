from typing import List, Dict, Any, Optional
from uuid import UUID
from pydantic import BaseModel
from app.legal.reasoning_models import IssueAnalysis, RequirementEvaluationStatus, LegalArgument
from app.legal.factual_models import DerivedFactualState, EpistemicState
from app.legal.research_models import CandidateLegalProposition, ResearchGapType

class FactContextItem(BaseModel):
    fact_id: UUID
    statement: str
    epistemic_state: str

class LegalContextItem(BaseModel):
    legal_proposition_id: UUID
    authority_id: Optional[str]
    statement: str
    is_adverse: bool = False

class ArgumentContext(BaseModel):
    issue_id: UUID
    research_gaps: List[str]
    facts: List[FactContextItem]
    legal_propositions: List[LegalContextItem]
    requirements: List[Dict[str, Any]]
    
class ArgumentContextBuilder:
    @classmethod
    def build_primary_context(cls, 
                              analysis: IssueAnalysis, 
                              derived_state: DerivedFactualState, 
                              legal_propositions: List[CandidateLegalProposition]) -> ArgumentContext:
        """
        Builds the strict, bounded context for the Primary Argument LLM.
        """
        facts = []
        for f in derived_state.active_facts:
            facts.append(FactContextItem(fact_id=f.proposition_id, statement=f.value, epistemic_state=f.epistemic_state.value))
        for f in derived_state.disputed_facts:
            facts.append(FactContextItem(fact_id=f.proposition_id, statement=f.value, epistemic_state=f.epistemic_state.value))
        for f in derived_state.contradicted_facts:
            facts.append(FactContextItem(fact_id=f.proposition_id, statement=f.value, epistemic_state=f.epistemic_state.value))
        for f in derived_state.uncertain_facts:
            facts.append(FactContextItem(fact_id=f.proposition_id, statement=f.value, epistemic_state=f.epistemic_state.value))
            
        legal_items = []
        for prop in legal_propositions:
            is_adv = any(prop.proposition_id in e.adverse_legal_proposition_ids for e in analysis.requirement_evaluations)
            legal_items.append(LegalContextItem(
                legal_proposition_id=prop.proposition_id,
                authority_id=prop.judgment_id or prop.source_provision_id,
                statement=prop.exact_source_span,
                is_adverse=is_adv
            ))
            
        reqs = []
        for r in analysis.requirement_evaluations:
            reqs.append({
                "requirement_id": r.requirement_id,
                "status": r.status.value,
                "supporting_facts": r.supporting_fact_ids,
                "conflicting_facts": r.conflicting_fact_ids
            })
            
        return ArgumentContext(
            issue_id=analysis.issue_id,
            research_gaps=analysis.research_gaps,
            facts=facts,
            legal_propositions=legal_items,
            requirements=reqs
        )

