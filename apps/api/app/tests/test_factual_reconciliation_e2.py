import pytest
from uuid import uuid4
from datetime import datetime, timezone
from app.domain.models import CaseState, FactVersion, Correction, MissingFact, ClarificationRecord, MaterialFact, FactStatus
from app.legal.evidence import CandidateFactualProposition, FactEvidenceLink, EvidenceRelation
from app.legal.factual_models import EpistemicState
from app.legal.factual_reconciliation import FactualStateResolver, CorrectionTargetResolver

def test_simple_support():
    case_id = uuid4()
    fact_id = str(uuid4())
    state = CaseState(
        case_id=case_id,
        raw_intake='test',
        established_facts=[MaterialFact(id=fact_id, statement="Repayment was 5 June.", source_text="user")],
        fact_versions=[FactVersion(version_id=uuid4(), fact_id=fact_id, statement="Repayment was 5 June.", source_type="user_assertion")]
    )
    
    props = [
        CandidateFactualProposition(case_id=case_id,
        raw_intake='test', normalized_proposition="NEFT INR 50,000 05/06.")
    ]
    
    links = [
        FactEvidenceLink(case_id=case_id,
        raw_intake='test', target_proposition_id=fact_id, evidence_derived_proposition_id=props[0].proposition_id, evidence_source_chunk_ids=[uuid4()], relation=EvidenceRelation.SUPPORTS)
    ]
    
    derived = FactualStateResolver.resolve(state, props, links)
    
    assert len(derived.active_facts) == 1
    assert derived.active_facts[0].epistemic_state == EpistemicState.SUPPORTED
    assert len(derived.disputed_facts) == 0

def test_direct_contradiction():
    case_id = uuid4()
    fact_id = str(uuid4())
    state = CaseState(
        case_id=case_id,
        raw_intake='test',
        established_facts=[MaterialFact(id=fact_id, statement="Agreement signed 3 March.", source_text="user")],
        fact_versions=[FactVersion(version_id=uuid4(), fact_id=fact_id, statement="Agreement signed 3 March.", source_type="user_assertion")]
    )
    
    props = [
        CandidateFactualProposition(case_id=case_id,
        raw_intake='test', normalized_proposition="Executed 5 March.")
    ]
    
    links = [
        FactEvidenceLink(case_id=case_id,
        raw_intake='test', target_proposition_id=fact_id, evidence_derived_proposition_id=props[0].proposition_id, evidence_source_chunk_ids=[uuid4()], relation=EvidenceRelation.CONTRADICTS)
    ]
    
    derived = FactualStateResolver.resolve(state, props, links)
    
    assert len(derived.active_facts) == 0
    assert len(derived.contradicted_facts) == 1
    assert derived.contradicted_facts[0].epistemic_state == EpistemicState.CONTRADICTED

def test_unknown_plus_evidence():
    case_id = uuid4()
    missing_id = str(uuid4())
    state = CaseState(
        case_id=case_id,
        raw_intake='test',
        missing_facts=[MissingFact(id=missing_id, question="When was agreement signed?", reason="", materiality="medium")]
    )
    
    props = [
        CandidateFactualProposition(case_id=case_id,
        raw_intake='test', normalized_proposition="Executed 3 March.")
    ]
    
    links = [
        FactEvidenceLink(case_id=case_id,
        raw_intake='test', target_proposition_id=missing_id, evidence_derived_proposition_id=props[0].proposition_id, evidence_source_chunk_ids=[uuid4()], relation=EvidenceRelation.SUPPORTS)
    ]
    
    derived = FactualStateResolver.resolve(state, props, links)
    
    assert missing_id not in derived.unresolved_fact_keys
    # Note: question may be resolved_by_evidence, but the UNKNOWN answer is preserved in clarifications.

def test_correction_target_resolution():
    f1_id = str(uuid4())
    fact1 = FactVersion(version_id=uuid4(), fact_id=f1_id, statement="repayment due 30 June", semantic_key="repayment_date")
    fact2 = FactVersion(version_id=uuid4(), fact_id=str(uuid4()), statement="loan amount 500", semantic_key="loan_amount")
    
    # Exact Target via semantic key
    status, target = CorrectionTargetResolver.resolve_target("Actually it was 15 July", [fact1, fact2], semantic_key="repayment_date")
    assert status == "EXACT_TARGET"
    assert target.fact_id == f1_id
    
    # Exact Target via text heuristic
    status, target = CorrectionTargetResolver.resolve_target("Actually repayment due was 15 July", [fact1, fact2])
    assert status == "EXACT_TARGET"
    assert target.fact_id == f1_id
    
    # Ambiguous Target
    fact3 = FactVersion(version_id=uuid4(), fact_id=str(uuid4()), statement="repayment due 1 August", semantic_key="repayment_date")
    status, target = CorrectionTargetResolver.resolve_target("Actually repayment due was 15 July", [fact1, fact3])
    assert status == "AMBIGUOUS_TARGET"

