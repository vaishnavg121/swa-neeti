"""Deterministic checks that keep an analysis consistent with its own record."""
from __future__ import annotations

import pytest

from app.agent.grounding import asserted_by_user, attribute_admissions, place_user_points, reconcile_gaps, unrecorded_admissions
from app.agent.prompts import legal_analyst, preliminary_synthesis
from app.agent.research_nodes import CaseAnswerOutput, LLMBasedLegalAnalyst, LLMBasedPreliminarySynthesis, build_case_answer
from app.domain.models import AuthoritySupport, CaseState, FactStatus, IssueAnalysis, LegalAuthority, LegalIssue, MaterialFact, Party

SECTION_18 = ("Limitation Act, 1963, Section 18", "Where, before the expiration of the prescribed period for a suit, an acknowledgment of liability has been made in writing signed by the party, a fresh period of limitation shall be computed.")
FILLER = {f"judgment-{n}": ("Long Judgment v. State, 2021", f"The limitation period for a suit for recovery was considered at length in paragraph {n}.") for n in range(12)}


def _analysis(issue: LegalIssue, chunk_ids: list[str], gaps: list[str] | None = None) -> IssueAnalysis:
    return IssueAnalysis(issue_id=issue.id, issue=issue.category, preliminary_assessment="Conditional.", uncertainty="Open.", research_gaps=gaps or [],
                         authority_support=[AuthoritySupport(proposition="A rule.", chunk_ids=chunk_ids, citation_labels=[], support_strength="direct")])


@pytest.mark.asyncio
async def test_an_issue_sees_and_may_cite_a_source_retrieved_for_a_related_issue():
    acknowledgment = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="He emailed that he still owes the money.", confidence="high")
    limitation = LegalIssue(id="issue-2", category="Limitation period for a recovery suit", explanation="Whether the acknowledgment restarts the period.", confidence="high")
    packets = {"s18": SECTION_18, "art19": ("Limitation Act, 1963, Article 19 of the Schedule", "For money lent: three years from when the loan is made."), **FILLER}
    state = CaseState(raw_intake="I lent money.", legal_issues=[acknowledgment, limitation],
                      retrieved_authorities=[LegalAuthority(id=key, title=label, provenance="corpus", citation=label) for key, (label, _) in packets.items()])
    prompts: dict[str, str] = {}

    class Analyst:
        async def structured(self, *, system_prompt, user_prompt, schema, **kwargs):
            issue = acknowledgment if "ISSUE: Acknowledgment" in user_prompt else limitation
            prompts[issue.id] = user_prompt
            analysis = _analysis(issue, ["s18"])
            analysis.authority_support.append(AuthoritySupport(proposition="Invented.", chunk_ids=["never-retrieved"], citation_labels=[], support_strength="direct"))
            return analysis

    analyst = LLMBasedLegalAnalyst(Analyst())
    analyses = await analyst.analyse(state, {}, [], authority_texts=FILLER | {k: v for k, v in packets.items() if k not in FILLER},
                                     issue_authority_ids={"issue-1": ["s18"], "issue-2": ["art19", "art19"]})
    own, related = prompts["issue-2"].split("ALSO RETRIEVED FOR RELATED ISSUES")
    assert "[art19]" in own and own.count("[art19]") == 1 and "[s18]" not in own
    assert "[s18]" in related
    assert related.count("[judgment-") <= analyst.max_related_authorities
    known = {authority.id for authority in state.retrieved_authorities}
    for analysis in analyses:
        assert [support.chunk_ids for support in analysis.authority_support] == [["s18"]]
        assert {key for support in analysis.authority_support for key in support.chunk_ids} <= known


@pytest.mark.parametrize(("gap", "expected"), [
    # Wording taken from a live run on 2026-12-19.
    ("No supplied passage addresses Section 18 acknowledgment of debt or its effect on limitation.", "Not settled for this issue: Section 18 acknowledgment of debt or its effect on limitation ("),
    ("The retrieved passages do not address the effect of part payment under Section 18 of the Limitation Act, 1963.", "Not settled for this issue: the effect of part payment under Section 18 of the Limitation Act, 1963 ("),
])
def test_a_gap_never_calls_a_source_missing_that_another_issue_cites(gap, expected):
    first = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="", confidence="high")
    second = LegalIssue(id="issue-2", category="Limitation", explanation="", confidence="high")
    analyses = [_analysis(first, ["s18"]), _analysis(second, [], [gap])]
    reconcile_gaps(analyses, {"s18": SECTION_18})
    corrected = analyses[1].research_gaps[0]
    assert corrected.startswith(expected)
    assert "Limitation Act, 1963, Section 18 was retrieved and is cited under 'Acknowledgment of debt'" in corrected


