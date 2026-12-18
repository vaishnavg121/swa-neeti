"""Regression tests for the run lifecycle, follow-up and clarification repairs.

These pin the product invariants: one active run per case, orphans become INTERRUPTED,
corrections supersede instead of overwrite, hypotheticals and "I don't know" never mutate
the case, and the library status agrees with the workspace status.
"""
import asyncio
import sqlite3
from uuid import uuid4

import httpx
import pytest

from app.agent.routing.adapters import NvidiaProvider, parse_json_object
from app.agent.routing.models import FailureType, ModelProfile, ModelRole
from app.core.config import Settings
from app.domain.accounts import AccountRepository
from app.domain.db_v2 import apply_migrations
from app.domain.models import FactStatus, MaterialFact
from app.domain.repositories_v2 import AnalysisRunMetadata, SqliteCanonicalCaseRepository
from app.providers.deterministic import DeterministicProvider
from app.services.analysis_jobs import AnalysisJob, AnalysisJobManager, reset_job_manager
from app.services.cases_v2 import (
    AnalysisInProgressError,
    CaseApplicationService,
    classify_follow_up,
    find_correction_target,
)
from app.services.usage import UsageLimiter

DEPOSIT = "I paid a security deposit of Rs 60,000 to my landlord in Pune. He refuses to return it after I vacated."


@pytest.fixture
def service():
    reset_job_manager()
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    apply_migrations(conn)
    yield CaseApplicationService(SqliteCanonicalCaseRepository(conn), DeterministicProvider())
    reset_job_manager()


async def analysed(service):
    state = await service.create(DEPOSIT)
    return await service.analyze(state.case_id)


# ---- classification ---------------------------------------------------------------------

@pytest.mark.parametrize("text,intent", [
    ("Correction: the deposit was ₹65,000 not ₹60,000", "correct_fact"),
    ("It was ₹65,000 not ₹60,000.", "correct_fact"),
    ("What if the landlord says I damaged the walls and he had to repaint?", "hypothetical"),
    ("I don't know", "unknown_answer"),
    ("Not sure.", "unknown_answer"),
    ("Which section of the Contract Act applies?", "statute_question"),
    ("Are there any Supreme Court judgments on this?", "precedent_question"),
    ("What evidence should I collect?", "evidence_question"),
    ("I also have WhatsApp messages where he promised to refund.", "add_fact"),
    ("How strong is my position?", "case_assessment"),
])
def test_follow_up_classifier(text, intent):
    assert classify_follow_up(text) == intent


def test_correction_target_requires_an_anchor():
    facts = [MaterialFact(id="a", statement="I paid a security deposit of Rs 60,000.", source_text="x"), MaterialFact(id="b", statement="He refuses to return it.", source_text="y")]
    assert find_correction_target("it was 65,000 not 60,000", facts).id == "a"
    assert find_correction_target("the weather was nice", facts) is None


# ---- run lifecycle ------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_completed_run_maps_to_truthful_status(service):
    state = await analysed(service)
    assert state.run.status == "COMPLETED"
    assert state.status.value == "needs_clarification"  # deterministic intake leaves open questions
    listed = service.repository.list_cases()
    assert listed[0]["status"] == "needs_clarification"
    assert listed[0]["open_questions"] == len(state.missing_facts)


@pytest.mark.asyncio
async def test_second_start_attaches_to_active_run(service):
    gate = asyncio.Event()

    async def slow_runner(job):
        await gate.wait()

    service._run_job = slow_runner  # type: ignore[method-assign]
    state = await service.create(DEPOSIT)
    first, started_first = await service.start_analysis(state.case_id)
    second, started_second = await service.start_analysis(state.case_id)
    assert started_first is True and started_second is False
    assert first.run_id == second.run_id
    with pytest.raises(AnalysisInProgressError):
        await service.answer_followup(state.case_id, "Is my position strong?")
    gate.set()
    await first.task


