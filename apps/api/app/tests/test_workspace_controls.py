"""Workspace behaviour added in V2.1: library controls, batch answers, search records,
conversation during a run, and document passages that stay traceable."""
import asyncio
import json
import sqlite3
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.agent.research import RestrictedLegalRetrievalTool
from app.api import routes
from app.domain.db_v2 import apply_migrations
from app.agent.adversarial import AdversarialReasoningService
from app.domain.models import CaseState, FactStatus, FollowUpExchange, MaterialFact
from app.domain.repositories_v2 import IdempotencyRepository, SqliteCanonicalCaseRepository
from app.legal.evidence import DocumentUploadRequest
from app.legal.fact_links import link_facts
from app.legal.evidence_repositories import InMemoryEvidenceRepository, SqliteEvidenceRepository
from app.legal.evidence_services import DocumentIngestionService
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery
from app.legal.trace import RetrievalTrace, TraceCandidate
from app.main import app
from app.providers.deterministic import DeterministicProvider
from app.tests.test_retrieval import corpus
from app.services.analysis_jobs import reset_job_manager
from app.services.cases_v2 import AnalysisInProgressError, CaseApplicationService, QuestionClosedError

DEPOSIT = "I paid a security deposit of Rs 60,000 to my landlord in Pune. He refuses to return it after I vacated."


@pytest.fixture
def conn():
    reset_job_manager()
    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.execute("PRAGMA foreign_keys = ON")
    apply_migrations(connection)
    yield connection
    reset_job_manager()


@pytest.fixture
def service(conn):
    return CaseApplicationService(SqliteCanonicalCaseRepository(conn), DeterministicProvider())


@pytest.fixture
def client(conn, service):
    app.dependency_overrides[routes.get_case_service] = lambda: service
    app.dependency_overrides[routes.get_idempotency_repository] = lambda: IdempotencyRepository(conn)
    app.dependency_overrides[routes.get_v2_repository] = lambda: service.repository
    yield TestClient(app)
    app.dependency_overrides.clear()


async def analysed(service):
    state = await service.create(DEPOSIT)
    return await service.analyze(state.case_id)


# ---- library controls ----------------------------------------------------------------------

@pytest.mark.asyncio
async def test_user_title_survives_reanalysis_and_controls_do_not_make_results_stale(service):
    state = await analysed(service)
    revision = state.case_revision
    state = await service.update_controls(state.case_id, title="Pune deposit", pinned=True)
    assert (state.title, state.pinned, state.archived) == ("Pune deposit", True, False)
    service.repository.set_case_summary(state.case_id, "summary", title="Model title")
    state = await service.get(state.case_id)
    assert state.title == "Pune deposit" and state.case_revision == revision and not state.analysis_stale


@pytest.mark.asyncio
async def test_derived_title_replaces_only_the_intake_snippet(service):
    state = await service.create(DEPOSIT)
    service.repository.set_case_summary(state.case_id, "summary", title="Unreturned deposit, Pune flat")
    assert (await service.get(state.case_id)).title == "Unreturned deposit, Pune flat"
    service.repository.set_case_summary(state.case_id, "summary")
    assert (await service.get(state.case_id)).title == "Unreturned deposit, Pune flat"


def test_pinned_cases_come_first_and_delete_removes_every_row(client, conn):
    first, second = (client.post("/api/cases", json={"intake": f"{DEPOSIT} Case {n}."}, headers={"Idempotency-Key": f"k{n}"}).json()["case_id"] for n in (1, 2))
    assert client.patch(f"/api/cases/{first}", json={"pinned": True}).status_code == 200
    assert [item["case_id"] for item in client.get("/api/cases").json()] == [first, second]
    assert client.patch(f"/api/cases/{first}", json={"title": "   "}).status_code == 422

    assert client.delete(f"/api/cases/{first}").status_code == 204
    assert client.get(f"/api/cases/{first}").status_code == 404
    assert client.delete(f"/api/cases/{first}").status_code == 404
    tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    for table in tables:
        for row in conn.execute(f"SELECT * FROM {table}"):
            assert first not in json.dumps([str(value) for value in row]), table
    assert client.get(f"/api/cases/{second}").status_code == 200


