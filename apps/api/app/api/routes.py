import json
from pathlib import Path
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.providers.base import LLMProviderError
from app.providers.factory import create_provider
from app.legal.embeddings import BGEM3EmbeddingProvider, create_embedding_provider
from app.legal.repositories import InMemoryLegalCorpusRepository, SqliteLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.adversarial import AdversarialReasoningService
from app.schemas.cases import CaseCreatedResponse, CaseResponse, ClarifyRequest, CreateCaseRequest, FollowUpRequest
from app.schemas.evidence import DocumentListResponse, DocumentSourceResponse, DocumentUploadPublicResponse, EvidenceCardsResponse, ReasoningGraphSummaryResponse
from app.services.cases import CaseNotFoundError, CaseNotReadyError, CaseService, ClarificationQuestionNotFoundError
from app.legal.case_repositories import InMemoryCaseLawRepository, SqliteCaseLawRepository
from app.legal.case_retrieval import CaseLawRetrievalService
from app.legal.evidence import DocumentUploadRequest
from app.legal.evidence_repositories import InMemoryEvidenceRepository, SqliteEvidenceRepository
from app.legal.evidence_services import DocumentIngestionService
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, CaseGraphQueryService, DocumentFactReconciler, IssueSupportMatrix, ProvenanceTrace, ReasoningEdgeType, ReasoningNodeType, SourceCategory, SupportMatrixService, graph_node_id
from urllib.parse import unquote
from uuid import uuid4
from app.domain.models_v2 import Assertion, AssertionSource, AssertionLifecycle, ProvenanceRef

router = APIRouter(prefix="/api/cases", tags=["cases"])

from app.runtime import get_runtime
from app.services.cases_v2 import CaseApplicationService, AnalysisInProgressError, QuestionClosedError
from app.domain.db_v2 import get_v2_connection, apply_migrations
from app.domain.repositories_v2 import SqliteCanonicalCaseRepository, IdempotencyRepository
from app.schemas.cases import AnalysisActivityResponse, CaseListItem, ClarifyBatchRequest, RetrievalRecordResponse, UpdateCaseRequest


def get_idempotency_repository() -> IdempotencyRepository:
    conn = get_v2_connection()
    apply_migrations(conn)
    return IdempotencyRepository(conn)


def get_v2_repository() -> SqliteCanonicalCaseRepository:
    conn = get_v2_connection()
    apply_migrations(conn)
    return SqliteCanonicalCaseRepository(conn)


def _evidence_repository():
    return get_runtime().evidence_repository()


def get_case_service(v2_repo: SqliteCanonicalCaseRepository = Depends(get_v2_repository)) -> CaseApplicationService:
    runtime = get_runtime()
    corpus = runtime.legal_repository()
    case_law = runtime.case_law_repository()
    evidence = runtime.evidence_repository()
    embedding_provider = runtime.embedding_provider()
    retrieval = LegalRetrievalService(corpus, embedding_provider)
    case_retrieval = CaseLawRetrievalService(case_law, embedding_provider)
    graph_builder = CaseReasoningGraphBuilder(evidence, corpus, case_law)
    return CaseApplicationService(
        repository=v2_repo, provider=runtime.provider(), retrieval_tool=RestrictedLegalRetrievalTool(retrieval, case_retrieval),
        adversarial_service=AdversarialReasoningService(), reasoning_graph_builder=graph_builder, graph_validator=CaseReasoningGraphValidator(),
        fact_reconciler=DocumentFactReconciler(), analysis_deadline_seconds=get_settings().analysis_deadline_seconds,
    )


async def _case_or_404(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)):
    try:
        item = await service.get(case_id)
        return item
    except CaseNotFoundError:
        raise HTTPException(status_code=404, detail="Case not found.")

@router.get("", response_model=list[CaseListItem])
async def list_cases(repo: SqliteCanonicalCaseRepository = Depends(get_v2_repository)):
    return repo.list_cases()


# Containment edges (judgment to its paragraphs, document to its excerpts) are left out of the
# issue view because they say nothing about the reasoning.
ISSUE_VIEW_EDGES = set(ReasoningEdgeType) - {ReasoningEdgeType.CONTAINS}


