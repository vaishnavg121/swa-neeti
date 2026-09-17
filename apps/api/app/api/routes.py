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
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, CaseGraphQueryService, DocumentFactReconciler, IssueSupportMatrix, ProvenanceTrace, ReasoningEdgeType, ReasoningNodeType, SourceCategory, SupportMatrixService
from urllib.parse import unquote
from uuid import uuid4
from app.domain.models_v2 import Assertion, AssertionSource, AssertionLifecycle, ProvenanceRef

router = APIRouter(prefix="/api/cases", tags=["cases"])
from app.legal.corpus import LegalCorpusLocation
_database_path = LegalCorpusLocation.get_absolute_path()
evidence_repository = SqliteEvidenceRepository(_database_path) if _database_path.exists() else InMemoryEvidenceRepository()
case_law_repository = SqliteCaseLawRepository(_database_path) if _database_path.exists() else InMemoryCaseLawRepository()


from app.services.cases_v2 import CaseApplicationService
from app.domain.db_v2 import get_v2_connection, apply_migrations
from app.domain.repositories_v2 import SqliteCanonicalCaseRepository

from app.domain.repositories_v2 import IdempotencyRepository
def get_idempotency_repository() -> IdempotencyRepository:
    conn = get_v2_connection()
    apply_migrations(conn)
    return IdempotencyRepository(conn)

def get_v2_repository() -> SqliteCanonicalCaseRepository:
    conn = get_v2_connection()
    apply_migrations(conn)
    return SqliteCanonicalCaseRepository(conn)

def get_case_service(v2_repo: SqliteCanonicalCaseRepository = Depends(get_v2_repository)) -> CaseApplicationService:
    database = Path("data/legal/corpus.sqlite3")
    corpus = SqliteLegalCorpusRepository(database) if database.exists() else InMemoryLegalCorpusRepository()
    embedding_provider = create_embedding_provider(get_settings())
    retrieval = LegalRetrievalService(corpus, embedding_provider)
    case_retrieval = CaseLawRetrievalService(case_law_repository, embedding_provider)
    graph_builder = CaseReasoningGraphBuilder(evidence_repository, corpus, case_law_repository)
    return CaseApplicationService(repository=v2_repo, provider=create_provider(get_settings()), retrieval_tool=RestrictedLegalRetrievalTool(retrieval, case_retrieval), adversarial_service=AdversarialReasoningService(), reasoning_graph_builder=graph_builder, graph_validator=CaseReasoningGraphValidator(), fact_reconciler=DocumentFactReconciler())

async def _case_or_404(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)):
    try:
        item = await service.get(case_id)
        return item
    except CaseNotFoundError:
        raise HTTPException(status_code=404, detail="Case not found.")

@router.get("", response_model=list[dict])
async def list_cases(repo: SqliteCanonicalCaseRepository = Depends(get_v2_repository)):
    return repo.list_cases()


def _build_validated_graph(state):
    corpus = SqliteLegalCorpusRepository(_database_path) if _database_path.exists() else InMemoryLegalCorpusRepository()
    builder = CaseReasoningGraphBuilder(evidence_repository, corpus, case_law_repository)
    reconciliations = DocumentFactReconciler().reconcile(state, evidence_repository)
    graph = builder.build(state, reconciliations)
    validation = CaseReasoningGraphValidator().validate(graph, evidence_repository, corpus, case_law_repository)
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


@router.post("/{case_id}/documents", response_model=DocumentUploadPublicResponse, status_code=201)
async def upload_document(case_id: UUID, request: Request, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Document exceeds the 50 MB upload limit.")
    content = await request.body()
    filename = unquote(request.headers.get("x-filename", "document"))
    media_type = request.headers.get("content-type", "application/octet-stream").split(";", 1)[0].strip().lower()
    try:
        embedding_provider = None
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401
            embedding_provider = BGEM3EmbeddingProvider()
        except ImportError:
            pass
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
    documents = sorted(evidence_repository.list_documents(case_id), key=lambda item: item.uploaded_at, reverse=True)
    return {"documents": [item.model_dump(mode="json", exclude={"provenance"}) for item in documents]}


@router.get("/{case_id}/documents/{document_id}/source", response_model=DocumentSourceResponse)
async def document_source(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    document = evidence_repository.get_document(document_id)
    if not document or document.case_id != case_id: raise HTTPException(status_code=404, detail="Document not found.")
    chunks = sorted(evidence_repository.list_chunks(case_id, document_id), key=lambda item: item.sequence)
    return {"document": document.model_dump(mode="json", exclude={"provenance"}), "source_sections": [{"chunk_id": str(item.chunk_id), "sequence": item.sequence, "page_start": item.page_start, "page_end": item.page_end, "line_start": item.line_start, "line_end": item.line_end, "exact_text": item.exact_text, "evidence_type": item.evidence_type.value} for item in chunks]}


@router.delete("/{case_id}/documents/{document_id}", status_code=204)
async def delete_document(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service)):
    canonical_case = service.repository.get_case(case_id)
    if not canonical_case:
        raise HTTPException(status_code=404, detail="Case not found.")
        
    if not evidence_repository.delete_document(case_id, document_id): 
        raise HTTPException(status_code=404, detail="Document not found.")
        
    service.repository.append_assertion(
        case_id,
        Assertion(id=uuid4(), case_id=case_id, source=AssertionSource.EVIDENCE_DERIVED, lifecycle=AssertionLifecycle.WITHDRAWN),
        canonical_case.revision
    )


@router.get("/{case_id}/evidence", response_model=EvidenceCardsResponse)
async def evidence_cards(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    state = await _case_or_404(case_id, service)
    documents = {item.document_id: item for item in evidence_repository.list_documents(case_id)}
    links_by_chunk: dict[UUID, list[str]] = {}
    for link in evidence_repository.list_fact_evidence_links(case_id):
        for chunk_id in link.evidence_chunk_ids: links_by_chunk.setdefault(chunk_id, []).append(link.relation.value)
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
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    except ClarificationQuestionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="That clarification question is not open for this case.") from exc
    except CaseNotReadyError as exc:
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
        resp = CaseResponse(case=await service.answer_followup(case_id, payload.text, payload.intent))
        if key:
            idem_repo.complete_record(key, 200, resp.model_dump_json())
        return resp
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    except CaseNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=503, detail="The language-model provider could not answer this follow-up. Please try again.") from exc


@router.post("/{case_id}/analyze", response_model=CaseResponse)
async def analyze_case(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> CaseResponse:
    try:
        return CaseResponse(case=await service.analyze(case_id))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


def encode_sse(event_name: str, payload: dict[str, object]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"


@router.post("/{case_id}/analyze/stream")
async def analyze_case_stream(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        try:
            async for stream_event in service.analyze_stream(case_id):
                yield encode_sse(stream_event.type.value, stream_event.model_dump(mode="json"))
        except CaseNotFoundError:
            yield encode_sse("error", {"title": "Case not found", "summary": "Create a case before starting analysis."})
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