@pytest.mark.asyncio
async def test_deleting_a_case_stops_its_analysis(service):
    entered = asyncio.Event()

    class Slow(DeterministicProvider):
        async def structured(self, **kwargs):
            entered.set()
            await asyncio.sleep(30)

    service.provider = Slow()
    state = await service.create(DEPOSIT)
    job, _ = await service.start_analysis(state.case_id)
    await entered.wait()
    await service.delete(state.case_id)
    assert job.task.done() and service.repository.get_case(state.case_id) is None


# ---- clarification batches --------------------------------------------------------------------

@pytest.mark.asyncio
async def test_batch_is_one_revision_and_keeps_unknown_out_of_the_facts(service):
    state = await analysed(service)
    questions = [item.id for item in state.missing_facts]
    assert len(questions) >= 2
    updated = await service.answer_clarifications(state.case_id, [(questions[0], "March 2024"), (questions[1], "I don't know")])
    assert updated.case_revision == state.case_revision + 1
    assert [item.status for item in updated.missing_facts if item.id == questions[1]] == [FactStatus.UNKNOWN]
    assert not any("don't know" in fact.statement for fact in updated.established_facts)
    # The unknown can be replaced by a real answer later.
    later = await service.answer_clarifications(state.case_id, [(questions[1], "Pune, Maharashtra")])
    assert any("Pune, Maharashtra" in fact.statement for fact in later.established_facts)
    assert questions[1] not in [item.id for item in later.missing_facts]


@pytest.mark.asyncio
async def test_batch_with_a_closed_question_saves_nothing(service):
    state = await analysed(service)
    question = state.missing_facts[0].id
    with pytest.raises(QuestionClosedError) as caught:
        await service.answer_clarifications(state.case_id, [(question, "March 2024"), ("gone", "x")])
    assert caught.value.question_ids == ["gone"]
    unchanged = await service.get(state.case_id)
    assert unchanged.case_revision == state.case_revision and not unchanged.clarifications


@pytest.mark.asyncio
async def test_batch_is_atomic_when_the_snapshot_cannot_be_written(service):
    state = await analysed(service)
    question = state.missing_facts[0].id
    service.repository.conn.execute("CREATE TRIGGER refuse BEFORE UPDATE ON analysis_runs BEGIN SELECT RAISE(ABORT, 'disk'); END")
    with pytest.raises(sqlite3.Error):
        await service.answer_clarifications(state.case_id, [(question, "March 2024")])
    assert service.repository.get_case(state.case_id).revision == state.case_revision


def test_repeated_batch_submission_is_recorded_once(client):
    case_id = client.post("/api/cases", json={"intake": DEPOSIT}).json()["case_id"]
    with client.stream("POST", f"/api/cases/{case_id}/analyze/stream") as response:
        response.read()
    question = client.get(f"/api/cases/{case_id}").json()["case"]["missing_facts"][0]["id"]
    body, headers = {"answers": [{"question_id": question, "answer": "March 2024"}]}, {"Idempotency-Key": "same"}
    first = client.post(f"/api/cases/{case_id}/clarify/batch", json=body, headers=headers)
    second = client.post(f"/api/cases/{case_id}/clarify/batch", json=body, headers=headers)
    assert first.status_code == second.status_code == 200
    assert len(second.json()["case"]["clarifications"]) == 1
    closed = client.post(f"/api/cases/{case_id}/clarify/batch", json=body)
    assert closed.status_code == 409 and closed.json()["detail"]["question_ids"] == [question]
    twice = {"answers": body["answers"] * 2}
    assert client.post(f"/api/cases/{case_id}/clarify/batch", json=twice).status_code == 422


# ---- conversation while an analysis runs ---------------------------------------------------------

