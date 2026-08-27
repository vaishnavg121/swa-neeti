import json
from pathlib import Path
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.providers.factory import create_provider
from app.legal.embeddings import create_embedding_provider
from app.legal.repositories import InMemoryLegalCorpusRepository, SqliteLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.adversarial import AdversarialReasoningService
from app.repositories.cases import InMemoryCaseRepository
from app.schemas.cases import CaseCreatedResponse, CaseResponse, CreateCaseRequest
from app.services.cases import CaseNotFoundError, CaseService

router = APIRouter(prefix="/api/cases", tags=["cases"])
repository = InMemoryCaseRepository()


def get_case_service() -> CaseService:
    database = Path("data/legal/corpus.sqlite3")
    corpus = SqliteLegalCorpusRepository(database) if database.exists() else InMemoryLegalCorpusRepository()
    retrieval = LegalRetrievalService(corpus, create_embedding_provider(get_settings()))
    return CaseService(repository=repository, provider=create_provider(get_settings()), retrieval_tool=RestrictedLegalRetrievalTool(retrieval), adversarial_service=AdversarialReasoningService())


@router.post("", response_model=CaseCreatedResponse, status_code=201)
async def create_case(payload: CreateCaseRequest, service: CaseService = Depends(get_case_service)) -> CaseCreatedResponse:
    case = await service.create(payload.intake, payload.jurisdiction)
    return CaseCreatedResponse(case_id=case.case_id, status=case.status.value)


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(case_id: UUID, service: CaseService = Depends(get_case_service)) -> CaseResponse:
    try:
        return CaseResponse(case=await service.get(case_id))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


@router.post("/{case_id}/analyze", response_model=CaseResponse)
async def analyze_case(case_id: UUID, service: CaseService = Depends(get_case_service)) -> CaseResponse:
    try:
        return CaseResponse(case=await service.analyze(case_id))
    except CaseNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Case not found.") from exc


def encode_sse(event_name: str, payload: dict[str, object]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"


@router.post("/{case_id}/analyze/stream")
async def analyze_case_stream(case_id: UUID, service: CaseService = Depends(get_case_service)) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        try:
            async for stream_event in service.analyze_stream(case_id):
                yield encode_sse(stream_event.type.value, stream_event.model_dump(mode="json"))
        except CaseNotFoundError:
            yield encode_sse("error", {"title": "Case not found", "summary": "Create a case before starting analysis."})
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
