"""Statements are not lost between the timeline and the facts, and a debt acknowledged in writing is researched."""
import pytest

from app.agent.graph import execute_analysis
from app.agent.intake_checks import ACKNOWLEDGMENT_QUERY, acknowledgment_issue_id, restore_reported_statements, restore_timeline_facts, written_acknowledgment
from app.agent.nodes import IntakeExtraction
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.research_nodes import run_research_loop
from app.domain.models import CaseEvent, CaseState, FactStatus, LegalIssue, MaterialFact, Party
from app.legal.repositories import InMemoryLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService
from app.providers.deterministic import DeterministicProvider

EMAIL = 'On 20 June 2025 he sent me an email saying "I know I still owe you the two lakhs and will clear it soon".'
LOAN = ("In March 2024 I lent Rs 2,00,000 to my former colleague Arvind Mehta in Hyderabad. We signed a written loan agreement on 5 March 2024. "
        "It says he will repay the full amount by 5 March 2025 with simple interest at 9% per year. I transferred the money by bank transfer on 6 March 2024. "
        f"He did not repay anything by the due date. {EMAIL} He now says the repayment date was extended verbally to December 2025 and that no interest was agreed.")
BOUGHT = "On 10 August 2025 I bought a washing machine for Rs 38,500 from an authorised dealer, ShinePlus Appliances in Bengaluru, and paid by UPI."
CENTRE = "The service centre now says the damage was caused by voltage fluctuation in my house and is not covered by warranty."
TENANCY = "I vacated on 31 January 2026 and returned the keys. On 20 February 2026 he refunded only Rs 27,000. He deducted Rs 15,000 for repainting."


def fact(number, statement, source, status=FactStatus.ESTABLISHED):
    return MaterialFact(id=f"fact-{number}", statement=statement, source_text=source, status=status)


def happened(description, source, date=None):
    return CaseEvent(id="event-1", description=description, date_text=date, source_text=source)


def loan_state(**fields):
    defaults = dict(raw_intake=LOAN, legal_issues=[
        LegalIssue(id="issue-1", category="Recovery of principal amount", explanation="The loan was not repaid.", confidence="high"),
        LegalIssue(id="issue-2", category="Limitation period for recovery", explanation="When a suit must be filed.", confidence="high")])
    return CaseState(**{**defaults, **fields})


AGREEMENT = fact(1, "The written loan agreement signed on 5 March 2024 states the full amount will be repaid by 5 March 2025 with simple interest at 9% per year.",
                 "It says he will repay the full amount by 5 March 2025 with simple interest at 9% per year.")
TRANSFER = fact(2, "You transferred the money by bank transfer on 6 March 2024.", "I transferred the money by bank transfer on 6 March 2024.")
LOAN_EVENTS = [  # what GLM 4.7 Flash returned on 20 December 2026, with the email missing from its facts
    happened("You signed a written loan agreement on 5 March 2024.", "We signed a written loan agreement on 5 March 2024.", "5 March 2024"),
    happened("You transferred the money by bank transfer on 6 March 2024.", "I transferred the money by bank transfer on 6 March 2024.", "6 March 2024"),
    happened("Arvind Mehta sent you an email on 20 June 2025 stating he still owes the money.", EMAIL, "20 June 2025"),
]


def test_the_email_the_model_left_in_the_timeline_becomes_a_fact():
    facts = restore_timeline_facts([AGREEMENT, TRANSFER], LOAN_EVENTS, LOAN)
    assert facts[:2] == [AGREEMENT, TRANSFER] and len(facts) == 3  # the other two events are already facts
    email = facts[2]
    assert email.statement == 'Arvind Mehta sent you an email on 20 June 2025 stating he still owes the money: "I know I still owe you the two lakhs and will clear it soon"'
    assert (email.id, email.status, email.source_text) == ("fact-timeline-1", FactStatus.ESTABLISHED, EMAIL)
    assert restore_timeline_facts(facts, LOAN_EVENTS, LOAN) == facts


def test_restored_facts_carry_their_date():
    facts = restore_timeline_facts([], [happened("You vacated the flat and returned the keys.", "I vacated on 31 January 2026 and returned the keys", "31 January 2026"),
                                        happened("Mr. R. Deshmukh refunded Rs 27,000.", "On 20 February 2026 he refunded only Rs 27,000", "20 February 2026")], TENANCY)
    assert [item.statement for item in facts] == ["You vacated the flat and returned the keys (31 January 2026).", "Mr. R. Deshmukh refunded Rs 27,000 (20 February 2026)."]