@pytest.mark.parametrize("gap", [
    "No supplied passage addresses Section 5 condonation of delay.",
    "No supplied passage addresses Section 18 of the Consumer Protection Act.",
    "No supplied passage addresses Section 18 on the passing of property in goods.",
    "Whether the email is a signed acknowledgment under Section 18 of the Limitation Act.",
])
def test_real_gaps_are_left_alone(gap):
    issue = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="", confidence="high")
    analyses = [_analysis(issue, ["s18"], [gap])]
    reconcile_gaps(analyses, {"s18": SECTION_18})
    assert analyses[0].research_gaps == [gap]


def test_the_summary_is_told_which_sources_each_issue_cites():
    issue = LegalIssue(id="issue-1", category="Acknowledgment of debt", explanation="", confidence="high")
    analysis = _analysis(issue, ["s18"])
    analysis.authority_support[0].citation_labels = [SECTION_18[0]]
    prompt = LLMBasedPreliminarySynthesis(None).build_prompt(CaseState(raw_intake="I lent money.", legal_issues=[issue], issue_analyses=[analysis]))
    assert "SOURCES CITED: Limitation Act, 1963, Section 18" in prompt


def _fact(number: int, statement: str, source: str, status: FactStatus = FactStatus.DISPUTED) -> MaterialFact:
    return MaterialFact(id=f"fact-{number}", statement=statement, source_text=source, status=status)


# Wording taken from live runs on 2026-12-19.
WARDROBE = _fact(1, "You say the wardrobe was already damaged when you moved in.", "I say the wardrobe was already damaged when I moved in")
BILL = _fact(2, "You paid the January electricity bill yourself", "I paid the January electricity bill myself")
DEDUCTED = _fact(3, "He deducted Rs 12,000 for alleged damage to a wardrobe", "He deducted Rs 12,000 for alleged damage to a wardrobe")
EXTENSION = _fact(4, "Arvind Mehta now says the repayment date was extended verbally to December 2025.", "He now says the repayment date was extended verbally to December 2025")
VOLTAGE = _fact(5, "The service centre says the damage was caused by voltage fluctuation in your house.", "The service centre now says the damage was caused by voltage fluctuation in my house")
NO_NOTICE = _fact(6, "You have not sent a legal notice.", "I have not sent him any legal notice yet", FactStatus.ESTABLISHED)


def test_who_asserts_a_disputed_fact():
    assert asserted_by_user(WARDROBE) and asserted_by_user(BILL)
    assert not any(asserted_by_user(fact) for fact in (DEDUCTED, EXTENSION, VOLTAGE))


@pytest.mark.asyncio
async def test_the_users_disputed_statements_count_for_the_user():
    issue = LegalIssue(id="issue-1", category="Deductions", explanation="", confidence="high")
    state = CaseState(raw_intake="My deposit was kept.", legal_issues=[issue], established_facts=[WARDROBE, BILL, DEDUCTED, EXTENSION, NO_NOTICE])
    prompts: list[str] = []

    class Analyst:
        async def structured(self, *, system_prompt, user_prompt, schema, **kwargs):
            prompts.append(user_prompt)
            analysis = _analysis(issue, ["s18"])
            analysis.supporting_facts = ["He has not given you any itemised invoice."]
            analysis.adverse_facts = [f"{WARDROBE.statement} [disputed]", f"{BILL.statement} [disputed]", f"{EXTENSION.statement} [disputed]", NO_NOTICE.statement]
            return analysis

    (analysis,) = await LLMBasedLegalAnalyst(Analyst()).analyse(state, {}, [], authority_texts={"s18": SECTION_18})
    assert analysis.supporting_facts == ["He has not given you any itemised invoice.", f"{WARDROBE.statement} (disputed)", f"{BILL.statement} (disputed)"]
    assert analysis.adverse_facts == [f"{EXTENSION.statement} (disputed)", NO_NOTICE.statement]
    listed = prompts[0].split("DISPUTED FACTS THE USER ASSERTS")[1].split("MISSING INFORMATION")[0]
    assert WARDROBE.statement in listed and BILL.statement in listed and EXTENSION.statement not in listed


def test_the_direct_answer_keeps_the_users_points_on_the_users_side():
    state = CaseState(raw_intake="My deposit was kept.", established_facts=[WARDROBE, BILL, DEDUCTED])
    weakness = "Your claims about the wardrobe and the electricity bill are disputed and need evidence."
    answer = build_case_answer(CaseAnswerOutput(bottom_line="A deposit claim.", your_side=["No invoice was given.", "You paid the January electricity bill yourself."],
                                                other_side=["The wardrobe was already damaged when you moved in [disputed].", "You paid the January electricity bill yourself [disputed].", weakness]), state)
    assert answer is not None
    assert answer.other_side == [weakness]
    assert answer.your_side == ["No invoice was given.", "You paid the January electricity bill yourself. (disputed)", "The wardrobe was already damaged when you moved in. (disputed)"]