def _build_validated_graph(state):
    runtime = get_runtime()
    corpus, case_law, evidence = runtime.legal_repository(), runtime.case_law_repository(), runtime.evidence_repository()
    builder = CaseReasoningGraphBuilder(evidence, corpus, case_law)
    reconciliations = DocumentFactReconciler().reconcile(state, evidence)
    graph = builder.build(state, reconciliations)
    validation = CaseReasoningGraphValidator().validate(graph, evidence, corpus, case_law)
    if not validation.valid:
        raise HTTPException(status_code=409, detail={"message": "Reasoning graph validation failed.", "issues": [issue.model_dump(mode="json") for issue in validation.issues]})
    return graph, validation, reconciliations


import hashlib
@router.post("", response_model=CaseCreatedResponse, status_code=201)
async def create_case(request: Request, payload: CreateCaseRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository)) -> CaseCreatedResponse:
    key = request.headers.get("Idempotency-Key")
    payload_hash = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
    
    if key:
        record = idem_repo.get_record(key)
        if record:
            if record["request_fingerprint"] != payload_hash:
                raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Idempotency key collision with different payload"})
            if record["response_payload"]:
                return CaseCreatedResponse.model_validate_json(record["response_payload"])
            else:
                raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})
        if not idem_repo.acquire_lock(key, "create_case", payload_hash):
            raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})
            
    case = await service.create(payload.intake, payload.jurisdiction)
    resp = CaseCreatedResponse(case_id=case.case_id, status=case.status.value)
    if key:
        idem_repo.complete_record(key, 201, resp.model_dump_json())
    return resp


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> CaseResponse:
    try:
        return CaseResponse(case=await service.get(case_id))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(case_id: UUID, payload: UpdateCaseRequest, service: CaseApplicationService = Depends(get_case_service)) -> CaseResponse:
    """Rename, pin or archive a case."""
    try:
        return CaseResponse(case=await service.update_controls(case_id, payload.title, payload.pinned, payload.archived))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.delete("/{case_id}", status_code=204)
