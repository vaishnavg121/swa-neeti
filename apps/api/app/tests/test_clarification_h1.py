import pytest
import uuid
from typing import List
from app.domain.models_v2 import (
    CanonicalCase, ClarificationQuestion, ClarificationQuestionStatus,
    ClarificationBatch, ClarificationBatchStatus, ClarificationAnswer, ClarificationAnswerDisposition
)
from app.legal.clarification_service import (
    ClarificationBatchProcessor, ClarificationQuestionResolver, ClarificationException, ClarificationLifecycleValidator
)

def build_case() -> CanonicalCase:
    return CanonicalCase(id=uuid.uuid4(), revision=1)

def test_unknown_regression_no_fact_created():
    case = build_case()
    q_id = uuid.uuid4()
    q = ClarificationQuestion(
        id=q_id, case_id=case.id, semantic_key="due_date", 
        current_wording="When was it due?", reason="Limitation"
    )
    case.clarification_questions.append(q)
    
    batch = ClarificationBatch(id=uuid.uuid4(), case_id=case.id, input_case_revision=1, question_ids=[q_id])
    
    ans = ClarificationAnswer(
        question_id=q_id, text="I don't know", disposition=ClarificationAnswerDisposition.UNKNOWN
    )
    
    ClarificationBatchProcessor.apply_batch(case, batch, [ans])
    
    # Verify NO assertion was created for UNKNOWN
    assert len(case.assertions) == 0
    assert q.status == ClarificationQuestionStatus.UNKNOWN
    assert case.revision == 2

def test_stale_batch_rejected():
    case = build_case()
    q_id = uuid.uuid4()
    q = ClarificationQuestion(
        id=q_id, case_id=case.id, semantic_key="signed", 
        current_wording="Signed?", reason="Exec"
    )
    case.clarification_questions.append(q)
    
    # Case mutated externally
    case.revision = 2
    
    # Batch generated against revision 1
    batch = ClarificationBatch(id=uuid.uuid4(), case_id=case.id, input_case_revision=1, question_ids=[q_id])
    ans = ClarificationAnswer(question_id=q_id, text="Yes", disposition=ClarificationAnswerDisposition.ASSERTED)
    
    with pytest.raises(ClarificationException) as e:
        ClarificationBatchProcessor.apply_batch(case, batch, [ans])
        
    assert "STALE_BATCH" in str(e.value)
    assert batch.status == ClarificationBatchStatus.STALE
    assert case.revision == 2 # Unchanged

def test_atomic_failure_no_partial_apply():
    case = build_case()
    q1 = ClarificationQuestion(id=uuid.uuid4(), case_id=case.id, semantic_key="k1", current_wording="Q1", reason="R1")
    q2 = ClarificationQuestion(id=uuid.uuid4(), case_id=case.id, semantic_key="k2", current_wording="Q2", reason="R2")
    case.clarification_questions.extend([q1, q2])
    
    batch = ClarificationBatch(id=uuid.uuid4(), case_id=case.id, input_case_revision=1, question_ids=[q1.id, q2.id])
    
    ans1 = ClarificationAnswer(question_id=q1.id, text="Valid", disposition=ClarificationAnswerDisposition.ASSERTED)
    # ans2 targets non-existent question in batch
    ans2 = ClarificationAnswer(question_id=uuid.uuid4(), text="Invalid", disposition=ClarificationAnswerDisposition.ASSERTED)
    
    with pytest.raises(ClarificationException):
        ClarificationBatchProcessor.apply_batch(case, batch, [ans1, ans2])
        
    assert len(case.assertions) == 0
    assert case.revision == 1
    assert q1.status == ClarificationQuestionStatus.OPEN

def test_stable_question_id_resolver():
    q1 = ClarificationQuestion(id=uuid.uuid4(), case_id=uuid.uuid4(), semantic_key="due_date", current_wording="When due?", reason="")
    
    resolved = ClarificationQuestionResolver.resolve("due_date", [q1])
    assert resolved is not None
    assert resolved.id == q1.id
    
    resolved_new = ClarificationQuestionResolver.resolve("amount", [q1])
    assert resolved_new is None

def test_evidence_resolution():
    # If evidence resolves a question, we transition it via validator
    assert ClarificationLifecycleValidator.validate_transition(ClarificationQuestionStatus.UNKNOWN, ClarificationQuestionStatus.RESOLVED)
    assert ClarificationLifecycleValidator.validate_transition(ClarificationQuestionStatus.OPEN, ClarificationQuestionStatus.RESOLVED)
    
    # But not resolved back to open
    assert not ClarificationLifecycleValidator.validate_transition(ClarificationQuestionStatus.RESOLVED, ClarificationQuestionStatus.OPEN)

def test_contradiction():
    assert ClarificationLifecycleValidator.validate_transition(ClarificationQuestionStatus.ANSWERED, ClarificationQuestionStatus.CONTRADICTED)
    assert ClarificationLifecycleValidator.validate_transition(ClarificationQuestionStatus.RESOLVED, ClarificationQuestionStatus.CONTRADICTED)