@pytest.mark.asyncio
async def test_sse_delivers_a_terminal_event_published_during_replay():
    jobs = AnalysisJobManager()
    job = AnalysisJob(case_id=uuid4(), run_id=uuid4(), input_revision=1)
    job.publish({"type": "run_started"})
    stream = jobs.subscribe(job)
    assert (await anext(stream))["sequence"] == 0
    job.publish({"type": "analysis_completed"})
    job.done = True
    for subscriber in job.subscribers:
        subscriber.put_nowait(None)
    assert [item["type"] async for item in stream] == ["analysis_completed"]


@pytest.mark.asyncio
async def test_orphaned_running_row_is_interrupted_not_ready(service):
    state = await service.create(DEPOSIT)
    service.repository.begin_analysis_run(AnalysisRunMetadata(analysis_run_id=uuid4(), case_id=state.case_id, input_case_revision=1, status="RUNNING"))
    # No task in this process owns the run: the detail view must not claim it is analysing or ready.
    assert (await service.get(state.case_id)).status.value == "interrupted"
    assert service.repository.interrupt_orphaned_runs() == 1
    run = service.repository.get_latest_analysis_run(state.case_id)
    assert run.status == "INTERRUPTED" and run.failure_type == "PROCESS_RESTART"


@pytest.mark.asyncio
async def test_foreign_worker_keeps_a_fresh_lease_and_expired_run_refunds_once(service):
    first_jobs = service.jobs
    worker_started = asyncio.Event()
    blocked = asyncio.Event()

    async def slow_runner(job):
        worker_started.set()
        await blocked.wait()

    service._run_job = slow_runner
    account = AccountRepository(service.repository.conn, service.repository.owner_id, service.repository.conn)
    service.usage = UsageLimiter(account, Settings(analyses_per_user_per_day=1))
    state = await service.create(DEPOSIT)
    first, _ = await service.start_analysis(state.case_id, "first")
    await worker_started.wait()

    service.jobs = AnalysisJobManager()  # A replacement process has no local task.
    try:
        assert service.repository.interrupt_orphaned_runs() == 0
        assert (await service.get(state.case_id)).status.value == "analyzing"
        attached, created = await service.start_analysis(state.case_id, "first")
        assert attached.run_id == first.run_id and not created
        assert account.used_today("analysis") == 1

        service.repository.conn.execute(
            "UPDATE analysis_runs SET lease_expires_at = '2000-01-01 00:00:00' WHERE analysis_run_id = ?",
            (str(first.run_id),),
        )
        service.repository.conn.commit()
        assert (await service.get(state.case_id)).status.value == "interrupted"
        assert service.repository.interrupt_orphaned_runs() == 0
        assert not service.repository.complete_analysis_run(first.run_id, "COMPLETED")
        assert account.used_today("analysis") == 0
        replacement, created = await service.start_analysis(state.case_id, "retry")
        assert replacement.run_id != first.run_id and created
        again, created = await service.start_analysis(state.case_id, "retry")
        assert again.run_id == replacement.run_id and not created
        assert account.used_today("analysis") == 1
        assert service.repository.interrupt_orphaned_runs() == 0
        assert account.used_today("analysis") == 1
    finally:
        blocked.set()
        await first_jobs.shutdown(5)
        await service.jobs.shutdown(5)


@pytest.mark.asyncio
@pytest.mark.parametrize("grace,status", [(5, "COMPLETED"), (0, "INTERRUPTED")])
async def test_a_server_that_stops_finishes_or_records_running_analyses(service, grace, status):
    state = await service.create(DEPOSIT)
    await service.start_analysis(state.case_id)
    await asyncio.sleep(0)
    await service.jobs.shutdown(grace)
    assert service.repository.get_latest_analysis_run(state.case_id).status == status
    assert (await service.analyze(state.case_id)).run.status == "COMPLETED"  # and it can be run again