def test_a_fact_that_lost_the_purchase_date_gets_it_back():
    bought = fact(1, "You bought a washing machine for Rs 38,500 from an authorised dealer, ShinePlus Appliances in Bengaluru, and paid by UPI.", BOUGHT)
    event = happened("You bought a washing machine for Rs 38,500 from ShinePlus Appliances in Bengaluru and paid by UPI.", BOUGHT, "10 August 2025")
    (dated,) = restore_timeline_facts([bought], [event], BOUGHT)
    assert dated.statement.endswith("and paid by UPI (10 August 2025).") and "2025" not in bought.statement
    quoted = fact(1, "You paid Rs 38,500 for the washing machine on 10 August 2025 via UPI.", "On 10 August 2025 I bought a washing machine for Rs 38,500 ... and paid by UPI.")
    assert restore_timeline_facts([quoted], [happened("Purchase of washing machine", BOUGHT, "10 August 2025")], BOUGHT) == [quoted]


def test_the_other_sides_claim_is_restored_as_disputed():
    (claim,) = restore_timeline_facts([], [happened("The service centre says the damage was caused by voltage fluctuation in your house and is not covered by warranty.", CENTRE)], CENTRE)
    assert claim.status == FactStatus.DISPUTED
    text = "The agreement says the deposit will be refunded within 30 days."
    (term,) = restore_timeline_facts([], [happened("The agreement says the deposit will be refunded within 30 days.", text)], text)
    assert term.status == FactStatus.ESTABLISHED


@pytest.mark.parametrize("event", [
    happened("He promised to pay on 1 May 2025.", "He promised me on the phone that he would pay"),  # not the user's words
    happened("He refunded Rs 30,000.", "On 20 February 2026 he refunded only Rs 27,000", "20 February 2026"),  # another amount
    happened("Keys", "the keys"),  # too short to rely on
])
def test_nothing_is_restored_that_the_user_did_not_write(event):
    assert restore_timeline_facts([], [event], TENANCY) == []


def test_what_the_user_later_corrected_is_not_restored():
    event = happened("Mr. R. Deshmukh refunded Rs 27,000.", "On 20 February 2026 he refunded only Rs 27,000", "20 February 2026")
    updated = f"{TENANCY}\n\nLATER UPDATES FROM THE USER (these take precedence over the description above where they conflict):\n- "
    assert restore_timeline_facts([], [event], updated + "Correction: in February he refunded Rs 30,000, not Rs 27,000") == []
    assert len(restore_timeline_facts([], [event], updated + "The flat has two bedrooms")) == 1
    old = fact(9, "Mr. R. Deshmukh refunded Rs 27,000 on 20 February 2026.", "he refunded only Rs 27,000", FactStatus.SUPERSEDED)
    assert restore_timeline_facts([], [event], TENANCY, [old]) == []


@pytest.mark.parametrize("statement", [
    "Arvind Mehta emailed you on 20 June 2025 acknowledging the debt and promising to clear it soon.",
    "Your friend admitted on WhatsApp that he owes you Rs 50,000.",
    "She wrote a letter saying she still owes the loan amount.",
    "He messaged you: \"I know I owe you the money\"",
])
def test_a_written_acknowledgment_is_recognised(statement):
    state = loan_state(established_facts=[fact(1, statement, statement)])
    assert written_acknowledgment(state) and acknowledgment_issue_id(state) == "issue-2"


@pytest.mark.parametrize("statement", [
    "He said on the phone that he still owes you the money.",  # not in writing
    "He never acknowledged the debt by email.",
    "He emailed that he doesn't think he still owes the loan.",
    "You sent him an email asking for repayment of the loan.",
    "The dealer admitted by email that the drum is defective.",  # not a debt
    "He denies in his letter that he owes you anything.",
    "You signed a written loan agreement.",
    "He sent you a WhatsApp message promising to visit.",
])
def test_other_statements_do_not_add_a_search(statement):
    assert acknowledgment_issue_id(loan_state(established_facts=[fact(1, statement, statement)])) is None


def test_the_search_goes_to_limitation_or_else_to_recovery():
    acknowledged = [fact(1, "He emailed you that he still owes the loan.", EMAIL)]
    issues = loan_state().legal_issues
    assert acknowledgment_issue_id(loan_state(established_facts=acknowledged, legal_issues=issues[:1])) == "issue-1"
    other = LegalIssue(id="issue-3", category="Defective goods", explanation="The drum stopped.", confidence="low")
    assert acknowledgment_issue_id(loan_state(established_facts=acknowledged, legal_issues=[other])) is None