def test_points_are_untouched_when_nothing_is_disputed():
    state = CaseState(raw_intake="I lent money.", established_facts=[NO_NOTICE])
    assert place_user_points(["You have the agreement."], [NO_NOTICE.statement], state) == (["You have the agreement."], [NO_NOTICE.statement])


def test_the_summary_is_told_whose_point_each_disputed_fact_is():
    prompt = LLMBasedPreliminarySynthesis(None).build_prompt(CaseState(raw_intake="x", established_facts=[WARDROBE, EXTENSION]))
    assert f"- {WARDROBE.statement} (the user's point; the other side disputes it)" in prompt
    assert f"- {EXTENSION.statement} (the other side's point; the user disputes it)" in prompt


# From the live consumer run on 2026-12-19: only the user said the voltage was never tested.
CONSUMER = "The service centre now says the damage was caused by voltage fluctuation in my house and is not covered by warranty. I dispute this because they never tested the voltage."
LOAN = 'On 20 June 2025 he sent me an email saying "I know I still owe you the two lakhs and will clear it soon".'
ADMITS = "The service centre admits it never tested the voltage."


def test_an_admission_the_record_does_not_show_is_flagged():
    assert unrecorded_admissions(["You bought a washing machine. " + ADMITS], CONSUMER) == [ADMITS]


def test_a_recorded_admission_is_not_flagged():
    assert unrecorded_admissions(["He admits in his email that he owes you the two lakhs."], LOAN) == []


@pytest.mark.parametrize("sentence", [
    "If the seller admits the fault, your claim is stronger.",
    "The seller has not admitted any defect.",
    "You admit you have no written agreement.",
    "You say the service centre never tested the voltage.",
])
def test_ordinary_wording_is_not_flagged(sentence):
    assert unrecorded_admissions([sentence], CONSUMER) == []


def test_the_prompts_require_attribution():
    for prompt in (preliminary_synthesis.SYSTEM_PROMPT, legal_analyst.SYSTEM_PROMPT):
        assert "unless the facts record that party saying so itself" in prompt and "you say" in prompt


def test_the_other_sides_claim_does_not_count_for_the_user():
    state = CaseState(raw_intake="x", established_facts=[VOLTAGE])
    own = "You dispute the service centre's claim because they never tested the voltage"
    assert place_user_points([f"{VOLTAGE.statement} (disputed)", own], [], state) == ([own], [f"{VOLTAGE.statement} (disputed)"])
    assert place_user_points([VOLTAGE.statement, own], [VOLTAGE.statement], state)[0] == [own]


def test_a_weakness_in_the_other_sides_case_counts_for_the_user():
    state = CaseState(raw_intake="x")
    weak = "If he cannot produce written evidence for the verbal extension, his account remains unproven."
    stays = "He may say his claim is unsupported only because you lost the messages."
    assert place_user_points([], [weak, stays], state) == ([weak], [stays])


# Both sentences are from the live consumer run on commit eb25037.
@pytest.mark.parametrize(("written", "shown"), [
    ("Looks reasonably strong, because the machine is under warranty, and the service centre admits it never tested the voltage.",
     "Looks reasonably strong, because the machine is under warranty, and the service centre, you say, never tested the voltage."),
    ("The service centre attributes the damage to voltage fluctuation but admits it never conducted a voltage test.",
     "The service centre attributes the damage to voltage fluctuation but, you say, never conducted a voltage test."),
])
def test_an_invented_admission_is_given_back_to_the_user(written, shown):
    assert attribute_admissions(written, CONSUMER) == shown
    answer = build_case_answer(CaseAnswerOutput(bottom_line="A consumer dispute.", outlook=written), CaseState(raw_intake=CONSUMER))
    assert answer is not None and answer.outlook == shown


def test_a_recorded_admission_is_left_as_written():
    sentence = "He admits he owes you the two lakhs."
    assert attribute_admissions(sentence, LOAN) == sentence


# The next two use answers from the live run on the production models, 2026-12-19.
def test_undisputed_facts_are_not_shown_as_disputed():
    state = CaseState(raw_intake=CONSUMER, established_facts=[VOLTAGE])
    facts = ["The machine came with a two-year manufacturer warranty.", "You registered three complaints."]
    assert place_user_points([f"{fact} (disputed)" for fact in facts], [], state) == (facts, [])