@pytest.mark.asyncio
async def test_failed_intake_is_failed_not_ready():
    reset_job_manager()
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    apply_migrations(conn)

    class Down:
        async def structured(self, **_):
            from app.agent.routing.provider import ProviderException
            raise ProviderException(FailureType.UNAVAILABLE, "down")

    svc = CaseApplicationService(SqliteCanonicalCaseRepository(conn), Down())
    state = await svc.create(DEPOSIT)
    state = await svc.analyze(state.case_id)
    assert state.status.value == "failed"
    assert state.run.status == "FAILED" and state.run.failure_message
    diagnostics = svc.run_diagnostics(state.case_id)["diagnostics"]
    assert diagnostics["outcome"] == "FAILED"


# ---- conversation ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_correction_supersedes_and_keeps_history(service):
    state = await analysed(service)
    revision = state.case_revision
    state = await service.answer_followup(state.case_id, "Correction: the deposit was ₹65,000 not ₹60,000")
    old = next(f for f in state.established_facts if "60,000" in f.statement and f.origin != "correction")
    new = next(f for f in state.established_facts if f.origin == "correction")
    assert old.status == FactStatus.SUPERSEDED and old.superseded_by_fact_id == new.id
    assert new.supersedes_fact_id == old.id
    assert state.corrections and state.analysis_stale is True
    exchange = state.follow_ups[-1]
    assert exchange.intent == "correct_fact" and exchange.case_updated and exchange.reanalysis_recommended
    assert exchange.answer
    assert service._require_case(state.case_id).revision == revision + 1


@pytest.mark.asyncio
async def test_hypothetical_never_mutates(service):
    state = await analysed(service)
    facts_before = [f.statement for f in state.established_facts]
    revision = service._require_case(state.case_id).revision
    state = await service.answer_followup(state.case_id, "What if the landlord says he had to repaint the walls?")
    assert [f.statement for f in state.established_facts] == facts_before
    assert service._require_case(state.case_id).revision == revision
    assert state.analysis_stale is False
    exchange = state.follow_ups[-1]
    assert exchange.intent == "hypothetical" and not exchange.case_updated
    assert any("not changed" in w for w in exchange.warnings)


@pytest.mark.asyncio
async def test_unknown_follow_up_is_not_a_fact(service):
    state = await analysed(service)
    count = len(state.established_facts)
    revision = service._require_case(state.case_id).revision
    state = await service.answer_followup(state.case_id, "I don't know")
    assert len(state.established_facts) == count
    assert service._require_case(state.case_id).revision == revision
    assert state.follow_ups[-1].status == "recorded"


@pytest.mark.asyncio
async def test_unknown_clarification_answer_stays_open(service):
    state = await analysed(service)
    question = state.missing_facts[0]
    count = len(state.established_facts)
    state = await service.answer_clarification(state.case_id, question.id, "I don't know")
    still = next(f for f in state.missing_facts if f.id == question.id)
    assert still.status == FactStatus.UNKNOWN
    assert len(state.established_facts) == count
    assert state.analysis_stale is False


@pytest.mark.asyncio
async def test_real_clarification_answer_becomes_user_fact_and_marks_stale(service):
    state = await analysed(service)
    question = next(f for f in state.missing_facts if "city" in f.question.lower())
    state = await service.answer_clarifications(state.case_id, [(question.id, "Pune, Maharashtra")])
    assert all(f.id != question.id for f in state.missing_facts)
    assert any(f.origin == "clarification" and "Pune" in f.statement for f in state.established_facts)
    assert state.analysis_stale is True


@pytest.mark.asyncio
async def test_follow_up_provider_failure_is_persisted_honestly():
    reset_job_manager()
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    apply_migrations(conn)
    svc = CaseApplicationService(SqliteCanonicalCaseRepository(conn), DeterministicProvider())
    state = await svc.create(DEPOSIT)
    state = await svc.analyze(state.case_id)

    class Down:
        async def structured(self, **_):
            from app.agent.routing.provider import ProviderException
            raise ProviderException(FailureType.RATE_LIMIT, "429")

    svc.provider = Down()
    state = await svc.answer_followup(state.case_id, "I also have WhatsApp messages where he promised to refund.")
    exchange = state.follow_ups[-1]
    assert exchange.status == "unavailable" and "saved" in exchange.answer
    assert any("WhatsApp" in f.statement for f in state.established_facts)


