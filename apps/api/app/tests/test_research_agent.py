import asyncio
from datetime import date
from pathlib import Path

import pytest

from app.agent.graph import execute_analysis
from app.agent.research import RestrictedLegalRetrievalTool, validate_authority_support
from app.agent.adversarial import AdversarialReasoningService
from app.agent.research_nodes import run_research_loop
from app.domain.models import CaseState, LegalIssue, MaterialFact, MissingFact, Materiality, ResearchStatus, ResearchGapType
from app.legal.acquisition import LocalFileAdapter
from app.legal.embeddings import DeterministicEmbeddingProvider
from app.legal.extractors import PlainTextExtractor
from app.legal.parsers import IndianStatuteTextParser
from app.legal.registry import INDIA_CODE, INITIAL_DOCUMENTS
from app.legal.repositories import InMemoryLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService
from app.legal.services import LegalIngestionService
from app.providers.deterministic import DeterministicProvider
from app.schemas.events import StreamEventType


FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = "I transferred Rs 3 lakh to my friend after he agreed through WhatsApp to return it within three months. Eight months have passed and he refuses to repay it. I have bank transfer records and WhatsApp messages."


async def retrieval_tool() -> RestrictedLegalRetrievalTool:
    repository = InMemoryLegalCorpusRepository()
    ingest = LegalIngestionService(repository, IndianStatuteTextParser())
    await ingest.ingest(
        INITIAL_DOCUMENTS["contract-act-1872"],
        INDIA_CODE,
        LocalFileAdapter(FIXTURES / "contract_act_excerpt.txt", "https://official.test/contract"),
        PlainTextExtractor(),
        version_label="test",
        effective_from=date(1872, 9, 1),
    )
    await ingest.ingest(
        INITIAL_DOCUMENTS["bns-2023"],
        INDIA_CODE,
        LocalFileAdapter(FIXTURES / "bns_excerpt.txt", "https://official.test/bns"),
        PlainTextExtractor(),
        version_label="test",
        effective_from=date(2024, 7, 1),
    )
    retrieval = LegalRetrievalService(repository, DeterministicEmbeddingProvider())
    await retrieval.embed_missing()
    return RestrictedLegalRetrievalTool(retrieval)


def state_with_issue(category: str) -> CaseState:
    return CaseState(
        raw_intake=SAMPLE,
        established_facts=[
            MaterialFact(id="fact-transfer", statement="The user says money was transferred with an agreement to return it.", source_text="I transferred money and it was to be returned.")
        ],
        legal_issues=[LegalIssue(id="issue-1", category=category, explanation="Preliminary issue.", confidence="preliminary")],
    )


@pytest.mark.asyncio
async def test_planning_and_restricted_retrieval_preserve_authority_provenance() -> None:
    state = state_with_issue("Repayment or contractual dispute")
    provider = DeterministicProvider()
    tool = await retrieval_tool()
    async for _ in run_research_loop(state, provider, tool):
        pass
    assert state.research_plan and state.research_plan.questions[0].issue_id == "issue-repayment"
    assert state.retrieved_authorities and all(authority.provenance.startswith("https://") for authority in state.retrieved_authorities)
    assert not validate_authority_support(state)


@pytest.mark.asyncio
async def test_gap_iteration_limit_and_missing_corpus_are_explicit() -> None:
    state = state_with_issue("Electronic or transaction evidence")
    provider = DeterministicProvider()
    tool = await retrieval_tool()
    async for _ in run_research_loop(state, provider, tool, max_iterations=2):
        pass
    assert state.research_status == ResearchStatus.INCOMPLETE
    # New behavior: corpus coverage gaps are detected immediately and don't consume iterations
    # The loop terminates after 1 iteration because no retryable questions remain
    assert len(state.research_iterations) >= 1
    assert any("evidence law" in gap.description.lower() or "Evidence-law" in gap.description for gap in state.research_gaps)
    # Verify the gap is classified as CORPUS_COVERAGE_GAP
    corpus_gaps = [g for g in state.research_gaps if g.gap_type == ResearchGapType.CORPUS_COVERAGE_GAP]
    assert len(corpus_gaps) >= 1
    assert corpus_gaps[0].retryable is False


