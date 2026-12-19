import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from urllib.parse import quote, unquote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from app.agent.adversarial import AdversarialReasoningService
from app.agent.research import RestrictedLegalRetrievalTool
from app.core.auth import User, current_user
from app.core.config import get_settings
from app.domain.accounts import AccountRepository
from app.domain.db_v2 import apply_migrations, get_v2_connection
from app.domain.execution import run_database
from app.domain.models_v2 import Assertion, AssertionLifecycle, AssertionSource, ProvenanceRef
from app.domain.provider_keys import ProviderKeyRepository
from app.domain.repositories_v2 import IdempotencyRepository, SqliteCanonicalCaseRepository
from app.legal.case_retrieval import CaseLawRetrievalService
from app.legal.embeddings import RequestQueryEmbeddings
from app.legal.evidence import DocumentUploadRequest
from app.legal.evidence_services import DocumentIngestionService
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, CaseGraphQueryService, DocumentFactReconciler, IssueSupportMatrix, ProvenanceTrace, ReasoningEdgeType, ReasoningNodeType, SourceCategory, SupportMatrixService, graph_node_id
from app.legal.retrieval import LegalRetrievalService
from app.runtime import get_runtime
from app.schemas.cases import AnalysisActivityResponse, CaseCreatedResponse, CaseListItem, CaseResponse, ClarifyBatchRequest, ClarifyRequest, CreateCaseRequest, FollowUpRequest, RetrievalRecordResponse, UpdateCaseRequest
from app.schemas.evidence import DocumentListResponse, DocumentSourceResponse, DocumentUploadPublicResponse, EvidenceCardsResponse, ReasoningGraphSummaryResponse
from app.services.cases import CaseNotFoundError, CaseNotReadyError, ClarificationQuestionNotFoundError
from app.services.cases_v2 import AnalysisInProgressError, CaseApplicationService, QuestionClosedError
from app.services.provider_keys import ProviderKeyService
from app.services.usage import UsageLimiter

# Every route here is private: the case service, the retry records and the documents are all
# built for the verified user, so another person's case id behaves like an unknown one.
router = APIRouter(prefix="/api/cases", tags=["cases"], dependencies=[Depends(current_user)])


async def get_connections(user: User = Depends(current_user)):
    """(connection limited to this user, unrestricted connection for maintenance)."""
    database = await get_runtime().database_async()
    if database is not None:
        return database.for_user(user.id), database
    conn = get_v2_connection()
    apply_migrations(conn)
    return conn, conn


async def get_account(user: User = Depends(current_user), connections=Depends(get_connections)) -> AccountRepository:
    conn, maintenance = connections
    return AccountRepository(conn, user.id, maintenance)


async def get_usage(account: AccountRepository = Depends(get_account)) -> UsageLimiter:
    return UsageLimiter(account, get_settings())


async def get_provider_keys(account: AccountRepository = Depends(get_account)) -> ProviderKeyService:
    return ProviderKeyService(ProviderKeyRepository(account), get_settings())


async def get_idempotency_repository(user: User = Depends(current_user), connections=Depends(get_connections)) -> IdempotencyRepository:
    return IdempotencyRepository(connections[0], user.id)


async def get_v2_repository(user: User = Depends(current_user), connections=Depends(get_connections)) -> SqliteCanonicalCaseRepository:
    return SqliteCanonicalCaseRepository(connections[0], user.id)


async def get_evidence_repository(user: User = Depends(current_user), connections=Depends(get_connections)):
    conn, maintenance = connections
    if conn is not maintenance:
        from app.legal.evidence_repositories import PostgresEvidenceRepository
        return PostgresEvidenceRepository(conn)
    runtime = get_runtime()
    return await asyncio.to_thread(runtime.evidence_repository, user.id)


async def get_document_storage():
    return await asyncio.to_thread(get_runtime().document_storage)


async def get_case_service(v2_repo: SqliteCanonicalCaseRepository = Depends(get_v2_repository), evidence=Depends(get_evidence_repository), usage: UsageLimiter = Depends(get_usage), provider_keys: ProviderKeyService = Depends(get_provider_keys)) -> CaseApplicationService:
    return await asyncio.to_thread(_case_service, v2_repo, evidence, usage, provider_keys)