# ---- NVIDIA adapter ----------------------------------------------------------------------------

from pydantic import BaseModel


class Answer(BaseModel):
    answer: str


def _profile(**metadata):
    from app.agent.routing.models import StructuredOutputMode
    return ModelProfile(profile_id="p", model_id="vendor/model", provider="nvidia", structured_output_mode=StructuredOutputMode.JSON_OBJECT,
                        max_output_tokens=256, timeout_read=5, max_attempts=1, metadata={"thinking": False, **metadata})


@pytest.mark.asyncio
async def test_adapter_disables_thinking_and_ignores_reasoning_content(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": '{"answer": "ok"}', "reasoning_content": '{"answer": "WRONG"}'}}]})

    provider = NvidiaProvider(api_key="test-key", transport=httpx.MockTransport(handler))
    response = await provider.generate_structured(_profile(), "prompt", Answer, system_prompt="sys")
    assert seen["chat_template_kwargs"] == {"enable_thinking": False}
    assert seen["messages"][0]["role"] == "system"
    assert response.structured_data == {"answer": "ok"}
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}


@pytest.mark.asyncio
async def test_adapter_flags_truncation_and_maps_permanent_status():
    from app.agent.routing.provider import ProviderException

    def truncated(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"finish_reason": "length", "message": {"content": '{"answer": "o'}}]})

    response = await NvidiaProvider(api_key="k", transport=httpx.MockTransport(truncated)).generate_structured(_profile(), "p", Answer)
    assert response.truncated is True and response.finish_reason == "length"  # the router turns this into TRUNCATED

    def missing(_: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "not found"})

    with pytest.raises(ProviderException) as caught:
        await NvidiaProvider(api_key="k", transport=httpx.MockTransport(missing)).generate_structured(_profile(), "p", Answer)
    assert caught.value.failure_type == FailureType.MODEL_UNAVAILABLE


def test_follow_up_role_exists():
    assert ModelRole.FOLLOW_UP_RESPONSE.value


# ---- router -------------------------------------------------------------------------------------

class _Scripted:
    """Provider whose behaviour is scripted per model id; counts calls."""

    def __init__(self, behaviours):
        self.behaviours = behaviours
        self.calls: dict[str, int] = {}

    async def generate_structured(self, profile, prompt, schema, system_prompt=None):
        from app.agent.routing.models import ProviderResponse
        from app.agent.routing.provider import ProviderException
        self.calls[profile.model_id] = self.calls.get(profile.model_id, 0) + 1
        behaviour = self.behaviours[profile.model_id]
        if behaviour == "slow":
            await asyncio.sleep(5)
        if isinstance(behaviour, FailureType):
            raise ProviderException(behaviour, "scripted")
        truncated = behaviour == "truncated"
        return ProviderResponse(raw_content="{}", structured_data=None if truncated else {"answer": "ok"}, latency_ms=1, attempt_count=1,
                                provider_id="scripted", model_id=profile.model_id, finish_reason="length" if truncated else "stop", truncated=truncated)


def _router(primary_behaviour, deadline=None):
    from app.agent.routing.models import CostClass, RoleModelPolicy, StructuredOutputMode
    from app.agent.routing.router import ModelRouter
    provider = _Scripted({"primary": primary_behaviour, "fallback": "ok"})
    profiles = {name: ModelProfile(profile_id=name, provider="scripted", model_id=name, structured_output_mode=StructuredOutputMode.JSON_OBJECT,
                                   cost_class=CostClass.FREE, free_endpoint_verified=True, max_attempts=3) for name in ("primary", "fallback")}
    policies = {ModelRole.ISSUE_SPOTTING: RoleModelPolicy(role=ModelRole.ISSUE_SPOTTING, primary_profile_id="primary", fallback_profile_ids=["fallback"])}
    return ModelRouter({"scripted": provider}, profiles, policies, role_deadline_seconds=deadline), provider


