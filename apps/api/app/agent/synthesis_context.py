from typing import List, Dict, Any, Optional
from uuid import UUID
from pydantic import BaseModel
from app.legal.reasoning_models import IssueAnalysis, ArgumentSet, CaseTurn, IssueAnalysisStatus
from app.legal.factual_models import DerivedFactualState

class SynthesisContextBuilder:
    @classmethod
    def build_context(cls,
                      derived_state: DerivedFactualState,
                      issue_analyses: List[IssueAnalysis],
                      argument_sets: List[ArgumentSet],
                      research_sufficiency: str,
                      research_gaps: List[str]) -> Dict[str, Any]:
        """
        Builds the strict, bounded context for the F3 Synthesis LLM.
        """
        # Group facts by epistemic state to avoid flattening
        facts = {
            "USER_ASSERTED": [{"id": f.proposition_id, "text": f.value} for f in derived_state.active_facts], # Simplification
            "SUPPORTED": [{"id": f.proposition_id, "text": f.value} for f in derived_state.active_facts if f.epistemic_state.value == "SUPPORTED"],
            "DISPUTED": [{"id": f.proposition_id, "text": f.value} for f in derived_state.disputed_facts],
            "UNCERTAIN": [{"id": f.proposition_id, "text": f.value} for f in derived_state.uncertain_facts],
            "UNKNOWN": [{"id": f.proposition_id, "text": f.value} for f in derived_state.unknown_facts],
            "CONTRADICTED": [{"id": f.proposition_id, "text": f.value} for f in derived_state.contradicted_facts]
        }
        
        issues = []
        for analysis in issue_analyses:
            reqs = [{"id": r.requirement_id, "status": r.status.value} for r in analysis.requirement_evaluations]
            issues.append({
                "issue_id": analysis.issue_id,
                "status": analysis.status.value,
                "requirements": reqs
            })
            
        args = []
        for arg_set in argument_sets:
            for a in arg_set.primary_arguments + arg_set.counterarguments + arg_set.rebuttals:
                args.append({
                    "id": a.argument_id,
                    "type": a.argument_type.value,
                    "status": a.status.value,
                    "conclusion": a.conclusion
                })
                
        return {
            "facts_by_state": facts,
            "issues": issues,
            "arguments": args,
            "research_status": research_sufficiency,
            "research_gaps": research_gaps
        }