def _case_service(v2_repo: SqliteCanonicalCaseRepository, evidence, usage: UsageLimiter, provider_keys: ProviderKeyService) -> CaseApplicationService:
    runtime = get_runtime()
    corpus = runtime.legal_repository()
    case_law = runtime.case_law_repository()
    embedding_provider = runtime.embedding_provider()
    if embedding_provider is not None:
        embedding_provider = RequestQueryEmbeddings(embedding_provider)
    retrieval = LegalRetrievalService(corpus, embedding_provider)
    case_retrieval = CaseLawRetrievalService(case_law, embedding_provider)
    graph_builder = CaseReasoningGraphBuilder(evidence, corpus, case_law)
    return CaseApplicationService(
        repository=v2_repo, provider=runtime.provider(), retrieval_tool=RestrictedLegalRetrievalTool(retrieval, case_retrieval),
        adversarial_service=AdversarialReasoningService(), reasoning_graph_builder=graph_builder, graph_validator=CaseReasoningGraphValidator(),
        fact_reconciler=DocumentFactReconciler(), analysis_deadline_seconds=get_settings().analysis_deadline_seconds, usage=usage, provider_keys=provider_keys,
    )


def _fingerprint(*parts: str) -> str:
    return hashlib.sha256(":".join(parts).encode()).hexdigest()


def _already_done(idem_repo: IdempotencyRepository, key: str | None, operation: str, fingerprint: str) -> dict | None:
    """Claim an Idempotency-Key, or return the record of the same request if it already finished."""
    if not key:
        return None
    if len(key) > 200:
        raise HTTPException(status_code=422, detail="The Idempotency-Key is too long.")
    if idem_repo.acquire_lock(key, operation, fingerprint):
        return None
    record = idem_repo.get_record(key)
    if record and record["request_fingerprint"] != fingerprint:
        raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Idempotency key collision with different payload"})
    if record and record["response_payload"]:
        return record
    raise HTTPException(status_code=409, detail={"error": "INVALID_IDEMPOTENCY_REUSE", "message": "Concurrent operation in progress"})


async def _case_or_404(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)):
    try:
        item = await service.get(case_id)
        return item
    except CaseNotFoundError:
        raise HTTPException(status_code=404, detail="Case not found.")

@router.get("", response_model=list[CaseListItem])
async def list_cases(repo: SqliteCanonicalCaseRepository = Depends(get_v2_repository)):
    return await run_database(repo.conn, repo.list_cases)


# Containment edges (judgment to its paragraphs, document to its excerpts) are left out of the
# issue view because they say nothing about the reasoning.
ISSUE_VIEW_EDGES = set(ReasoningEdgeType) - {ReasoningEdgeType.CONTAINS}


def _build_validated_graph(state, evidence):
    runtime = get_runtime()
    corpus, case_law = runtime.legal_repository(), runtime.case_law_repository()
    builder = CaseReasoningGraphBuilder(evidence, corpus, case_law)
    reconciliations = DocumentFactReconciler().reconcile(state, evidence)
    graph = builder.build(state, reconciliations)
    validation = CaseReasoningGraphValidator().validate(graph, evidence, corpus, case_law)
    if not validation.valid:
        raise HTTPException(status_code=409, detail={"message": "Reasoning graph validation failed.", "issues": [issue.model_dump(mode="json") for issue in validation.issues]})
    return graph, validation, reconciliations