@pytest.mark.asyncio
@pytest.mark.parametrize("behaviour", [FailureType.MODEL_UNAVAILABLE, FailureType.INVALID_REQUEST, "truncated"])
async def test_router_does_not_retry_permanent_or_truncated_failures(behaviour):
    router, provider = _router(behaviour)
    result, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "p", Answer)
    assert result.answer == "ok" and record.fallback_used is True
    assert provider.calls["primary"] == 1  # moved to the fallback instead of retrying


@pytest.mark.asyncio
async def test_router_stops_chain_on_authentication_failure():
    router, provider = _router(FailureType.AUTHENTICATION)
    result, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "p", Answer)
    assert result is None and "fallback" not in provider.calls


@pytest.mark.asyncio
async def test_router_role_deadline_is_bounded():
    router, _ = _router("slow", deadline=0.3)
    started = asyncio.get_running_loop().time()
    result, record = await router.execute_structured(ModelRole.ISSUE_SPOTTING, "p", Answer)
    assert asyncio.get_running_loop().time() - started < 2
    assert result is None


@pytest.mark.asyncio
async def test_rerun_in_progress_keeps_showing_last_completed_results(service):
    state = await analysed(service)
    completed_run = state.run.run_id
    # Simulate a re-run that has checkpointed a half-built snapshot.
    from uuid import uuid4 as _uuid
    run_id = _uuid()
    service.repository.begin_analysis_run(AnalysisRunMetadata(analysis_run_id=run_id, case_id=state.case_id, input_case_revision=state.case_revision, status="RUNNING"))
    service.repository.checkpoint_analysis_run(run_id, '{"established_facts": []}', "[]")
    service.repository.interrupt_orphaned_runs()
    shown = await service.get(state.case_id)
    assert shown.status.value == "interrupted"
    assert shown.run.results_from_run_id == completed_run
    assert len(shown.established_facts) == len(state.established_facts)


@pytest.mark.asyncio
async def test_unknown_answer_survives_rerun_without_duplicate(service):
    state = await analysed(service)
    question = state.missing_facts[0]
    await service.answer_clarification(state.case_id, question.id, "I don't know")
    state = await service.analyze(state.case_id)
    same = [q for q in state.missing_facts if q.question == question.question]
    assert len(same) == 1 and same[0].status == FactStatus.UNKNOWN
    assert len({q.id for q in state.missing_facts}) == len(state.missing_facts)


def test_evidence_repository_accepts_writes_from_another_thread(tmp_path):
    import threading
    from uuid import uuid4 as _uuid
    from app.legal.evidence import CaseDocument
    from app.legal.evidence_repositories import SqliteEvidenceRepository

    repository = SqliteEvidenceRepository(tmp_path / "evidence.sqlite3")
    errors: list[BaseException] = []
    fields = CaseDocument.model_fields

    def write() -> None:
        try:
            values = {"document_id": _uuid(), "case_id": _uuid(), "original_filename": "a.txt", "media_type": "text/plain"}
            for name, field in fields.items():
                if name not in values and field.is_required():
                    values[name] = _uuid() if "id" in name else ("x" if field.annotation is str else 1)
            repository.save_document(CaseDocument(**values))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=write)
    thread.start()
    thread.join()
    assert errors == []


