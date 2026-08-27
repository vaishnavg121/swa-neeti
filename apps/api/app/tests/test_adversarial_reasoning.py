import pytest

from app.agent.adversarial import AdversarialReasoningService, validate_adversarial_support
from app.agent.adversarial_evaluation import evaluate_m4
from app.domain.models import (
    AuthoritySupport, CaseState, CaseTurnScenario, FactStatus, IssueAnalysis, LegalAuthority, LegalIssue,
    MaterialFact, Materiality, MissingFact, ResearchStatus,
)


def researched_state() -> CaseState:
    return CaseState(
        raw_intake="I have WhatsApp messages and a bank transfer. No admission of fraud was stated.",
        research_status=ResearchStatus.INCOMPLETE,
        established_facts=[MaterialFact(id="transfer", statement="Money was transferred.", source_text="Money was transferred.")],
        evidence=[],
        missing_facts=[MissingFact(id="terms", question="What do the communications establish about repayment?", reason="Terms matter.", materiality=Materiality.HIGH, related_issue_ids=["contract"])],
        legal_issues=[LegalIssue(id="contract", category="Repayment or contractual dispute", explanation="Preliminary.", confidence="preliminary")],
        retrieved_authorities=[LegalAuthority(id="contract-chunk", title="Contract Act section", provenance="https://official.test/contract", citation="Contract Act section")],
        issue_analyses=[IssueAnalysis(issue_id="contract", issue="Repayment or contractual dispute", applicable_principles=["Retrieved text may be relevant."], supporting_facts=["Money was transferred."], adverse_facts=[], unresolved_facts=["Terms remain unconfirmed."], authority_support=[AuthoritySupport(proposition="Terms may be relevant.", chunk_ids=["contract-chunk"], citation_labels=["Contract Act section"], support_strength="partial")], preliminary_assessment="Conditional.", uncertainty="Terms are unresolved.")],
    )


@pytest.mark.asyncio
async def test_arguments_scenarios_and_assessment_are_grounded_and_bounded() -> None:
    state = researched_state()
    activities = [item async for item in AdversarialReasoningService().run(state)]
    assert state.legal_arguments and {item.side.value for item in state.legal_arguments} == {"primary", "opposing"}
    assert state.balanced_assessments and state.case_turn_scenarios
    assert len(state.material_fact_analyses) <= 5 and len(state.case_turn_scenarios) <= 8
    assert not validate_adversarial_support(state)
    assert all(item.triggering_fact in {fact.id for fact in state.material_fact_analyses} for item in state.case_turn_scenarios)
    assert "scenario" in {item.kind for item in activities}


@pytest.mark.asyncio
async def test_reported_evidence_and_missing_facts_are_not_invented_or_treated_as_inspected() -> None:
    state = researched_state()
    state.evidence = []
    await _run(state)
    output = " ".join(argument.claim + " " + " ".join(argument.warnings) for argument in state.legal_arguments)
    output += " " + " ".join(scenario.legal_impact + " " + " ".join(scenario.warnings) for scenario in state.case_turn_scenarios)
    assert "admitted fraud" not in output.lower()
    assert "prove repayment" not in output.lower()
    assert "inspected" in output.lower()


@pytest.mark.asyncio
async def test_direct_loan_gift_conflict_is_detected_but_uncertainty_is_not() -> None:
    state = researched_state()
    state.established_facts.extend([
        MaterialFact(id="loan", statement="The transfer was a loan.", source_text="loan"),
        MaterialFact(id="gift", statement="The transfer was a gift.", source_text="gift"),
    ])
    await _run(state)
    assert len(state.contradictions) == 1
    assert state.contradictions[0].left_ref == "loan"
    uncertainty_only = researched_state()
    uncertainty_only.missing_facts = [MissingFact(id="gift-loan", question="Was the transfer a gift or a loan?", reason="Unknown.", materiality=Materiality.HIGH)]
    await _run(uncertainty_only)
    assert not uncertainty_only.contradictions


@pytest.mark.asyncio
async def test_m4_evaluation_reports_raw_safety_metrics() -> None:
    conflict = researched_state()
    conflict.established_facts.extend([
        MaterialFact(id="loan-eval", statement="The transfer was a loan.", source_text="loan"),
        MaterialFact(id="gift-eval", statement="The transfer was a gift.", source_text="gift"),
    ])
    metrics = await evaluate_m4([researched_state(), conflict])
    assert metrics["cases_evaluated"] == 2
    assert metrics["contradictions_detected"] == 1
    assert metrics["scenarios_generated"] == metrics["scenarios_with_valid_material_fact_origin"]
    assert metrics["fabricated_citations"] == metrics["invented_facts"] == metrics["invented_evidence_claims"] == metrics["unknown_corpus_authority_fabrication"] == 0


def test_fake_authority_is_rejected() -> None:
    state = researched_state()
    state.case_turn_scenarios = [CaseTurnScenario(id="fake-scenario", title="Fake", triggering_fact="missing", assumption="IF fake.", changed_fact_state="fake", authority_ids=["fake-chunk-999"], legal_impact="Fake.")]
    assert validate_adversarial_support(state) == ["fake-scenario"]


async def _run(state: CaseState) -> None:
    async for _ in AdversarialReasoningService().run(state):
        pass