@router.post("", response_model=CaseCreatedResponse, status_code=201)
async def create_case(request: Request, payload: CreateCaseRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository), account: AccountRepository = Depends(get_account), usage: UsageLimiter = Depends(get_usage)) -> CaseCreatedResponse:
    key = request.headers.get("Idempotency-Key")
    fingerprint = _fingerprint(payload.model_dump_json())

    if getattr(service.repository, "conn", None) is not idem_repo.conn:
        # Alternate case services can store cases independently of the retry records.
        await run_database(account.conn, account.ensure_profile)
        done = await run_database(idem_repo.conn, _already_done, idem_repo, key, "create_case", fingerprint)
        if done:
            return CaseCreatedResponse.model_validate_json(done["response_payload"])
        try:
            await run_database(account.conn, usage.check_new_case)
            case = await service.create(payload.intake, payload.jurisdiction)
            response = CaseCreatedResponse(case_id=case.case_id, status=case.status.value)
            if key:
                await run_database(idem_repo.conn, idem_repo.complete_record, key, 201, response.model_dump_json())
            return response
        except BaseException:
            if key:
                await run_database(idem_repo.conn, idem_repo.release, key)
            raise

    def create() -> CaseCreatedResponse:
        with service.repository._transaction():
            account.ensure_profile()
            done = _already_done(idem_repo, key, "create_case", fingerprint)
            if done:
                return CaseCreatedResponse.model_validate_json(done["response_payload"])
            usage.check_new_case()
            case = service._create(payload.intake)
            response = CaseCreatedResponse(case_id=case.case_id, status=case.status.value)
            if key:
                idem_repo.complete_record(key, 201, response.model_dump_json())
            return response

    return await service._io(create)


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
async def delete_case(case_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence=Depends(get_evidence_repository), storage=Depends(get_document_storage), user: User = Depends(current_user)) -> None:
    """Permanently delete a case with its conversation, analyses and uploaded documents."""
    try:
        await service._io(service._require_case, case_id)
        # Files first: if the store cannot be reached nothing is deleted and the person can try again.
        documents = await run_database(evidence, evidence.list_documents, case_id)
        await storage.delete(user.id, case_id, [item.document_id for item in documents])
        await service.delete(case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.get("/{case_id}/retrieval", response_model=RetrievalRecordResponse)
async def retrieval_record(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """The searches behind the displayed results: terms, scores and ranks as computed."""
    try:
        return await service._io(service.retrieval_record, case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.get("/{case_id}/analysis/activity", response_model=AnalysisActivityResponse)
async def analysis_activity(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """Progress events of the latest analysis run."""
    try:
        return await service._io(service.activity_record, case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


ALLOWED_DOCUMENTS = {".pdf": "application/pdf", ".txt": "text/plain", ".md": "text/markdown"}


async def _read_limited(request: Request, limit: int) -> bytes:
    """Read the body without ever holding more than the limit in memory."""
    too_large = HTTPException(status_code=413, detail=f"This file is too large. The limit is {limit // (1024 * 1024)} MB.")
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise too_large
    parts, size = [], 0
    async for part in request.stream():
        size += len(part)
        if size > limit:
            raise too_large
        parts.append(part)
    return b"".join(parts)


def _document_name(header: str | None) -> tuple[str, str]:
    """A safe display name and the type that belongs to its extension."""
    name = unquote(header or "document").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()[:180] or "document"
    extension = next((item for item in ALLOWED_DOCUMENTS if name.lower().endswith(item)), None)
    if extension is None:
        raise HTTPException(status_code=415, detail="Only PDF, plain-text and Markdown documents are supported. Scanned images need OCR, which is not available.")
    return name, ALLOWED_DOCUMENTS[extension]


@router.post("/{case_id}/documents", response_model=DocumentUploadPublicResponse, status_code=201)
async def upload_document(case_id: UUID, request: Request, service: CaseApplicationService = Depends(get_case_service), evidence_repository=Depends(get_evidence_repository), storage=Depends(get_document_storage), usage: UsageLimiter = Depends(get_usage), user: User = Depends(current_user)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    filename, media_type = _document_name(request.headers.get("x-filename"))
    content = await _read_limited(request, get_settings().max_upload_mb * 1024 * 1024)
    embedding_provider = await asyncio.to_thread(get_runtime().embedding_provider)
    receipt = await run_database(usage.account.conn, usage.consume, "upload")
    ingestion = DocumentIngestionService(evidence_repository, embedding_provider=embedding_provider)
    try:
        response = await ingestion.upload_document(DocumentUploadRequest(case_id=case_id, file_content=content, original_filename=filename, media_type=media_type))
    except ValueError as exc:
        await run_database(usage.account.conn, usage.refund, receipt)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not any("identical content" in warning for warning in response.warnings):
        try:
            await storage.save(user.id, case_id, response.document_id, content, media_type)
        except Exception:
            await run_database(evidence_repository, evidence_repository.delete_document, case_id, response.document_id)
            await run_database(usage.account.conn, usage.refund, receipt)
            raise
        await ingestion.extract_candidate_facts(case_id, response.document_id)

    def record_upload():
        with service.repository.lock_case(case_id):
            canonical_case = service.repository.get_case(case_id)
            if not canonical_case:
                raise HTTPException(status_code=404, detail="Case not found.")
            service.repository.append_assertion(
                case_id,
                Assertion(
                    id=uuid4(), case_id=case_id, source=AssertionSource.EVIDENCE_DERIVED, lifecycle=AssertionLifecycle.ACTIVE,
                    provenance=[ProvenanceRef(source_id=str(response.document_id), source_type="evidence")],
                ),
                canonical_case.revision,
            )
            document = evidence_repository.get_document(response.document_id)
            if document and embedding_provider is None and document.extraction_status.value == "extracted":
                document.warnings.append("Local BGE-M3 indexing is unavailable in this runtime; lexical evidence retrieval remains active.")
                evidence_repository.save_document(document)
            return document

    document = await service._io(record_upload)
    return {**response.model_dump(mode="json"), "document": document.model_dump(mode="json") if document else None}


@router.get("/{case_id}/documents", response_model=DocumentListResponse)
async def list_documents(case_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence_repository=Depends(get_evidence_repository)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    documents = await run_database(evidence_repository, evidence_repository.list_documents, case_id)
    documents = sorted(documents, key=lambda item: item.uploaded_at, reverse=True)
    return {"documents": [item.model_dump(mode="json", exclude={"provenance"}) for item in documents]}


@router.get("/{case_id}/documents/{document_id}/source", response_model=DocumentSourceResponse)
async def document_source(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence_repository=Depends(get_evidence_repository)) -> dict[str, object]:
    await _case_or_404(case_id, service)
    document = await run_database(evidence_repository, evidence_repository.get_document, document_id)
    if not document or document.case_id != case_id: raise HTTPException(status_code=404, detail="Document not found.")
    chunks = await run_database(evidence_repository, evidence_repository.list_chunks, case_id, document_id)
    chunks = sorted(chunks, key=lambda item: item.sequence)
    return {"document": document.model_dump(mode="json", exclude={"provenance"}), "source_sections": [{"chunk_id": str(item.chunk_id), "sequence": item.sequence, "page_start": item.page_start, "page_end": item.page_end, "line_start": item.line_start, "line_end": item.line_end, "exact_text": item.exact_text, "evidence_type": item.evidence_type.value} for item in chunks]}


@router.get("/{case_id}/documents/{document_id}/file")
async def download_document(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence_repository=Depends(get_evidence_repository), storage=Depends(get_document_storage), user: User = Depends(current_user)) -> Response:
    """The original file, for its owner only. It is never given a public address."""
    await _case_or_404(case_id, service)
    document = await run_database(evidence_repository, evidence_repository.get_document, document_id)
    if not document or document.case_id != case_id:
        raise HTTPException(status_code=404, detail="Document not found.")
    content = await storage.read(user.id, case_id, document_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Only the extracted text of this document was kept, not the original file.")
    return Response(content, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(document.display_name)}", "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.delete("/{case_id}/documents/{document_id}", status_code=204)
async def delete_document(case_id: UUID, document_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence_repository=Depends(get_evidence_repository), storage=Depends(get_document_storage), user: User = Depends(current_user)):
    await _case_or_404(case_id, service)
    document = await run_database(evidence_repository, evidence_repository.get_document, document_id)
    if not document or document.case_id != case_id:
        raise HTTPException(status_code=404, detail="Document not found.")
    await storage.delete(user.id, case_id, [document_id])

    def withdraw() -> None:
        with service.repository.lock_case(case_id):
            canonical_case = service.repository.get_case(case_id)
            if not canonical_case or not evidence_repository.delete_document(case_id, document_id):
                return
            service.repository.append_assertion(
                case_id,
                Assertion(id=uuid4(), case_id=case_id, source=AssertionSource.EVIDENCE_DERIVED, lifecycle=AssertionLifecycle.WITHDRAWN),
                canonical_case.revision,
            )

    await service._io(withdraw)


@router.get("/{case_id}/evidence", response_model=EvidenceCardsResponse)
async def evidence_cards(case_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence_repository=Depends(get_evidence_repository)) -> dict[str, object]:
    state = await _case_or_404(case_id, service)
    return await run_database(evidence_repository, _evidence_cards, case_id, state, evidence_repository)


def _evidence_cards(case_id, state, evidence_repository) -> dict[str, object]:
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
async def reasoning_graph_summary(case_id: UUID, service: CaseApplicationService = Depends(get_case_service), evidence=Depends(get_evidence_repository)) -> dict[str, object]:
    state = await _case_or_404(case_id, service)
    graph, validation, reconciliations = await run_database(evidence, _build_validated_graph, state, evidence)
    matrices = [SupportMatrixService().generate(graph, issue.id).model_dump(mode="json") for issue in state.legal_issues]
    return {"graph_version": graph.graph_version, "source_revision": graph.source_revision, "stale": state.analysis_stale, "node_count": len(graph.nodes), "edge_count": len(graph.edges), "node_counts": {kind.value: sum(node.node_type == kind for node in graph.nodes.values()) for kind in ReasoningNodeType}, "edge_counts": {kind.value: sum(edge.edge_type == kind for edge in graph.edges.values()) for kind in ReasoningEdgeType}, "source_counts": {category.value: sum(node.source_category == category for node in graph.nodes.values()) for category in SourceCategory}, "validation": validation.model_dump(mode="json"), "reconciliations": [item.model_dump(mode="json") for item in reconciliations], "support_matrices": matrices, "performance": {"build_ms": graph.build_ms, "validation_ms": graph.validation_ms, "support_matrix_ms": round(sum(item.get("generated_ms", 0) for item in matrices), 3)}}


@router.get("/{case_id}/issues/{issue_id}/support", response_model=IssueSupportMatrix)
async def issue_support(case_id: UUID, issue_id: str, service: CaseApplicationService = Depends(get_case_service), evidence=Depends(get_evidence_repository)) -> dict[str, object]:
    state = await _case_or_404(case_id, service)
    graph, _, _ = await run_database(evidence, _build_validated_graph, state, evidence)
    try: return SupportMatrixService().generate(graph, issue_id).model_dump(mode="json")
    except KeyError as exc: raise HTTPException(status_code=404, detail="Issue not found.") from exc


@router.get("/{case_id}/issues/{issue_id}/graph", response_model=ProvenanceTrace)
async def issue_graph(case_id: UUID, issue_id: str, service: CaseApplicationService = Depends(get_case_service), evidence=Depends(get_evidence_repository)) -> dict[str, object]:
    """Validated nodes and relationships around one issue, for the reasoning view."""
    state = await _case_or_404(case_id, service)
    graph, _, _ = await run_database(evidence, _build_validated_graph, state, evidence)
    try: trace = CaseGraphQueryService(graph, max_depth=2, max_nodes=60).trace_provenance(graph_node_id(ReasoningNodeType.ISSUE, issue_id), ISSUE_VIEW_EDGES)
    except KeyError as exc: raise HTTPException(status_code=404, detail="Issue not found.") from exc
    return trace.model_dump(mode="json")


@router.get("/{case_id}/provenance/{node_id}", response_model=ProvenanceTrace)
async def provenance_trace(case_id: UUID, node_id: str, service: CaseApplicationService = Depends(get_case_service), evidence=Depends(get_evidence_repository)) -> dict[str, object]:
    state = await _case_or_404(case_id, service)
    graph, _, _ = await run_database(evidence, _build_validated_graph, state, evidence)
    try: trace = CaseGraphQueryService(graph).trace_provenance(unquote(node_id))
    except KeyError as exc: raise HTTPException(status_code=404, detail="Reasoning node not found.") from exc
    return trace.model_dump(mode="json")


async def _change_once(request: Request, idem_repo: IdempotencyRepository, operation: str, fingerprint: str, service, case_id: UUID, change) -> CaseResponse:
    """Run a change to a case. A repeated Idempotency-Key returns the current case instead of doing it twice."""
    key = request.headers.get("Idempotency-Key")
    try:
        if await run_database(idem_repo.conn, _already_done, idem_repo, key, operation, fingerprint):
            return CaseResponse(case=await service.get(case_id))
        try:
            state = await change()
        except BaseException:
            if key:
                await run_database(idem_repo.conn, idem_repo.release, key)
            raise
        if key:
            await run_database(idem_repo.conn, idem_repo.complete_record, key, 200, json.dumps({"case_id": str(case_id)}))
        return CaseResponse(case=state)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    except QuestionClosedError as exc:
        raise HTTPException(status_code=409, detail={"error": "QUESTIONS_CLOSED", "message": "Some of these questions are no longer open. Nothing was saved; review the remaining questions and submit again.", "question_ids": exc.question_ids}) from exc
    except ClarificationQuestionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="That clarification question is not open for this case.") from exc
    except (CaseNotReadyError, AnalysisInProgressError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{case_id}/clarify", response_model=CaseResponse)
async def clarify_case(case_id: UUID, request: Request, payload: ClarifyRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository)) -> CaseResponse:
    """Record a user-provided answer to a specific clarification question and mark the case stale."""
    async def change():
        try:
            return await service.answer_clarification(case_id, payload.question_id, payload.answer)
        except QuestionClosedError as exc:
            raise ClarificationQuestionNotFoundError(payload.question_id) from exc
    return await _change_once(request, idem_repo, "clarify_case", _fingerprint(str(case_id), payload.model_dump_json()), service, case_id, change)


@router.post("/{case_id}/clarify/batch", response_model=CaseResponse)
async def clarify_case_batch(case_id: UUID, request: Request, payload: ClarifyBatchRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository)) -> CaseResponse:
    """Submit several clarification answers atomically; unknown or declined answers never become facts."""
    return await _change_once(request, idem_repo, "clarify_batch", _fingerprint(str(case_id), payload.model_dump_json()), service, case_id,
                              lambda: service.answer_clarifications(case_id, [(item.question_id, item.answer) for item in payload.answers]))


@router.post("/{case_id}/followup", response_model=CaseResponse)
async def follow_up_case(case_id: UUID, request: Request, payload: FollowUpRequest, service: CaseApplicationService = Depends(get_case_service), idem_repo: IdempotencyRepository = Depends(get_idempotency_repository), usage: UsageLimiter = Depends(get_usage)) -> CaseResponse:
    """Answer a bounded follow-up question inside the case workspace."""
    async def change():
        await service.get(case_id)  # an unknown case must not use up the allowance
        receipt = await run_database(usage.account.conn, usage.consume, "message")
        try:
            return await service.answer_followup(case_id, payload.text, payload.intent.value, use_own_key=payload.use_own_key)
        except BaseException:
            await run_database(usage.account.conn, usage.refund, receipt)
            raise
    return await _change_once(request, idem_repo, "follow_up_case", _fingerprint(str(case_id), payload.model_dump_json(exclude={"use_own_key"})), service, case_id, change)


@router.post("/{case_id}/analyze", response_model=CaseResponse, status_code=202)
async def analyze_case(case_id: UUID, request: Request, use_own_key: bool = True, service: CaseApplicationService = Depends(get_case_service)) -> CaseResponse:
    """Start (or attach to) the background analysis and return immediately."""
    try:
        await service.start_analysis(case_id, _analysis_start_key(request), use_own_key=use_own_key)
        return CaseResponse(case=await service.get(case_id))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


def _analysis_start_key(request: Request) -> str | None:
    key = request.headers.get("Idempotency-Key")
    if key and len(key) > 200:
        raise HTTPException(status_code=422, detail="The Idempotency-Key is too long.")
    return key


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
async def analyze_case_stream(case_id: UUID, request: Request, after: int = -1, use_own_key: bool = True, service: CaseApplicationService = Depends(get_case_service)) -> StreamingResponse:
    """Start or attach to the case's analysis and stream progress. Closing the stream does not stop the analysis."""
    if not hasattr(service, "start_analysis"):
        return _sse_response(service.analyze_stream(case_id))
    try:
        # Started before the stream opens, so a refusal is an ordinary error response.
        job, _ = await service.start_analysis(case_id, _analysis_start_key(request), use_own_key=use_own_key)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    return _sse_response(service.jobs.subscribe(job, after=after))


@router.get("/{case_id}/analysis/events")
async def analysis_events(case_id: UUID, after: int = -1, service: CaseApplicationService = Depends(get_case_service)) -> StreamingResponse:
    """Re-attach to a running analysis (e.g. after a page refresh). Ends immediately if none is active."""
    try:
        await service._io(service._require_case, case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
    return _sse_response(service.follow_stream(case_id, after=after))


@router.get("/{case_id}/analysis/diagnostics")
async def analysis_diagnostics(case_id: UUID, service: CaseApplicationService = Depends(get_case_service)) -> dict[str, object]:
    """Developer diagnostics for the latest run: stage timeline and model-call manifest (no prompts or outputs)."""
    try:
        return await service._io(service.run_diagnostics, case_id)
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc
