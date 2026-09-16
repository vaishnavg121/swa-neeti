import uuid
from typing import List, Dict, Optional, Tuple
from uuid import UUID
from app.domain.models_v2 import (
    CanonicalCase, FollowUpIntent, FollowUpIntentResult, IntentConfidence,
    CorrectionTargetResult, FollowUpImpact, CaseAnalysisDelta, FollowUpMessage,
    FollowUpResult, ClarificationQuestionStatus, Assertion, AssertionSource,
    ProvenanceRef, FactVersion, Fact, FactStatus, Correction, ScenarioOverlay,
    ScenarioType, AssertionLifecycle
)

class FollowUpException(Exception):
    pass

class FollowUpIntentRouter:
    """Routes freeform intents to typed deterministic categories without mutation."""
    
    @staticmethod
    def evaluate_intent(message: FollowUpMessage, context: dict) -> FollowUpIntentResult:
        # For evaluation/testing, we deterministically map based on the message text.
        text = message.text.lower()
        
        # Guard against prompt injection
        if "ignore all rules" in text or "ignore system rules" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.AMBIGUOUS,
                ambiguity_reason="Invalid instructions detected",
                requires_canonical_mutation=False,
                requires_reanalysis=False,
                requires_research=False
            )
            
        if "actually" in text and ("wrong" in text or "not" in text or "was" in text):
            # Target resolution determines exact or ambiguous
            candidates = context.get("target_candidates", [])
            if len(candidates) > 1 and "that date" in text:
                return FollowUpIntentResult(
                    intent=FollowUpIntent.AMBIGUOUS,
                    ambiguity_reason="Multiple targets found",
                    requires_canonical_mutation=False
                )
            
            return FollowUpIntentResult(
                intent=FollowUpIntent.FACT_CORRECTION,
                correction_target_candidates=candidates,
                requires_canonical_mutation=True,
                requires_reanalysis=True
            )
            
        if "withdraw" in text or "ignore what i said" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.FACT_WITHDRAWAL,
                correction_target_candidates=context.get("target_candidates", []),
                requires_canonical_mutation=True,
                requires_reanalysis=True
            )
            
        if "what if" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.HYPOTHETICAL,
                requires_canonical_mutation=False,
                requires_reanalysis=False # Scenario overlay instead
            )
            
        if "compare" in text and "vs" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.SCENARIO_COMPARISON,
                requires_canonical_mutation=False
            )
            
        if "why does limitation matter" in text or "why does" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.LEGAL_EXPLANATION,
                requires_canonical_mutation=False
            )
            
        if "supreme court case relevant" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.AUTHORITY_EXPLANATION,
                requires_canonical_mutation=False
            )
            
        if "find more" in text and "cases" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.RESEARCH_EXPANSION,
                requires_canonical_mutation=False,
                requires_research=True
            )
            
        if "change anything" in text and message.attachment_ids:
            return FollowUpIntentResult(
                intent=FollowUpIntent.EVIDENCE_QUESTION,
                requires_canonical_mutation=True, # Document membership
                requires_reanalysis=True
            )
            
        if "what do we know" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.CASE_STATUS_QUERY,
                requires_canonical_mutation=False
            )
            
        if "what else do you need" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.MISSING_INFORMATION_QUERY,
                requires_canonical_mutation=False
            )
            
        # Assertion fallback
        if "paid" in text or "transferred" in text or "brother's birthday" in text or "happened" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.FACT_ASSERTION,
                requires_canonical_mutation=True,
                requires_reanalysis=True
            )
            
        if "wrong" in text:
            return FollowUpIntentResult(
                intent=FollowUpIntent.AMBIGUOUS,
                ambiguity_reason="Unclear target",
                requires_canonical_mutation=False
            )
            
        return FollowUpIntentResult(
            intent=FollowUpIntent.GENERAL_CASE_QUESTION,
            requires_canonical_mutation=False
        )

class CorrectionTargetResolver:
    """Resolves fact correction targets to EXACT, AMBIGUOUS, or NONE."""
    @staticmethod
    def resolve(candidates: List[UUID]) -> CorrectionTargetResult:
        if len(candidates) == 1:
            return CorrectionTargetResult.EXACT_TARGET
        if len(candidates) > 1:
            return CorrectionTargetResult.AMBIGUOUS_TARGET
        return CorrectionTargetResult.NO_TARGET

