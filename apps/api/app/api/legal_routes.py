from uuid import UUID
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import current_user

from app.legal.repositories import InMemoryLegalCorpusRepository, SqliteLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery, LegalRetrievalPacket
from app.legal.embeddings import create_embedding_provider
from app.core.config import get_settings
from app.legal.case_law import CaseLawRetrievalPacket, CaseLawSearchQuery
from app.legal.case_repositories import InMemoryCaseLawRepository, SqliteCaseLawRepository
from app.legal.case_retrieval import CaseLawRetrievalService

router = APIRouter(prefix="/api/legal", tags=["legal-debug"], dependencies=[Depends(current_user)])
from app.runtime import get_runtime


class _Lazy:
    """Resolve the shared runtime repository on first use (keeps import cheap)."""
    def __init__(self, getter):
        self._getter = getter
    def __getattr__(self, name):
        return getattr(self._getter(), name)


repository = _Lazy(lambda: get_runtime().legal_repository())
case_repository = _Lazy(lambda: get_runtime().case_law_repository())


@router.get("/documents")
async def documents() -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in repository.documents.values()]


@router.get("/documents/{document_id}")
async def document(document_id: str) -> dict[str, object]:
    item = repository.documents.get(document_id)
    if not item: raise HTTPException(404, "Legal document not found.")
    return item.model_dump(mode="json")


@router.get("/chunks/{chunk_id}")
async def chunk(chunk_id: UUID) -> dict[str, object]:
    item = repository.get_chunk_provenance(chunk_id)
    if not item: raise HTTPException(404, "Legal chunk not found.")
    return {name: getattr(item, name).model_dump(mode="json") for name in ("chunk", "node", "version", "document", "source")}


@router.post("/search", response_model=LegalRetrievalPacket)
async def search(query: LegalSearchQuery) -> LegalRetrievalPacket:
    return await LegalRetrievalService(get_runtime().legal_repository(), get_runtime().embedding_provider()).search(query)


@router.get("/judgments")
async def judgments() -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in case_repository.judgments.values()]


@router.get("/judgments/{judgment_id}")
async def judgment(judgment_id: str) -> dict[str, object]:
    item = case_repository.judgments.get(judgment_id)
    if not item: raise HTTPException(404, "Judgment not found.")
    paragraph_count = sum(p.judgment_id == judgment_id for p in case_repository.paragraphs.values())
    return {**item.model_dump(mode="json"), "paragraph_count": paragraph_count}


@router.post("/case-law/search", response_model=CaseLawRetrievalPacket)
async def search_case_law(query: CaseLawSearchQuery) -> CaseLawRetrievalPacket:
    return await CaseLawRetrievalService(get_runtime().case_law_repository(), get_runtime().embedding_provider()).search(query)
