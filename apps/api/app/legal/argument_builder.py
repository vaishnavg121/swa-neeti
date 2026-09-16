from uuid import UUID
from typing import List, Optional
from app.legal.reasoning_models import (
    IssueAnalysis,
    LegalPosition,
    LegalArgument,
    ArgumentType,
    CaseTurn,
    RequirementEvaluationStatus
)

class ArgumentBuilder:
    """
    Constructs the structured argumentation tree (F2) from the base requirement 
    evaluations and conditional branches computed in F1.
    """

    @classmethod
    def extract_case_turns(cls, analysis: IssueAnalysis) -> List[CaseTurn]:
        """
        Identifies case turns deterministically by analyzing conditional reasoning branches 
        that alter the ultimate evaluation status of requirements.
        """
        turns = []
        for branch in analysis.conditional_branches:
            # If the branch proposes a SATISFIED or UNSATISFIED evaluation that differs 
            # from the canonical UNCERTAIN/DISPUTED state, it's a material case turn.
            for branch_eval in branch.requirement_evaluations:
                # Find matching canonical evaluation
                canonical_eval = next((e for e in analysis.requirement_evaluations if e.requirement_id == branch_eval.requirement_id), None)
                
                if canonical_eval and canonical_eval.status in [RequirementEvaluationStatus.DISPUTED, RequirementEvaluationStatus.UNCERTAIN]:
                    if branch_eval.status in [RequirementEvaluationStatus.SATISFIED, RequirementEvaluationStatus.UNSATISFIED]:
                        turn = CaseTurn(
                            description=f"Resolving the factual dispute (assuming '{branch.assumed_value}') materially changes the application of requirement {branch_eval.requirement_id}.",
                            pivotal_fact_ids=[branch.fact_proposition_id],
                            pivotal_legal_proposition_ids=canonical_eval.supporting_legal_proposition_ids
                        )
                        turns.append(turn)
                        
        return turns