def test_a_claim_the_user_disputes_stays_with_the_other_side():
    recorded = _fact(7, "You dispute the service centre's claim that the damage was caused by voltage fluctuation in your house.", "I dispute this because no other appliance at home was affected")
    claim = "The service centre claims the damage was caused by voltage fluctuation in your house. (disputed)"
    state = CaseState(raw_intake=CONSUMER, established_facts=[recorded])
    assert place_user_points([claim, recorded.statement], [], state) == ([f"{recorded.statement} (disputed)"], [claim])


# Sentences below are from the live runs of 2026-12-19.
@pytest.mark.parametrize("weakness", [
    "The landlord has not provided an itemised invoice for the deductions.",
    "He has not given you any itemised invoice.",
    "Mr. Deshmukh has not provided any itemised invoice for the deductions",
    "The landlord deducted Rs 15,000 for repainting without producing an itemised invoice.",
    "The landlord deducted Rs 12,000 for alleged wardrobe damage without substantiating the claim.",
    "The other side's claims are oral and lack written evidence to support them.",
    "The other side has not provided any written amendment or email exchange that expressly modified the repayment date or waived the interest provision.",
    "His claimed verbal extension and denial of interest are disputed and currently lack written confirmation in the facts you provided.",
    "His claim of a verbal extension is disputed and may face evidentiary hurdles against the written agreement.",
    "The other side has no proof of the verbal extension.",
])
def test_missing_proof_from_the_other_side_counts_for_the_user(weakness):
    assert place_user_points(["You paid the deposit."], [weakness], CaseState(raw_intake="x")) == (["You paid the deposit.", weakness], [])


@pytest.mark.parametrize("point", [
    "Your account lacks supporting documents such as the purchase invoice, warranty card, UPI receipt, written refusal, or an independent inspection report.",
    "Your assertions that the wardrobe was already damaged and that you paid the electricity bill yourself are disputed and unproven.",
    "You have not confirmed possession of the original invoice, UPI record, warranty card, or service complaint copies.",
    "It may say you have not produced written service reports, inspection notes or denial letters to support your claim.",
    "Without the original invoice, warranty card, and written service records, it may be difficult to prove the purchase date and warranty terms.",
    "There is no recorded information confirming that you paid rent for the full period up to 31 January 2026, so unpaid rent could justify part of the retention.",
    "The email acknowledgment does not mention any extension of the repayment date or interest.",
    "The landlord deducted Rs 6,000 for an electricity bill.",
])
def test_points_that_help_the_other_side_stay_there(point):
    assert place_user_points([], [point], CaseState(raw_intake="x")) == ([], [point])


def test_proof_the_user_has_not_given_stays_against_the_user():
    point = "The tenant has not provided any receipt for the electricity bill."
    user = Party(id="p1", role="Tenant", name_or_description="You", source_text="I was a tenant")
    assert place_user_points([], [point], CaseState(raw_intake="x", parties=[user])) == ([], [point])


@pytest.mark.parametrize(("written", "shown"), [
    ("The landlord refunded a portion of the deposit, suggesting an admission of liability for the remaining amount.",
     "The landlord refunded a portion of the deposit, which may suggest, but does not prove, liability for the remaining amount."),
    ("The landlord's conduct of refunding a portion of the deposit suggests an admission of liability for the remaining amount.",
     "The landlord's conduct of refunding a portion of the deposit may suggest, but does not prove, liability for the remaining amount."),
    ("By refunding part of it, the landlord implicitly accepts liability for the balance.",
     "By refunding part of it, the landlord may implicitly accept liability for the balance, but this is not proved."),
])
def test_an_admission_read_into_conduct_is_not_stated_as_one(written, shown):
    record = "He refunded only Rs 27,000. He has not given me any itemised invoice."
    assert attribute_admissions(written, record) == shown
    assert unrecorded_admissions([shown], record) == []
    assert attribute_admissions(written, LOAN) == written


def test_accepted_liability_that_cannot_be_reworded_is_flagged():
    sentence = "The seller acknowledges liability for the defect."
    assert attribute_admissions(sentence, CONSUMER) == sentence
    assert unrecorded_admissions([sentence], CONSUMER) == [sentence]


@pytest.mark.parametrize("sentence", [
    "Any written acknowledgment of liability by the landlord would reset this period.",
    "A receipt for money paid is admissible evidence of payment.",
    "If the landlord accepts liability, you can settle.",
    "You accept responsibility for the January bill.",
    "The dealer's claim requires evidence, such as a written report, to be accepted.",
])
def test_ordinary_uses_of_admission_words_are_left_alone(sentence):
    assert attribute_admissions(sentence, CONSUMER) == sentence and unrecorded_admissions([sentence], CONSUMER) == []