@pytest.mark.asyncio
async def test_question_asked_during_a_run_is_kept_when_the_run_finishes(service):
    state = await analysed(service)
    gate = asyncio.Event()

    class Gated(DeterministicProvider):
        async def structured(self, *, schema, **kwargs):
            if schema.__name__ == "IntakeExtraction":
                await gate.wait()
            return await super().structured(schema=schema, **kwargs)

    service.provider = Gated()
    job, _ = await service.start_analysis(state.case_id)
    asked = await service.answer_followup(state.case_id, "How strong is my position?")
    assert len(asked.follow_ups) == 1 and asked.run.status == "RUNNING"
    with pytest.raises(AnalysisInProgressError):
        await service.answer_followup(state.case_id, "Correction: the deposit was Rs 65,000, not 60,000")
    gate.set()
    await job.task
    done = await service.get(state.case_id)
    assert done.run.status == "COMPLETED" and done.run.results_from_run_id == str(job.run_id)
    assert [item.id for item in done.follow_ups] == [asked.follow_ups[0].id]


@pytest.mark.asyncio
async def test_answer_finishing_after_a_new_run_does_not_restore_old_results(service):
    state = await analysed(service)
    exchange = FollowUpExchange(id="late", question="q", answer="a")
    await service.analyze(state.case_id)
    newest = service.repository.get_latest_snapshot_run(state.case_id)
    service._append_exchange(state.case_id, exchange, [], [])
    after = service.repository.get_latest_snapshot_run(state.case_id)
    assert after.analysis_run_id == newest.analysis_run_id
    assert "late" in after.result_snapshot


# ---- search records ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_statute_search_record_matches_the_returned_results():
    with_vectors = await corpus()
    packet = await LegalRetrievalService(with_vectors.repository).search(LegalSearchQuery(query_text="agreement enforceable contract", limit=2))
    trace = packet.trace
    assert packet.results
    assert trace.semantic_model is None and trace.semantic_matches == 0
    assert trace.keyword_matches == packet.diagnostics.lexical_candidate_count
    assert {item.authority_id for item in trace.candidates if item.retained} == {item.provenance["chunk_id"] for item in packet.results}
    for result in packet.results:
        row = next(item for item in trace.candidates if item.authority_id == result.provenance["chunk_id"])
        assert row.final_rank == result.rank and row.label == result.citation_label
        assert row.keyword_score == result.relevance_features["lexical"] and row.semantic_score is None
    dense = (await with_vectors.search(LegalSearchQuery(query_text="agreement enforceable contract", limit=2))).trace
    assert dense.semantic_model and dense.semantic_matches and any(item.semantic_rank == 1 for item in dense.candidates)


@pytest.mark.asyncio
async def test_search_record_is_stored_with_the_run_and_not_in_the_snapshot(conn):
    trace = RetrievalTrace(corpus="statutes", query="deposit refund", ranking_method="m", candidates=[TraceCandidate(authority_id="a", label="Section 73")])

    class Service:
        repository = SimpleNamespace(documents={}, chunks={}, list_documents=lambda: [])

        async def search(self, query):
            from app.legal.retrieval import InterpretedQuery, LegalRetrievalPacket, QueryCategory, RetrievalDiagnostics
            return LegalRetrievalPacket(query=query, interpreted_query=InterpretedQuery(category=QueryCategory.CONCEPT_SEARCH), filters_applied=[], candidates_considered=1, results=[], trace=trace,
                                        diagnostics=RetrievalDiagnostics(classification=QueryCategory.CONCEPT_SEARCH, exact_references=[], filters_applied=[], lexical_candidate_count=0, dense_candidate_count=0, fusion_candidate_count=0, latency_ms=1))

    service = CaseApplicationService(SqliteCanonicalCaseRepository(conn), DeterministicProvider(), RestrictedLegalRetrievalTool(Service()))
    state = await service.create(DEPOSIT)
    empty = service.retrieval_record(state.case_id)
    assert empty["recorded"] is False and empty["searches"] == []
    state = await service.analyze(state.case_id)
    record = service.retrieval_record(state.case_id)
    assert record["recorded"] and record["searches"] and record["run_id"] == state.run.run_id
    assert all(item["question_id"] and item["iteration"] for item in record["searches"])
    run = service.repository.get_latest_snapshot_run(state.case_id)
    assert "ranking_method" not in run.result_snapshot
    count = len(record["searches"])
    await service.answer_followup(state.case_id, "Which section of the Contract Act applies?")
    later = service.retrieval_record(state.case_id)["searches"]
    assert len(later) == count + 1 and later[-1]["purpose"] == "follow_up"
    events = service.activity_record(state.case_id)
    assert events["status"] in ("COMPLETED", "PARTIAL") and events["events"][0]["type"]