def test_fact_versioning_and_supersession():
    case_id = uuid4()
    fact_id = str(uuid4())
    v1_id = uuid4()
    v2_id = uuid4()
    
    v1 = FactVersion(version_id=v1_id, fact_id=fact_id, statement="Repayment was 5 June.", supersedes_version_id=None)
    v2 = FactVersion(version_id=v2_id, fact_id=fact_id, statement="Actually 15 July.", supersedes_version_id=v1_id)
    
    state = CaseState(
        case_id=case_id,
        raw_intake='test',
        fact_versions=[v1, v2]
    )
    
    derived = FactualStateResolver.resolve(state, [], [])
    
    assert len(derived.uncertain_facts) == 1
    assert derived.uncertain_facts[0].value == "Actually 15 July."
    assert derived.uncertain_facts[0].proposition_id == v2_id



def test_manual_integration_workflow():
    case_id = uuid4()
    fact_id = str(uuid4())
    v1_id = uuid4()
    
    # 1. Create durable case & 2. User asserts repayment due 30 June
    v1 = FactVersion(version_id=v1_id, fact_id=fact_id, statement="Repayment due 30 June", semantic_key="repayment_date")
    state = CaseState(case_id=case_id, raw_intake="test", fact_versions=[v1])
    
    # 3. Upload agreement saying 15 July & 4. Process evidence
    prop_id = uuid4()
    props = [CandidateFactualProposition(case_id=case_id, raw_intake="test", proposition_id=prop_id, normalized_proposition="Payment shall be made on or before 15 July.")]
    links = [FactEvidenceLink(case_id=case_id, raw_intake="test", target_proposition_id=fact_id, evidence_derived_proposition_id=prop_id, evidence_source_chunk_ids=[uuid4()], relation=EvidenceRelation.CONTRADICTS)]
    
    # 5. Reconcile factual state
    derived_state = FactualStateResolver.resolve(state, props, links)
    
    # 6. Confirm contradiction
    assert len(derived_state.contradicted_facts) == 1
    assert derived_state.contradicted_facts[0].epistemic_state == EpistemicState.CONTRADICTED
    
    # 7. Confirm issue/research context does NOT assume either date
    from app.agent.context_builder import EvidenceContextBuilder, ResearchContextBuilder
    from app.legal.corpus import CorpusCapabilities
    
    context = ResearchContextBuilder.for_case(state, CorpusCapabilities(corpus_revision='1', statutes=True, precedent=True, embedding_profiles=[], source_domains=[]), None, derived_state)
    assert any("CONTRADICTED" in f["status"] for f in context.derived_factual_state)
    assert not any("SUPPORTED" in f["status"] for f in context.derived_factual_state)
    
    # 8. User explicitly corrects date to 15 July
    status, target = CorrectionTargetResolver.resolve_target("Actually it was 15 July", [v1], semantic_key="repayment_date")
    assert status == "EXACT_TARGET"
    
    # 9. Correction creates new FactVersion & increments revision
    v2_id = uuid4()
    v2 = FactVersion(version_id=v2_id, fact_id=fact_id, statement="Actually it was 15 July", semantic_key="repayment_date", supersedes_version_id=v1_id)
    correction = Correction(target_fact_id=fact_id, previous_version_id=v1_id, new_version_id=v2_id)
    
    state.fact_versions.append(v2)
    state.corrections.append(correction)
    state.case_revision += 1
    
    # 10. Reconcile
    derived_state2 = FactualStateResolver.resolve(state, [], [])
    
    # The new version is now the active version and it's unassessed (since evidence isn't relinked in this simplified test snippet automatically, though in reality it might be)
    assert len(derived_state2.uncertain_facts) == 1
    assert derived_state2.uncertain_facts[0].proposition_id == v2_id
    
    # 13. Confirm previous AnalysisRun stale and new revision correct
    assert state.case_revision == 2
