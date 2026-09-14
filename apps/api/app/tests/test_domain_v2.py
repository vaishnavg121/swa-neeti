import pytest
from uuid import uuid4
from app.domain.models_v2 import (
    Assertion,
    AssertionSource,
    CanonicalCase,
    ClarificationAnswer,
    ClarificationAnswerDisposition,
    Correction,
    Fact,
    FactStatus,
    FactVersion,
    LegalAuthority,
    LegalProposition,
    Proposition,
    PropositionKind,
    ProvenanceRef,
    EvidenceRelation,
    AuthorityLevel,
    Contradiction,
    ClarificationQuestion,
    ClarificationQuestionStatus
)
from app.domain.services_v2 import (
    accept_user_assertion,
    apply_correction,
    create_scenario,
    handle_contradiction,
    process_clarification_answer,
    validate_evidence_relation,
    validate_legal_authority,
    validate_legal_proposition,
)

def test_user_assertion_does_not_become_fact():
    case = CanonicalCase()
    assertion = Assertion(case_id=case.id, source=AssertionSource.USER)
    accept_user_assertion(case, assertion)
    assert len(case.assertions) == 1
    assert len(case.facts) == 0

@pytest.mark.parametrize("disposition", [
    ClarificationAnswerDisposition.UNKNOWN,
    ClarificationAnswerDisposition.DECLINED,
    ClarificationAnswerDisposition.AMBIGUOUS
])
def test_unknown_declined_ambiguous_clarification_cannot_create_fact(disposition):
    case = CanonicalCase()
    answer = ClarificationAnswer(question_id=uuid4(), text="Not sure", disposition=disposition)
    process_clarification_answer(case, answer)
    assert len(case.clarification_answers) == 1
    assert len(case.facts) == 0

def test_correction_supersedes_previous_fact_version():
    case = CanonicalCase()
    fact = Fact(case_id=case.id)
    prop1 = uuid4()
    v1 = FactVersion(fact_id=fact.id, proposition_id=prop1)
    fact.versions.append(v1)
    case.facts.append(fact)
    
    assert fact.active_version.id == v1.id
    
    prop2 = uuid4()
    correction = Correction(
        target_fact_id=fact.id,
        previous_version_id=v1.id,
        proposed_proposition_id=prop2,
        provenance=ProvenanceRef(source_id="test", source_type="user")
    )
    apply_correction(case, correction)
    
    assert v1.superseded_by == correction.id
    assert fact.active_version.id == correction.id
    assert fact.active_version.proposition_id == prop2

def test_scenario_overlay_does_not_mutate_canonical_facts():
    case = CanonicalCase()
    overlay = create_scenario(case, [uuid4()])
    assert overlay.base_case_id == case.id
    assert len(case.facts) == 0
    assert len(case.propositions) == 0

def test_mentions_and_unclear_do_not_count_as_supports():
    assert not validate_evidence_relation(EvidenceRelation.MENTIONS)
    assert not validate_evidence_relation(EvidenceRelation.UNCLEAR)
    assert validate_evidence_relation(EvidenceRelation.SUPPORTS)

def test_legal_authority_cannot_be_evidence():
    auth = LegalAuthority(level=AuthorityLevel.STATUTE, title="BNS", text="Law")
    with pytest.raises(ValueError):
        validate_legal_authority(auth, as_evidence=True)

def test_legal_proposition_must_have_resolvable_authority():
    auth = LegalAuthority(level=AuthorityLevel.STATUTE, title="BNS", text="Law")
    prop = LegalProposition(case_id=uuid4(), text="The law says...", authority_id=uuid4())
    with pytest.raises(ValueError):
        validate_legal_proposition(prop, authorities=[auth])
        
    prop.authority_id = auth.id
    assert validate_legal_proposition(prop, authorities=[auth])

def test_clarification_wording_changes_but_semantic_identity_stable():
    q = ClarificationQuestion(
        case_id=uuid4(),
        semantic_key="loan.amount",
        current_wording="How much was the loan?",
        reason="Material fact"
    )
    # Wording can change
    q.current_wording = "What was the exact amount lent?"
    assert q.semantic_key == "loan.amount"

def test_contradictory_propositions_yield_disputed_state():
    case = CanonicalCase()
    fact = Fact(case_id=case.id)
    prop_id = uuid4()
    v1 = FactVersion(fact_id=fact.id, proposition_id=prop_id)
    fact.versions.append(v1)
    case.facts.append(fact)
    
    contradiction = Contradiction(
        case_id=case.id,
        proposition_ids=[prop_id, uuid4()],
        description="Conflicting dates"
    )
    handle_contradiction(case, contradiction)
    
    assert v1.status == FactStatus.DISPUTED
    assert fact.active_version.status == FactStatus.DISPUTED