class Recorder:
    """Returns nothing, and remembers what was searched."""
    def __init__(self):
        self.inner = RestrictedLegalRetrievalTool(LegalRetrievalService(InMemoryLegalCorpusRepository()))
        self.statutes, self.cases = [], []

    async def search_legal_authorities(self, query):
        self.statutes.append(query.query_text)
        return await self.inner.search_legal_authorities(query)

    async def search_case_law(self, query):
        self.cases.append(query.query_text)
        return await self.inner.search_case_law(query)


@pytest.mark.asyncio
async def test_section_18_is_searched_first_and_only_when_it_matters():
    tool, state = Recorder(), loan_state(established_facts=[fact(1, "He emailed you acknowledging the debt.", EMAIL)])
    async for _ in run_research_loop(state, DeterministicProvider(), tool):
        pass
    first = state.research_plan.questions[0]
    assert (first.issue_id, first.search_queries) == ("issue-2", [ACKNOWLEDGMENT_QUERY])
    assert tool.statutes[0] == ACKNOWLEDGMENT_QUERY and ACKNOWLEDGMENT_QUERY not in tool.cases
    assert state.retrieved_authorities == []  # the rule searches; it never supplies a source itself

    tool, state = Recorder(), loan_state(raw_intake=TENANCY, established_facts=[TRANSFER])
    async for _ in run_research_loop(state, DeterministicProvider(), tool):
        pass
    assert tool.statutes and ACKNOWLEDGMENT_QUERY not in tool.statutes


@pytest.mark.asyncio
async def test_an_analysis_uses_the_restored_fact():
    class LikeGlm(DeterministicProvider):
        async def structured(self, *, system_prompt, user_prompt, schema, **kwargs):
            if schema is IntakeExtraction:
                return IntakeExtraction(case_summary="A loan.", events=LOAN_EVENTS, established_facts=[AGREEMENT, TRANSFER], parties=MEHTA)
            return await super().structured(system_prompt=system_prompt, user_prompt=user_prompt, schema=schema, **kwargs)

    state = CaseState(raw_intake=LOAN)
    async for _ in execute_analysis(state, LikeGlm()):
        pass
    assert any("I know I still owe you" in item.statement for item in state.established_facts)
    assert any("extended verbally" in item.statement and item.status == FactStatus.DISPUTED for item in state.established_facts)



# --- Statements in the description that no fact covers ---

MEHTA = [Party(id="p1", role="lender", name_or_description="You (the user)", source_text="I"), Party(id="p2", role="borrower", name_or_description="Arvind Mehta", source_text="Arvind Mehta")]
SHOP = [Party(id="p1", role="Seller", name_or_description="ShinePlus Appliances", source_text="ShinePlus"), Party(id="p2", role="Service provider", name_or_description="Service centre", source_text="service centre")]
DEDUCTIONS = "He deducted Rs 12,000 for alleged damage to a wardrobe and Rs 6,000 for an electricity bill. I say the wardrobe was already damaged when I moved in and that I paid the January electricity bill myself. He has not given me any itemised invoice."
MACHINE = f"{BOUGHT} From October 2025 the drum stopped spinning. {CENTRE} I dispute this because no other appliance at home was affected and they never tested the voltage. I want a replacement or a full refund."
EXTENSION = "Arvind Mehta now says the repayment date was extended verbally to December 2025 and that no interest was agreed."


def added(facts, text, parties=()):
    return [(item.statement, item.status.value) for item in restore_reported_statements(facts, text, parties)[len(facts):]]


def test_the_other_sides_claim_is_kept_with_who_says_it():
    email = fact(3, "Arvind Mehta emailed on 20 June 2025 acknowledging the debt.", EMAIL)
    assert added([AGREEMENT, TRANSFER, email], LOAN, MEHTA) == [(EXTENSION, "disputed")]
    (claim,) = restore_reported_statements([email], LOAN, MEHTA)[1:]
    assert claim.source_text in LOAN and claim.id == "fact-said-1"
    assert restore_reported_statements([email, claim], LOAN, MEHTA) == [email, claim]


def test_only_the_missing_half_is_added():
    half = fact(4, "Arvind Mehta says the repayment date was extended verbally to December 2025.", "He now says")
    email = fact(3, "Arvind Mehta emailed on 20 June 2025 acknowledging the debt.", EMAIL)
    assert added([email, half], LOAN, MEHTA) == [("Arvind Mehta now says that no interest was agreed.", "disputed")]