@pytest.mark.asyncio
async def test_blocking_fact_pauses_nonblocking_fact_does_not() -> None:
    blocked = state_with_issue("Repayment or contractual dispute")
    blocked.missing_facts = [MissingFact(id="gift-loan", question="Was the transfer a gift or a loan?", reason="Changes the obligation.", materiality=Materiality.HIGH)]
    provider = DeterministicProvider()
    tool = await retrieval_tool()
    async for _ in run_research_loop(blocked, provider, tool):
        pass
    assert blocked.research_status == ResearchStatus.BLOCKED

    # Non-blocking missing fact (city) permits research to proceed
    # Add an evidence issue to trigger evidence-law gap (since planner uses structured data, not raw intake)
    allowed = state_with_issue("Repayment or contractual dispute")
    allowed.missing_facts = [MissingFact(id="city", question="What city did the transaction occur in?", reason="Forum.", materiality=Materiality.HIGH)]
    # Add evidence issue to the case to test corpus coverage gap detection
    allowed.legal_issues.append(LegalIssue(id="issue-evidence", category="Electronic or transaction evidence", explanation="Electronic evidence question.", confidence="preliminary"))
    provider = DeterministicProvider()
    tool = await retrieval_tool()
    async for _ in run_research_loop(allowed, provider, tool):
        pass
    assert allowed.research_status == ResearchStatus.INCOMPLETE
    assert any("evidence law" in gap.description.lower() or "evidence" in gap.description.lower() for gap in allowed.research_gaps)


@pytest.mark.asyncio
async def test_end_to_end_stream_and_support_validation() -> None:
    state = CaseState(raw_intake=SAMPLE)
    events = [item async for item in execute_analysis(state, DeterministicProvider(), await retrieval_tool())]
    types = [item.type for item in events]
    assert StreamEventType.RESEARCH_PLANNING_STARTED in types
    assert StreamEventType.LEGAL_SEARCH_STARTED in types
    assert StreamEventType.AUTHORITY_RETRIEVED in types
    assert types[-1] == StreamEventType.ANALYSIS_COMPLETED
    assert state.retrieved_authorities and not validate_authority_support(state)
    state.issue_analyses[0].authority_support[0].chunk_ids = ["unknown"]
    assert validate_authority_support(state)


@pytest.mark.asyncio
async def test_m4_stream_runs_after_research_with_valid_order() -> None:
    state = CaseState(raw_intake=SAMPLE)
    events = [item async for item in execute_analysis(state, DeterministicProvider(), await retrieval_tool(), AdversarialReasoningService())]
    types = [item.type for item in events]
    assert StreamEventType.ARGUMENT_ANALYSIS_STARTED in types
    assert StreamEventType.CASE_TURN_IDENTIFIED in types
    assert StreamEventType.BALANCED_ASSESSMENT_COMPLETED in types
    assert types.index(StreamEventType.AUTHORITY_RETRIEVED) < types.index(StreamEventType.ARGUMENT_ANALYSIS_STARTED)
    assert state.legal_arguments and state.case_turn_scenarios


@pytest.mark.asyncio
async def test_searches_run_concurrently_with_the_same_results() -> None:
    import asyncio

    class SlowTool:
        def __init__(self, inner):
            self.inner, self.running, self.peak = inner, 0, 0

        async def _slow(self, call):
            self.running += 1
            self.peak = max(self.peak, self.running)
            await asyncio.sleep(0.01)
            try:
                return await call
            finally:
                self.running -= 1

        async def search_legal_authorities(self, query):
            return await self._slow(self.inner.search_legal_authorities(query))

        async def search_case_law(self, query):
            return await self._slow(self.inner.search_case_law(query))

    inner = await retrieval_tool()
    sequential, parallel = state_with_issue("Repayment or contractual dispute"), state_with_issue("Repayment or contractual dispute")
    async for _ in run_research_loop(sequential, DeterministicProvider(), SlowTool(inner), max_parallel_searches=1):
        pass
    tool = SlowTool(inner)
    async for _ in run_research_loop(parallel, DeterministicProvider(), tool):
        pass
    assert [a.id for a in parallel.retrieved_authorities] == [a.id for a in sequential.retrieved_authorities]
    assert tool.peak > 1