def test_uploaded_document_text_reaches_analysis_prompts_but_not_intake():
    from types import SimpleNamespace
    from uuid import uuid4 as _uuid
    from app.agent.nodes import CASE_DOCUMENTS, case_documents_text, case_prompt

    case_id, doc_id = _uuid(), _uuid()
    repo = SimpleNamespace(
        list_documents=lambda cid: [SimpleNamespace(document_id=doc_id, original_filename="agreement.txt")],
        list_chunks=lambda cid: [SimpleNamespace(document_id=doc_id, sequence=1, exact_text="5. Return in the same condition, subject to normal wear and tear.")],
    )
    text = case_documents_text(repo, case_id)
    assert "[Document: agreement.txt]" in text and "normal wear and tear" in text
    assert case_documents_text(None, case_id) == ""
    token = CASE_DOCUMENTS.set(text)
    try:
        prompt = case_prompt("My landlord deducted for repainting.")
        assert "UPLOADED DOCUMENTS" in prompt and "normal wear and tear" in prompt
    finally:
        CASE_DOCUMENTS.reset(token)
    assert "UPLOADED DOCUMENTS" not in case_prompt("x")


def test_document_context_is_bounded():
    from types import SimpleNamespace
    from uuid import uuid4 as _uuid
    from app.agent.nodes import case_documents_text

    doc_id = _uuid()
    repo = SimpleNamespace(
        list_documents=lambda cid: [SimpleNamespace(document_id=doc_id, original_filename="long.txt")],
        list_chunks=lambda cid: [SimpleNamespace(document_id=doc_id, sequence=i, exact_text="x" * 1000) for i in range(50)],
    )
    assert len(case_documents_text(repo, _uuid(), budget=3000)) <= 3100


def test_follow_up_citations_are_resolved_only_to_supplied_authorities():
    from app.agent.research_nodes import resolve_cited_authorities
    from app.domain.models import LegalAuthority

    known = {
        "c39": LegalAuthority(id="c39", title="s39", citation="Consumer Protection Act, 2019, Section 39", provenance="x", exact_text="..."),
        "c210": LegalAuthority(id="c210", title="s2", citation="Consumer Protection Act, 2019, Section 2(10)", provenance="x", exact_text="..."),
        "c234": LegalAuthority(id="c234", title="s2", citation="Consumer Protection Act, 2019, Section 2(34)", provenance="x", exact_text="..."),
        "k73": LegalAuthority(id="k73", title="s73", citation="Indian Contract Act, 1872, Section 73", provenance="x", exact_text="..."),
    }
    # Bracketed ids and citations are accepted; unknown ids are dropped.
    assert resolve_cited_authorities(["[c39]", "Indian Contract Act, 1872, Section 73", "made-up"], "", known) == ["c39", "k73"]
    # No ids returned: authorities the answer names explicitly are linked, clause-exact.
    answer = "Section 39 of the Consumer Protection Act, 2019 lets the Commission order removal of defects; Section 2(10) defines defect."
    assert set(resolve_cited_authorities([], answer, known)) == {"c39", "c210"}
    # A section number from another Act is not linked.
    assert resolve_cited_authorities([], "Section 73 of the Consumer Protection Act", known) == []


@pytest.mark.asyncio
async def test_inline_bracketed_ids_become_citations_and_are_hidden():
    from app.agent.research_nodes import FollowUpAnswerOutput, LLMBasedFollowUpAnswerer
    from app.domain.models import CaseState, LegalAuthority

    uid = "59a98183-ccc3-5c31-bdfc-439fdcd8c96a"

    class Provider:
        async def structured(self, *, system_prompt, user_prompt, schema):
            return FollowUpAnswerOutput(answer=f"Under Section 3 a late suit is dismissed [{uid}]. Unknown [aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee].", authority_ids=[])

    state = CaseState(raw_intake="loan")
    state.retrieved_authorities = [LegalAuthority(id=uid, title="s3", citation="Limitation Act, 1963, Section 3", provenance="x", exact_text="...")]
    result = await LLMBasedFollowUpAnswerer(Provider()).answer(state, "limitation?", "statute_question", [])
    assert result.authority_ids == [uid]
    assert uid not in result.answer and "[" not in result.answer