def test_the_users_reply_is_kept_as_the_users():
    assert added([fact(1, "Mr. R. Deshmukh deducted Rs 12,000 for alleged damage to a wardrobe.", "Rs 12,000 for alleged damage to a wardrobe")], DEDUCTIONS) == [
        ("You say the wardrobe was already damaged when you moved in and that you paid the January electricity bill yourself.", "disputed")]
    wardrobe = fact(1, "You say the wardrobe was already damaged when you moved in.", "I say the wardrobe was already damaged when I moved in")
    assert added([wardrobe], DEDUCTIONS) == [("You say that you paid the January electricity bill yourself.", "disputed")]


def test_the_defect_and_both_sides_of_the_warranty_dispute_are_kept():
    assert added([], MACHINE, SHOP) == [
        ("You say that from October 2025 the drum stopped spinning.", "established"),
        ("The service centre now says the damage was caused by voltage fluctuation in your house and is not covered by warranty.", "disputed"),
        ("You dispute what the service centre said because no other appliance at home was affected and they never tested the voltage.", "disputed")]
    assert all(item.source_text in MACHINE for item in restore_reported_statements([], MACHINE, SHOP))


@pytest.mark.parametrize("text", [
    "My lawyer says the claim is strong.",
    "I spoke to a lawyer. He says I will win.",
    "The agreement says the deposit will be refunded within 30 days.",
    "If he says the date was extended, what should I do?",
    "Can he say that no interest was agreed?",
    "He stopped paying rent in May 2025.",
    "I say this with a heavy heart.",
    "The machine is not defective.",
    "If the drum stopped spinning, who pays?",
    "We say the wall was damaged by rain.",
    "I want a replacement or a full refund.",
    "He has not given me any itemised invoice.",
    "My neighbour says the flat was always damp.",
    "The insurer rejected my claim.",
    "My father paid the booking amount. He says it was wrong.",
    "The parcel was late. I dispute that because I was home.",
])
def test_unclear_sentences_are_left_out(text):
    assert added([], text, MEHTA) == []


def test_an_unclear_speaker_is_left_out():
    assert added([], "He says he paid.", SHOP) == []
    assert added([], "They say I resigned.", MEHTA) == [("Arvind Mehta says you resigned.", "disputed")]


def test_names_with_initials_and_quoted_words_survive():
    landlord = [Party(id="p1", role="Landlord", name_or_description="Mr. R. Deshmukh", source_text="Mr. R. Deshmukh")]
    assert added([], 'Mr. R. Deshmukh told me "I will not pay you, my friend". The rent was Rs. 20,000.', landlord) == [('Mr. R. Deshmukh told you "I will not pay you, my friend".', "established")]


def test_a_statement_the_user_updated_later_is_not_added():
    updated = f"{DEDUCTIONS}\n\nLATER UPDATES FROM THE USER (these take precedence over the description above where they conflict):\n- Correction: the wardrobe was damaged by me, and the landlord paid the electricity bill"
    assert added([], updated) == []


@pytest.mark.asyncio
async def test_the_section_18_search_takes_no_place_from_other_questions():
    from app.tests.test_research_agent import retrieval_tool

    async def kept(facts):
        state = loan_state(established_facts=facts, legal_issues=[
            LegalIssue(id="issue-1", category="Contract formation and enforceability", explanation="Whether there is a contract to repay a loan.", confidence="high"),
            LegalIssue(id="issue-2", category="Limitation period for recovery", explanation="When a suit must be filed.", confidence="high")])
        async for _ in run_research_loop(state, DeterministicProvider(), tool, max_total_authorities=1):
            pass
        return [item.id for item in state.retrieved_authorities if item.source_type == "statute"]

    class Offering:
        """The new search finds something no other search does."""
        def __init__(self, inner):
            self._service, self.inner = inner._service, inner

        async def search_legal_authorities(self, query):
            text = "Section 318 BNS" if query.query_text == ACKNOWLEDGMENT_QUERY else "Section 10 Indian Contract Act"
            return await self.inner.search_legal_authorities(query.model_copy(update={"query_text": text}))

        async def search_case_law(self, query):
            return await self.inner.search_case_law(query)

    tool = Offering(await retrieval_tool())
    without = await kept([TRANSFER])
    with_search = await kept([TRANSFER, fact(9, "He emailed you acknowledging the debt.", EMAIL)])
    assert len(without) == 1 and set(without) < set(with_search) and len(with_search) == 2