# ---- document passages --------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_candidate_facts_are_traceable_survive_a_restart_and_can_be_analysed(tmp_path, conn):
    path = tmp_path / "evidence.sqlite3"
    evidence = SqliteEvidenceRepository(path)
    service = CaseApplicationService(SqliteCanonicalCaseRepository(conn), DeterministicProvider(), RestrictedLegalRetrievalTool(await corpus()),
                                     reasoning_graph_builder=CaseReasoningGraphBuilder(evidence), graph_validator=CaseReasoningGraphValidator(), fact_reconciler=DocumentFactReconciler())
    state = await service.create(DEPOSIT)
    ingestion = DocumentIngestionService(evidence)
    text = b"Receipt. I received Rs 60,000 as security deposit and agreed to return it when the flat is vacated."
    response = await ingestion.upload_document(DocumentUploadRequest(case_id=state.case_id, file_content=text, original_filename="receipt.txt", media_type="text/plain"))
    facts = await ingestion.extract_candidate_facts(state.case_id, response.document_id)
    assert facts and facts[0].source_chunk_ids and facts[0].source_document_ids == [response.document_id]

    state = await service.analyze(state.case_id)
    assert state.run.status == "COMPLETED", state.run
    assert any(event["type"] == "document_fact_reconciled" for event in service.activity_record(state.case_id)["events"])

    evidence.close()
    reopened = SqliteEvidenceRepository(path)
    assert [item.proposition_id for item in reopened.list_candidate_facts(state.case_id, response.document_id)] == [item.proposition_id for item in facts]
    service.reasoning_graph_builder = CaseReasoningGraphBuilder(reopened)
    await service.delete(state.case_id)
    assert reopened.stats() == {"documents": 0, "versions": 0, "chunks": 0, "candidate_facts": 0, "fact_evidence_links": 0}
    reopened.close()


# ---- facts used by the reasoning ------------------------------------------------------------------

def _fact(identifier, statement, **extra):
    return MaterialFact(id=identifier, statement=statement, source_text=statement, **extra)


def test_facts_named_in_an_analysis_are_linked_only_when_they_match_the_record():
    facts = [_fact("f1", "The parties agreed the friend would pay back the money in 6 months."), _fact("f2", "The friend has not returned the money yet.")]
    assert link_facts(["The friend has not returned the money.", "f1"], facts) == ["f2", "f1"]
    assert link_facts(["The borrower owns a house in Pune."], facts) == []


def test_a_statement_never_contradicts_itself_and_corrected_statements_are_history():
    state = CaseState(raw_intake="x" * 20, established_facts=[_fact("a", "The chat says the money was a loan rather than a gift."), _fact("b", "It was a loan.")])
    service = AdversarialReasoningService()
    assert service._detect_contradictions(state) == []
    state.established_facts.append(_fact("c", "The friend says the money was a gift."))
    assert service._detect_contradictions(state)[0].related_fact_ids == ["b", "c"]
    state.established_facts[2].status = FactStatus.SUPERSEDED
    assert service._detect_contradictions(state) == [] and [item.id for item in state.current_facts] == ["a", "b"]
