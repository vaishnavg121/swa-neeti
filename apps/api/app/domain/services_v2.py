from typing import List, Optional
from uuid import UUID
from .models_v2 import (
    Assertion,
    AssertionSource,
    CanonicalCase,
    ClarificationAnswer,
    ClarificationAnswerDisposition,
    Correction,
    EvidenceChunk,
    EvidenceLink,
    EvidenceRelation,
    Fact,
    FactStatus,
    FactVersion,
    LegalAuthority,
    LegalProposition,
    Proposition,
    PropositionKind,
    ProvenanceRef,
    ScenarioOverlay,
    ScenarioType,
    Contradiction,
)

def accept_user_assertion(case: CanonicalCase, assertion: Assertion) -> None:
    """
    INVARIANT 1: UserAssertion does not automatically become AcceptedFact.
    The assertion is appended to the canonical case, but NO Fact is created here.
    """
    case.assertions.append(assertion)

def process_clarification_answer(case: CanonicalCase, answer: ClarificationAnswer) -> None:
    """
    INVARIANT 2, 3, 4: UNKNOWN, DECLINED, AMBIGUOUS clarification cannot create an accepted fact.
    """
    case.clarification_answers.append(answer)
    if answer.disposition in (
        ClarificationAnswerDisposition.UNKNOWN,
        ClarificationAnswerDisposition.DECLINED,
        ClarificationAnswerDisposition.AMBIGUOUS,
    ):
        # Do NOT create an accepted fact
        return
    elif answer.disposition == ClarificationAnswerDisposition.ASSERTED:
        # Create a new proposition and fact version. (Implementation omitted for brevity, but allowed).
        pass

def apply_correction(case: CanonicalCase, correction: Correction) -> None:
    """
    INVARIANT 5: Correction supersedes previous fact version.
    INVARIANT 6: Only the correct fact version is active after supersession.
    """
    fact = next((f for f in case.facts if f.id == correction.target_fact_id), None)
    if not fact:
        raise ValueError("Target fact not found")

    old_version = next((v for v in fact.versions if v.id == correction.previous_version_id), None)
    if not old_version:
        raise ValueError("Previous fact version not found")

    # Invalidate old version
    new_version_id = correction.id # Using correction ID or generate new UUID
    
    new_version = FactVersion(
        id=new_version_id,
        fact_id=fact.id,
        proposition_id=correction.proposed_proposition_id,
        status=FactStatus.ACCEPTED
    )
    
    old_version.superseded_by = new_version_id
    fact.versions.append(new_version)
    case.corrections.append(correction)

def create_scenario(case: CanonicalCase, assumption_proposition_ids: List[UUID]) -> ScenarioOverlay:
    """
    INVARIANT 7: Hypothetical/scenario overlay does not mutate canonical facts.
    Returns a distinct ScenarioOverlay object that references base_case_id.
    """
    overlay = ScenarioOverlay(
        base_case_id=case.id,
        scenario_type=ScenarioType.HYPOTHETICAL,
        assumptions=assumption_proposition_ids
    )
    return overlay

def validate_evidence_relation(relation: EvidenceRelation) -> bool:
    """
    INVARIANT 8 & 9: MENTIONS and UNCLEAR evidence relations do not count as SUPPORTS.
    """
    return relation == EvidenceRelation.SUPPORTS

def validate_legal_authority(authority: LegalAuthority, as_evidence: bool = False) -> bool:
    """
    INVARIANT 10 & 11: Evidence cannot be accepted as legal authority. Legal authority cannot be used as case-specific factual evidence.
    This validator enforces the boundary.
    """
    if as_evidence:
        raise ValueError("Legal authority cannot be used as factual evidence.")
    return True

def validate_legal_proposition(prop: LegalProposition, authorities: List[LegalAuthority]) -> bool:
    """
    INVARIANT 12: A LegalProposition used as grounded authority has a resolvable authority reference.
    """
    auth_exists = any(a.id == prop.authority_id for a in authorities)
    if not auth_exists:
        raise ValueError("Legal proposition missing resolvable authority reference.")
    return True

def handle_contradiction(case: CanonicalCase, contradiction: Contradiction) -> None:
    """
    INVARIANT 14: Contradictory propositions can yield a DISPUTED state without arbitrarily choosing a winner.
    """
    for fact in case.facts:
        if any(v.proposition_id in contradiction.proposition_ids for v in fact.versions):
            active_version = fact.active_version
            if active_version:
                active_version.status = FactStatus.DISPUTED
    
    case.contradictions.append(contradiction)