async def delete_case(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> None:
    """Permanently delete a case with its conversation, analyses and uploaded documents."""
    try:
        await service.delete(case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.get("/{case_id}/retrieval", response_model=RetrievalRecordResponse)
async def retrieval_record(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """The searches behind the displayed results: terms, scores and ranks as computed."""
    try:
        return service.retrieval_record(case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.get("/{case_id}/analysis/activity", response_model=AnalysisActivityResponse)
async def analysis_activity(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """Progress events of the latest analysis run."""
    try:
        return service.activity_record(case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.post("/{case_id}/documents", response_model=DocumentUploadPublicResponse, status_code=201)
async def upload_document(case_id: UUID, request: Request, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Document exceeds the 50 MB upload limit.")
    content = await request.body()
    filename = unquote(request.headers.get("x-filename", "document"))
    media_type = request.headers.get("content-type", "application/octet-stream").split(";", 1)[0].strip().lower()
    evidence_repository = _evidence_repository()
    allowed_types = {"text/plain", "text/markdown", "application/pdf"}
    if media_type not in allowed_types and not filename.lower().endswith((".txt", ".md", ".pdf")):
        raise HTTPException(status_code=415, detail="Only PDF, plain-text and Markdown documents are supported. Scanned images need OCR, which is not available.")
    try:
        embedding_provider = get_runtime().embedding_provider()
        ingestion = DocumentIngestionService(evidence_repository, embedding_provider=embedding_provider)
        response = await ingestion.upload_document(DocumentUploadRequest(case_id=case_id, file_content=content, original_filename=filename, media_type=media_type))
        if not any("identical content" in warning for warning in response.warnings):
            await ingestion.extract_candidate_facts(case_id, response.document_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    canonical_case = service.repository.get_case(case_id)
    if not canonical_case:
        raise HTTPException(status_code=404, detail="Case not found.")
    
    service.repository.append_assertion(
        case_id,
        Assertion(
            id=uuid4(),
            case_id=case_id,
            source=AssertionSource.EVIDENCE_DERIVED,
            lifecycle=AssertionLifecycle.ACTIVE,
            provenance=[ProvenanceRef(source_id=str(response.document_id), source_type="evidence")]
        ),
        canonical_case.revision
    )

    document = evidence_repository.get_document(response.document_id)
    if document and embedding_provider is None and document.extraction_status.value == "extracted":
        document.warnings.append("Local BGE-M3 indexing is unavailable in this runtime; lexical evidence retrieval remains active.")
        evidence_repository.save_document(document)
    return {**response.model_dump(mode="json"), "document": document.model_dump(mode="json") if document else None}


@router.get("/{case_id}/documents", response_model=DocumentListResponse)
async def list_documents(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    evidence_repository = _evidence_repository()
    documents = sorted(evidence_repository.list_documents(case_id), key=lambda item: item.uploaded_at, reverse=True)
    return {"documents": [item.model_dump(mode="json", exclude={"provenance"}) for item in documents]}


@router.get("/{case_id}/documents/{document_id}/source", response_model=DocumentSourceResponse)
async def document_source(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    evidence_repository = _evidence_repository()
    document = evidence_repository.get_document(document_id)
    if not document or document.case_id != case_id: raise HTTPException(status_code=404, detail="Document not found.")
    chunks = sorted(evidence_repository.list_chunks(case_id, document_id), key=lambda item: item.sequence)
    return {"document": document.model_dump(mode="json", exclude={"provenance"}), "source_sections": [{"chunk_id": str(item.chunk_id), "sequence": item.sequence, "page_start": item.page_start, "page_end": item.page_end, "line_start": item.line_start, "line_end": item.line_end, "exact_text": item.exact_text, "evidence_type": item.evidence_type.value} for item in chunks]}


@router.delete("/{case_id}/documents/{document_id}", status_code=204)
async def delete_document(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service)):
    canonical_case = service.repository.get_case(case_id)
    if not canonical_case:
        raise HTTPException(status_code=404, detail="Case not found.")
        
    if not _evidence_repository().delete_document(case_id, document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
        
    service.repository.append_assertion(
        case_id,
        Assertion(id=uuid4(), case_id=case_id, source=AssertionSource.EVIDENCE_DERIVED, lifecycle=AssertionLifecycle.WITHDRAWN),
        canonical_case.revision
    )


@router.get("/{case_id}/evidence", response_model=EvidenceCardsResponse)
async def evidence_cards(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    state = await _case_or_404(case_id, service)
    evidence_repository = _evidence_repository()
    documents = {item.document_id: item for item in evidence_repository.list_documents(case_id)}
    links_by_chunk: dict[UUID, list[str]] = {}
    for link in evidence_repository.list_fact_evidence_links(case_id):
        for chunk_id in link.evidence_source_chunk_ids: links_by_chunk.setdefault(chunk_id, []).append(link.relation.value)
    reconciliation_relation = {"corroborates_existing_fact": "supports", "contradicts_existing_fact": "contradicts", "potentially_resolves_missing_fact": "mentions", "new_unverified_fact": "unclear", "duplicate": "unclear", "ambiguous": "unclear"}
    for item in DocumentFactReconciler().reconcile(state, evidence_repository):
        relation = reconciliation_relation[item.status.value]
        for chunk_id in item.evidence_chunk_ids:
            links_by_chunk.setdefault(chunk_id, []).append(relation)
    cards = []
    for chunk in evidence_repository.list_chunks(case_id):
        document = documents.get(chunk.document_id)
        cards.append({"chunk_id": str(chunk.chunk_id), "document_id": str(chunk.document_id), "document_name": document.display_name if document else "Document", "page_start": chunk.page_start, "page_end": chunk.page_end, "line_start": chunk.line_start, "line_end": chunk.line_end, "exact_text": chunk.exact_text, "evidence_type": chunk.evidence_type.value, "relations": sorted(set(links_by_chunk.get(chunk.chunk_id, ["unclear"])))})
    return {"evidence": cards}


@router.get("/{case_id}/reasoning-graph", response_model=ReasoningGraphSummaryResponse)
async def reasoning_graph_summary(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    state = await _case_or_404(case_id, service); graph, validation, reconciliations = _build_validated_graph(state)
    matrices = [SupportMatrixService().generate(graph, issue.id).model_dump(mode="json") for issue in state.legal_issues]
    return {"graph_version": graph.graph_version, "source_revision": graph.source_revision, "stale": state.analysis_stale, "node_count": len(graph.nodes), "edge_count": len(graph.edges), "node_counts": {kind.value: sum(node.node_type == kind for node in graph.nodes.values()) for kind in ReasoningNodeType}, "edge_counts": {kind.value: sum(edge.edge_type == kind for edge in graph.edges.values()) for kind in ReasoningEdgeType}, "source_counts": {category.value: sum(node.source_category == category for node in graph.nodes.values()) for category in SourceCategory}, "validation": validation.model_dump(mode="json"), "reconciliations": [item.model_dump(mode="json") for item in reconciliations], "support_matrices": matrices, "performance": {"build_ms": graph.build_ms, "validation_ms": graph.validation_ms, "support_matrix_ms": round(sum(item.get("generated_ms", 0) for item in matrices), 3)}}


@router.get("/{case_id}/issues/{issue_id}/support", response_model=IssueSupportMatrix)
async def issue_support(case_id: UUID, issue_id: str, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    state = await _case_or_404(case_id, service); graph, _, _ = _build_validated_graph(state)
    try: return SupportMatrixService().generate(graph, issue_id).model_dump(mode="json")
    except KeyError as exc: raise HTTPException(status_code=404, detail="Issue not found.") from exc


@router.get("/{case_id}/issues/{issue_id}/graph", response_model=ProvenanceTrace)
async def issue_graph(case_id: UUID, issue_id: str, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """Validated nodes and relationships around one issue, for the reasoning view."""
    state = await _case_or_404(case_id, service); graph, _, _ = _build_validated_graph(state)
    try: trace = CaseGraphQueryService(graph, max_depth=2, max_nodes=60).trace_provenance(graph_node_id(ReasoningNodeType.ISSUE, issue_id), ISSUE_VIEW_EDGES)
    except KeyError as exc: raise HTTPException(status_code=404, detail="Issue not found.") from exc
    return trace.model_dump(mode="json")


@router.get("/{case_id}/provenance/{node_id}", response_model=ProvenanceTrace)
async def provenance_trace(case_id: UUID, node_id: str, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    state = await _case_or_404(case_id, service); graph, _, _ = _build_validated_graph(state)
    try: trace = CaseGraphQueryService(graph).trace_provenance(unquote(node_id))
    except KeyError as exc: raise HTTPException(status_code=404, detail="Reasoning node not found.") from exc
    return trace.model_dump(mode="json")


@router.post("/{case_id}/clarify", response_model=CaseResponse)
async def clarify_case(case_id: UUID, request: Request, payload: ClarifyRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository)) -> CaseResponse:
    """Record a user-provided answer to a specific clarification question and mark the case stale."""
    key = request.headers.get("Idempotency-Key")
    payload_hash = hashlib.sha256(f"{case_id}:{payload.model_dump_json()}".encode()).hexdigest()
    
    if key:
        record = idem_repo.get_record(key)
        if record:
            if record["request_fingerprint"] != payload_hash:
                raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Idempotency key collision with different payload"})
            if record["response_payload"]:
                return CaseResponse.model_validate_json(record["response_payload"])
            else:
                raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})
        if not idem_repo.acquire_lock(key, "clarify_case", payload_hash):
            raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})

    try:
        resp = CaseResponse(case=await service.answer_clarification(case_id, payload.question_id, payload.answer))
        if key:
            idem_repo.complete_record(key, 200, resp.model_dump_json())
        return resp
    except CaseNotFoundError as exc:
        if key: idem_repo.release(key)
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    except ClarificationQuestionNotFoundError as exc:
        if key: idem_repo.release(key)
        raise HTTPException(status_code=404, detail="That clarification question is not open for this case.") from exc
    except (CaseNotReadyError, AnalysisInProgressError) as exc:
        if key: idem_repo.release(key)
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{case_id}/clarify/batch", response_model=CaseResponse)
async def clarify_case_batch(case_id: UUID, request: Request, payload: ClarifyBatchRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository)) -> CaseResponse:
    """Submit several clarification answers atomically; unknown or declined answers never become facts.

    A repeated Idempotency-Key returns the current case instead of recording the answers twice.
    """
    key = request.headers.get("Idempotency-Key")
    fingerprint = hashlib.sha256(f"{case_id}:{payload.model_dump_json()}".encode()).hexdigest()
    try:
        if key and not idem_repo.acquire_lock(key, "clarify_batch", fingerprint):
            record = idem_repo.get_record(key)
            if record and record["request_fingerprint"] == fingerprint and record["response_status"]:
                return CaseResponse(case=await service.get(case_id))
            raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "These answers are already being saved."})
        try:
            state = await service.answer_clarifications(case_id, [(item.question_id, item.answer) for item in payload.answers])
        except BaseException:
            if key:
                idem_repo.release(key)
            raise
        if key:
            idem_repo.complete_record(key, 200, json.dumps({"case_id": str(case_id)}))
        return CaseResponse(case=state)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    except QuestionClosedError as exc:
        raise HTTPException(status_code=409, detail={"error": "QUESTIONS_CLOSED", "message": "Some of these questions are no longer open. Nothing was saved; review the remaining questions and submit again.", "question_ids": exc.question_ids}) from exc
    except (CaseNotReadyError, AnalysisInProgressError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{case_id}/followup", response_model=CaseResponse)
async def follow_up_case(case_id: UUID, request: Request, payload: FollowUpRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository)) -> CaseResponse:
    """Answer a bounded follow-up question inside the case workspace."""
    key = request.headers.get("Idempotency-Key")
    payload_hash = hashlib.sha256(f"{case_id}:{payload.model_dump_json()}".encode()).hexdigest()
    
    if key:
        record = idem_repo.get_record(key)
        if record:
            if record["request_fingerprint"] != payload_hash:
                raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Idempotency key collision with different payload"})
            if record["response_payload"]:
                return CaseResponse.model_validate_json(record["response_payload"])
            else:
                raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})
        if not idem_repo.acquire_lock(key, "follow_up_case", payload_hash):
            raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})

    try:
        resp = CaseResponse(case=await service.answer_followup(case_id, payload.text, payload.intent.value))
        if key:
            idem_repo.complete_record(key, 200, resp.model_dump_json())
        return resp
    except BaseException as exc:
        if key:
            idem_repo.release(key)
        if isinstance(exc, CaseNotFoundError):
            raise HTTPException(status_code=404, detail="Case not found.") from exc
        if isinstance(exc, (CaseNotReadyError, AnalysisInProgressError)):
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        raise


@router.post("/{case_id}/analyze", response_model=CaseResponse, status_code=202)
async def analyze_case(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> CaseResponse:
    """Start (or attach to) the background analysis and return immediately."""
    try:
        await service.start_analysis(case_id)
        return CaseResponse(case=await service.get(case_id))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


def encode_sse(event_name: str, payload: dict[str, object]) -> str:
    sequence = payload.get("sequence")
    prefix = f"id: {sequence}\n" if sequence is not None else ""
    return f"{prefix}event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"


def _sse_response(source) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        try:
            async for payload in source:
                if hasattr(payload, "model_dump"):
                    payload = payload.model_dump(mode="json")
                if payload.get("type") == "heartbeat":
                    yield ": keep-alive\n\n"
                    continue
                yield encode_sse(str(payload.get("type", "message")), payload)
        except CaseNotFoundError:
            yield encode_sse("error", {"type": "error", "title": "Case not found", "summary": "Create a case before starting analysis."})
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/{case_id}/analyze/stream")
async def analyze_case_stream(case_id: UUID, after: int = -1, service: CaseApplicationService = Depends(get_case_service)) -> StreamingResponse:
    """Start or attach to the case's analysis and stream progress. Closing the stream does not stop the analysis."""
    require = getattr(service, "_require_case", None)
    if require is not None:
        try:
            require(case_id)
        except CaseNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Case not found.") from exc
        return _sse_response(service.analyze_stream(case_id, after=after))
    return _sse_response(service.analyze_stream(case_id))


@router.get("/{case_id}/analysis/events")
async def analysis_events(case_id: UUID, after: int = -1, service: CaseApplicationService = Depends(get_case_service)) -> StreamingResponse:
    """Re-attach to a running analysis (e.g. after a page refresh). Ends immediately if none is active."""
    try:
        service._require_case(case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    return _sse_response(service.follow_stream(case_id, after=after))


@router.get("/{case_id}/analysis/diagnostics")
async def analysis_diagnostics(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """Developer diagnostics for the latest run: stage timeline and model-call manifest (no prompts or outputs)."""
    try:
        return service.run_diagnostics(case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
