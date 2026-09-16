import pytest
from uuid import uuid4
from app.legal.reasoning_models import (
    LegalRequirement, RequirementEvaluation, RequirementEvaluationStatus,
    IssueAnalysis, IssueAnalysisStatus, ArgumentType, LegalArgument, LegalPosition, CaseTurn, ConditionalReasoningBranch
)
from app.legal.argument_builder import ArgumentBuilder

def test_limitation_argument_tree_fixture():
    # Setup IDs
    issue_id = uuid4()
    req_r1_id = uuid4()
    auth_p12_id = uuid4()
    auth_p23_id = uuid4()
    fact_due_date_id = uuid4()
    evidence_e17_id = uuid4()
    evidence_15july_id = uuid4()
    branch_30_june_id = uuid4()
    
    # Base canonical analysis (F1 output)
    canonical_eval = RequirementEvaluation(
        requirement_id=req_r1_id,
        status=RequirementEvaluationStatus.DISPUTED,
        rationale="Due date is disputed",
        supporting_legal_proposition_ids=[auth_p12_id]
    )
    
    # Conditional branches
    branch_30_june = ConditionalReasoningBranch(
        branch_id=branch_30_june_id,
        fact_proposition_id=fact_due_date_id,
        assumed_value="30 June",
        requirement_evaluations=[
            RequirementEvaluation(
                requirement_id=req_r1_id,
                status=RequirementEvaluationStatus.SATISFIED,
                rationale="Action filed within limit if 30 June"
            )
        ]
    )
    
    analysis = IssueAnalysis(
        issue_id=issue_id,
        status=IssueAnalysisStatus.MIXED,
        requirement_evaluations=[canonical_eval],
        conditional_branches=[branch_30_june]
    )
    
    # F2: Construct the argument tree manually as an LLM/builder would do
    # Position A
    pos_a_arg = LegalArgument(
        argument_type=ArgumentType.MAIN,
        title="Limitation period satisfied",
        rationale="If due date is 30 June, requirement R1 is met per authority P12.",
        supporting_requirement_evaluations=[req_r1_id],
        supporting_authorities=[auth_p12_id],
        conditional_branch_id=branch_30_june_id
    )
    pos_a = LegalPosition(stance="Action is within limitation", arguments=[pos_a_arg])
    
    # Position B
    pos_b_rebuttal = LegalArgument(
        argument_type=ArgumentType.REBUTTAL,
        title="Source E17 corroborates 30 June interpretation",
        rationale="E17 context indicates original intent for 30 June.",
        evidence_references=[evidence_e17_id]
    )
    
    pos_b_arg = LegalArgument(
        argument_type=ArgumentType.COUNTERARGUMENT,
        title="Attacks due-date premise",
        rationale="Evidence points to 15 July, triggering P23 bar.",
        attacks_premise="Conditional fact: Due date = 30 June",
        evidence_references=[evidence_15july_id],
        supporting_authorities=[auth_p23_id],
        rebuttals=[pos_b_rebuttal]
    )
    pos_b = LegalPosition(stance="Action is barred by limitation", arguments=[pos_b_arg])
    
    # Case Turns extraction (deterministic)
    turns = ArgumentBuilder.extract_case_turns(analysis)
    
    # Attach to analysis
    analysis.positions = [pos_a, pos_b]
    analysis.case_turns = turns
    
    # Assertions on the constructed structure
    assert len(analysis.positions) == 2
    assert analysis.positions[0].arguments[0].conditional_branch_id == branch_30_june_id
    assert len(analysis.positions[1].arguments[0].rebuttals) == 1
    assert analysis.positions[1].arguments[0].rebuttals[0].evidence_references == [evidence_e17_id]
    
    # Verify Case Turn logic
    assert len(analysis.case_turns) == 1
    assert analysis.case_turns[0].pivotal_fact_ids == [fact_due_date_id]
    assert "materially changes the application" in analysis.case_turns[0].description
