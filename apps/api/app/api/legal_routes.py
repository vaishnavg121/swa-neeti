from uuid import UUID
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.legal.repositories import InMemoryLegalCorpusRepository, SqliteLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery, LegalRetrievalPacket
from app.legal.embeddings import create_embedding_provider
from app.core.config import get_settings

router = APIRouter(prefix="/api/legal", tags=["legal-debug"])
_database_path = Path("data/legal/corpus.sqlite3")
repository = SqliteLegalCorpusRepository(_database_path) if _database_path.exists() else InMemoryLegalCorpusRepository()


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
    return item.model_dump(mode="json")


@router.post("/search", response_model=LegalRetrievalPacket)
async def search(query: LegalSearchQuery) -> LegalRetrievalPacket:
    return await LegalRetrievalService(repository, create_embedding_provider(get_settings())).search(query)
