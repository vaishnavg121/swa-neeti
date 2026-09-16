import uuid
from typing import List, Dict, Optional, Tuple
from enum import Enum
from app.domain.models_v2 import (
    CanonicalCase,
    ClarificationQuestion,
    ClarificationQuestionStatus,
    ClarificationAnswer,
    ClarificationAnswerDisposition,
    ClarificationBatch,
    ClarificationBatchStatus,
    Assertion,
    AssertionSource,
    Fact,
    ProvenanceRef
)

class ClarificationException(Exception):
    pass

class ClarificationQuestionResolver:
    """Matches new question proposals against semantic history to prevent duplicates and keep stable IDs."""
    
    @staticmethod
    def resolve(new_semantic_key: str, existing_questions: List[ClarificationQuestion]) -> Optional[ClarificationQuestion]:
        for q in existing_questions:
            if q.semantic_key == new_semantic_key:
                return q
        return None

class ClarificationLifecycleValidator:
    """Validates state transitions for questions."""
    
    VALID_TRANSITIONS = {
        ClarificationQuestionStatus.OPEN: [
            ClarificationQuestionStatus.ANSWERED,
            ClarificationQuestionStatus.UNKNOWN,
            ClarificationQuestionStatus.DECLINED,
            ClarificationQuestionStatus.OBSOLETE,
            ClarificationQuestionStatus.RESOLVED
        ],
        ClarificationQuestionStatus.ANSWERED: [
            ClarificationQuestionStatus.RESOLVED,
            ClarificationQuestionStatus.CONTRADICTED,
            ClarificationQuestionStatus.OBSOLETE
        ],
        ClarificationQuestionStatus.UNKNOWN: [
            ClarificationQuestionStatus.RESOLVED,
            ClarificationQuestionStatus.OBSOLETE
        ],
        ClarificationQuestionStatus.DECLINED: [
            ClarificationQuestionStatus.RESOLVED,
            ClarificationQuestionStatus.OBSOLETE
        ],
        ClarificationQuestionStatus.RESOLVED: [
            ClarificationQuestionStatus.CONTRADICTED
        ]
    }
    
    @classmethod
    def validate_transition(cls, current: ClarificationQuestionStatus, target: ClarificationQuestionStatus) -> bool:
        if current == target:
            return True
        allowed = cls.VALID_TRANSITIONS.get(current, [])
        return target in allowed

class ClarificationBatchProcessor:
    """Applies a clarification batch atomically to a CanonicalCase."""
    
    @staticmethod
    def apply_batch(case: CanonicalCase, batch: ClarificationBatch, answers: List[ClarificationAnswer]) -> bool:
        if batch.status != ClarificationBatchStatus.OPEN:
            raise ClarificationException(f"Batch {batch.id} is not OPEN. Current status: {batch.status.value}")
            
        if batch.input_case_revision != case.revision:
            batch.status = ClarificationBatchStatus.STALE
            raise ClarificationException("STALE_BATCH: Case revision has changed since batch was generated.")
            
        # Validate all questions belong to the batch and case
        batch_question_ids = set(batch.question_ids)
        case_questions_map = {q.id: q for q in case.clarification_questions}
        
        for ans in answers:
            if ans.question_id not in batch_question_ids:
                raise ClarificationException(f"Question {ans.question_id} not in batch {batch.id}")
            if ans.question_id not in case_questions_map:
                raise ClarificationException(f"UNKNOWN_QUESTION: {ans.question_id}")
                
            q = case_questions_map[ans.question_id]
            if q.status not in [ClarificationQuestionStatus.OPEN]:
                raise ClarificationException(f"QUESTION_NOT_OPEN: {q.id} is {q.status.value}")
                
        # Atomic apply - apply everything or nothing
        new_assertions = []
        for ans in answers:
            q = case_questions_map[ans.question_id]
            
            target_status = None
            if ans.disposition == ClarificationAnswerDisposition.ASSERTED:
                target_status = ClarificationQuestionStatus.ANSWERED
                # Create user assertion
                new_assertions.append(Assertion(
                    id=uuid.uuid4(),
                    content=ans.text,
                    source=AssertionSource.USER_CLARIFICATION,
                    provenance=ProvenanceRef(source_id=ans.id, metadata={"question_id": str(q.id), "batch_id": str(batch.id)})
                ))
            elif ans.disposition == ClarificationAnswerDisposition.UNKNOWN:
                target_status = ClarificationQuestionStatus.UNKNOWN
                # DO NOT CREATE ASSERTION FOR UNKNOWN!
            elif ans.disposition == ClarificationAnswerDisposition.DECLINED:
                target_status = ClarificationQuestionStatus.DECLINED
            elif ans.disposition == ClarificationAnswerDisposition.AMBIGUOUS:
                target_status = ClarificationQuestionStatus.ANSWERED
            else:
                raise ClarificationException(f"INVALID_DISPOSITION: {ans.disposition}")
                
            if not ClarificationLifecycleValidator.validate_transition(q.status, target_status):
                raise ClarificationException(f"Invalid transition for {q.id}: {q.status} -> {target_status}")
                
            q.status = target_status
            case.clarification_answers.append(ans)
            
        case.assertions.extend(new_assertions)
        batch.status = ClarificationBatchStatus.APPLIED
        case.revision += 1 # ATOMIC INCREMENT
        return True