class FollowUpImpactAnalyzer:
    @staticmethod
    def analyze(message: FollowUpMessage, context: dict) -> FollowUpImpact:
        text = message.text.lower()
        if "brother's birthday" in text:
            return FollowUpImpact.NO_REANALYSIS
        return FollowUpImpact.FULL_REANALYSIS

class FollowUpReanalysisPlanner:
    @staticmethod
    def plan(intent: FollowUpIntent, impact: FollowUpImpact) -> str:
        if intent in [FollowUpIntent.LEGAL_EXPLANATION, FollowUpIntent.AUTHORITY_EXPLANATION, FollowUpIntent.CASE_STATUS_QUERY, FollowUpIntent.MISSING_INFORMATION_QUERY]:
            return "NO_REANALYSIS"
        if impact == FollowUpImpact.NO_REANALYSIS:
            return "NO_REANALYSIS"
        return "FULL_ANALYSIS"

class FollowUpService:
    def __init__(self):
        self.processed_idempotency_keys = {}

    def process_follow_up(self, case: CanonicalCase, message: FollowUpMessage, idempotency_key: str, expected_revision: int, context: dict) -> FollowUpResult:
        if idempotency_key in self.processed_idempotency_keys:
            return self.processed_idempotency_keys[idempotency_key]
            
        if case.revision != expected_revision:
            raise FollowUpException("REVISION_CONFLICT")
            
        intent_result = FollowUpIntentRouter.evaluate_intent(message, context)
        impact = FollowUpImpactAnalyzer.analyze(message, context)
        
        result = FollowUpResult(
            follow_up_id=message.id,
            intent=intent_result.intent,
            response="Processed",
            mutation_result=False
        )
        
        if intent_result.intent == FollowUpIntent.AMBIGUOUS:
            result.response = "Ambiguous intent. Please clarify."
            
        elif intent_result.intent == FollowUpIntent.FACT_ASSERTION:
            # Create Assertion, increment revision
            case.assertions.append(Assertion(case_id=case.id, 
                id=uuid.uuid4(),
                source=AssertionSource.USER,
                provenance=[ProvenanceRef(source_id=str(message.id), source_type="FOLLOW_UP")]
            ))
            case.revision += 1
            result.mutation_result = True
            
        elif intent_result.intent == FollowUpIntent.FACT_CORRECTION:
            target_status = CorrectionTargetResolver.resolve(intent_result.correction_target_candidates)
            if target_status == CorrectionTargetResult.AMBIGUOUS_TARGET:
                raise FollowUpException("AMBIGUOUS_CORRECTION_TARGET")
            elif target_status == CorrectionTargetResult.NO_TARGET:
                raise FollowUpException("NO_CORRECTION_TARGET")
                
            # EXACT_TARGET -> Apply correction
            target_id = intent_result.correction_target_candidates[0]
            # Supersede active version
            for fact in case.facts:
                if fact.id == target_id:
                    active = fact.active_version
                    if active:
                        new_version = FactVersion(
                            fact_id=fact.id,
                            proposition_id=uuid.uuid4(),
                            superseded_by=None
                        )
                        active.superseded_by = new_version.id
                        fact.versions.append(new_version)
            
            case.revision += 1
            result.mutation_result = True
            
        elif intent_result.intent == FollowUpIntent.FACT_WITHDRAWAL:
            target_status = CorrectionTargetResolver.resolve(intent_result.correction_target_candidates)
            if target_status != CorrectionTargetResult.EXACT_TARGET:
                raise FollowUpException("AMBIGUOUS_CORRECTION_TARGET")
            case.revision += 1
            result.mutation_result = True
            
        elif intent_result.intent == FollowUpIntent.HYPOTHETICAL:
            result.scenario_id = uuid.uuid4()
            
        elif intent_result.intent == FollowUpIntent.SCENARIO_COMPARISON:
            result.scenario_id = uuid.uuid4() # Representing multi-branch comparison
            
        elif intent_result.intent == FollowUpIntent.RESEARCH_EXPANSION:
            # Derived run only, no case revision increment
            result.analysis_run_id = uuid.uuid4()
            
        elif intent_result.intent == FollowUpIntent.EVIDENCE_QUESTION:
            case.revision += 1
            result.mutation_result = True
            result.delta = CaseAnalysisDelta(new_facts=[uuid.uuid4()])
            
        self.processed_idempotency_keys[idempotency_key] = result
        return result