@pytest.mark.asyncio
async def test_open_questions_arriving_with_the_plan_still_pause_research() -> None:
    state = state_with_issue("Repayment or contractual dispute")

    async def missing_ready() -> None:
        state.missing_facts = [MissingFact(id="gift-loan", question="Was the transfer a gift or a loan?", reason="Changes the obligation.", materiality=Materiality.HIGH)]

    async for _ in run_research_loop(state, DeterministicProvider(), await retrieval_tool(), missing_ready=missing_ready):
        pass
    assert state.research_status == ResearchStatus.BLOCKED
    assert not state.retrieved_authorities


@pytest.mark.asyncio
async def test_queries_written_with_the_issues_replace_the_planning_call() -> None:
    from app.agent.research_nodes import research_plan_from_issue_queries

    class CountingProvider(DeterministicProvider):
        plans = 0

        async def structured(self, *, system_prompt, user_prompt, schema, **kwargs):
            if schema.__name__ == "ResearchPlan":
                self.plans += 1
            return await super().structured(system_prompt=system_prompt, user_prompt=user_prompt, schema=schema)

    state = state_with_issue("Repayment or contractual dispute")
    assert research_plan_from_issue_queries(state) is None  # no queries: the planner still runs
    state._issue_queries = {"issue-1": ["loan repayment breach of contract", "recovery of money lent"]}
    provider = CountingProvider()
    async for _ in run_research_loop(state, provider, await retrieval_tool()):
        pass
    assert provider.plans == 0
    assert state.research_plan.questions[0].search_queries == ["loan repayment breach of contract", "recovery of money lent"]
    assert state.retrieved_authorities
    assert "search_queries" not in state.legal_issues[0].model_dump()


@pytest.mark.asyncio
async def test_research_starts_before_the_open_questions_review_finishes() -> None:
    state = state_with_issue("Repayment or contractual dispute")
    release = asyncio.Event()
    seen_before_release: list[str] = []

    async def missing_ready() -> None:
        await release.wait()
        state.missing_facts = []

    async for activity in run_research_loop(state, DeterministicProvider(), await retrieval_tool(), missing_ready=missing_ready):
        if not release.is_set():
            seen_before_release.append(activity.kind)
            if activity.kind == "search_completed":
                release.set()
    assert "search_completed" in seen_before_release
    assert state.research_status != ResearchStatus.BLOCKED
    assert state.retrieved_authorities


@pytest.mark.asyncio
async def test_a_late_blocking_question_discards_research_and_pauses() -> None:
    state = state_with_issue("Repayment or contractual dispute")
    release = asyncio.Event()

    async def missing_ready() -> None:
        await release.wait()
        state.missing_facts = [MissingFact(id="gift-loan", question="Was the transfer a gift or a loan?", reason="Changes the obligation.", materiality=Materiality.HIGH)]

    kinds = []
    async for activity in run_research_loop(state, DeterministicProvider(), await retrieval_tool(), missing_ready=missing_ready):
        kinds.append(activity.kind)
        if activity.kind == "authority":
            release.set()
            await asyncio.sleep(0)
    assert "authority" in kinds
    assert kinds[-1] == "research_gap"
    assert state.research_status == ResearchStatus.BLOCKED
    assert not state.retrieved_authorities
    assert not state.issue_analyses
    assert [gap.id for gap in state.research_gaps] == ["gap-blocking-facts"]
