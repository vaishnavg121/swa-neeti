from datetime import date
from pathlib import Path

import pytest

from app.legal.acquisition import LocalFileAdapter
from app.legal.embeddings import DeterministicEmbeddingProvider
from app.legal.extractors import PlainTextExtractor
from app.legal.models import EmbeddingSpace, IngestionOutcome, LegalDocumentVersion, NodeType, StoredEmbedding
from app.legal.parsers import IndianStatuteTextParser
from app.legal.registry import INDIA_CODE, INITIAL_DOCUMENTS, LEGISLATIVE_DEPARTMENT
from app.legal.repositories import InMemoryLegalCorpusRepository, SqliteLegalCorpusRepository
from app.legal.services import LegalIngestionService, ProvenanceService
from app.legal.validation import validate_parsed_nodes


FIXTURE = Path(__file__).parent / "fixtures" / "contract_act_excerpt.txt"
CONSTITUTION = Path(__file__).parent / "fixtures" / "constitution_excerpt.txt"


@pytest.mark.asyncio
async def test_hierarchical_ingestion_provenance_and_idempotency() -> None:
    repository = InMemoryLegalCorpusRepository(); service = LegalIngestionService(repository, IndianStatuteTextParser())
    document = INITIAL_DOCUMENTS["contract-act-1872"]
    run = await service.ingest(document, INDIA_CODE, LocalFileAdapter(FIXTURE, document.canonical_url), PlainTextExtractor(), version_label="official excerpt", effective_from=date(1872, 9, 1))
    assert run.outcome == IngestionOutcome.NEW and run.stats["chunks"] > 0
    section = next(node for node in repository.nodes.values() if node.node_type == NodeType.SECTION and node.ordinal == "10")
    assert section.legal_path == "contract-act-1872/section-10" and "free consent" in section.exact_text
    assert any(node.node_type == NodeType.SUBSECTION and node.parent_node_id == section.node_id for node in repository.nodes.values())
    chunk = next(chunk for chunk in repository.chunks.values() if chunk.legal_path == section.legal_path)
    provenance = ProvenanceService(repository).get_chunk_provenance(chunk.chunk_id)
    assert provenance and provenance.source.is_official and "Section 10" in ProvenanceService.citation_label(provenance)
    again = await service.ingest(document, INDIA_CODE, LocalFileAdapter(FIXTURE, document.canonical_url), PlainTextExtractor(), version_label="official excerpt", effective_from=date(1872, 9, 1))
    assert again.outcome == IngestionOutcome.UNCHANGED and len(repository.versions) == 1


@pytest.mark.asyncio
async def test_embeddings_are_optional_and_persistable() -> None:
    repository = InMemoryLegalCorpusRepository(); service = LegalIngestionService(repository, IndianStatuteTextParser())
    run = await service.ingest(INITIAL_DOCUMENTS["contract-act-1872"], INDIA_CODE, LocalFileAdapter(FIXTURE, "https://example.test/official.txt"), PlainTextExtractor(), version_label="fixture", effective_from=date(1872, 9, 1), embed=True, embedding_provider=DeterministicEmbeddingProvider(4))
    assert run.outcome == IngestionOutcome.NEW and all(len(chunk.embedding or []) == 4 for chunk in repository.chunks.values())


@pytest.mark.asyncio
async def test_embedding_failure_does_not_persist_partial_corpus() -> None:
    class BrokenEmbeddings:
        async def embed_texts(self, texts: list[str]) -> list[list[float]]:
            raise RuntimeError("network unavailable")
    repository = InMemoryLegalCorpusRepository()
    run = await LegalIngestionService(repository, IndianStatuteTextParser()).ingest(INITIAL_DOCUMENTS["contract-act-1872"], INDIA_CODE, LocalFileAdapter(FIXTURE, "https://example.test/official.txt"), PlainTextExtractor(), version_label="fixture", embed=True, embedding_provider=BrokenEmbeddings())  # type: ignore[arg-type]
    assert run.outcome == IngestionOutcome.FAILED and not repository.documents and not repository.chunks


def test_version_boundaries_and_unknown_dates_are_safe() -> None:
    version = LegalDocumentVersion(document_id="x", version_label="v", source_url="https://example.test", source_hash="x", content_hash="x", effective_from=date(2024, 7, 1), effective_to=date(2024, 12, 31))
    assert version.is_effective_on(date(2024, 7, 1)) and version.is_effective_on(date(2024, 12, 31))
    assert not version.is_effective_on(date(2024, 6, 30)) and not LegalDocumentVersion(document_id="x", version_label="unknown", source_url="u", source_hash="y", content_hash="z").is_effective_on(date(2024, 1, 1))


def test_malformed_parse_and_duplicate_paths_fail_validation() -> None:
    assert any(item.code == "zero_sections" for item in validate_parsed_nodes([]))
    version = LegalDocumentVersion(document_id="x", version_label="v", source_url="u", source_hash="x", content_hash="x")
    nodes = IndianStatuteTextParser().parse(INITIAL_DOCUMENTS["contract-act-1872"], version, FIXTURE.read_text()).nodes
    nodes[1].legal_path = nodes[0].legal_path
    assert any(item.code == "duplicate_paths" for item in validate_parsed_nodes(nodes))


def test_sqlite_adapter_persists_records() -> None:
    database = Path("apps/api/.test-corpus.sqlite3")
    if database.exists(): database.unlink()
    repository = SqliteLegalCorpusRepository(database)
    repository.save_source(INDIA_CODE); repository.save_document(INITIAL_DOCUMENTS["contract-act-1872"])
    assert repository.connection.execute("SELECT count(*) FROM legal_records").fetchone()[0] == 2
    repository.close()
    reloaded = SqliteLegalCorpusRepository(database)
    assert reloaded.get_source("india-code") and reloaded.get_document("contract-act-1872")
    reloaded.close()
    database.unlink()


def test_registry_has_eight_official_targets_with_identity_and_urls() -> None:
    assert len(INITIAL_DOCUMENTS) == 8
    for document in INITIAL_DOCUMENTS.values():
        assert document.canonical_url.startswith("https://") and document.source_id in {"india-code", "legislative-department"}
    for key in ("bsa-2023", "bnss-2023", "it-act-2000", "limitation-act-1963", "consumer-protection-act-2019"):
        assert INITIAL_DOCUMENTS[key].official_identifier


@pytest.mark.asyncio
async def test_constitution_hierarchy_and_article_paths() -> None:
    repository = InMemoryLegalCorpusRepository()
    run = await LegalIngestionService(repository, IndianStatuteTextParser()).ingest(INITIAL_DOCUMENTS["constitution-of-india"], LEGISLATIVE_DEPARTMENT, LocalFileAdapter(CONSTITUTION, "https://official.test/constitution"), PlainTextExtractor(), version_label="fixture")
    assert run.outcome == IngestionOutcome.NEW
    article = next(node for node in repository.nodes.values() if node.node_type == NodeType.ARTICLE and node.ordinal == "19")
    subsection = next(node for node in repository.nodes.values() if node.node_type == NodeType.SUBSECTION and node.ordinal == "1")
    clause = next(node for node in repository.nodes.values() if node.node_type == NodeType.CLAUSE and node.ordinal == "a")
    assert subsection.parent_node_id == article.node_id and clause.legal_path.endswith("article-19/subsection-1/clause-a")


def test_embedding_spaces_are_distinct_and_dimension_safe() -> None:
    deterministic = EmbeddingSpace(profile_id="deterministic-v1", provider="deterministic", model="deterministic-hash-v1", dimension=64)
    nvidia = EmbeddingSpace(profile_id="nvidia-nemotron-3-embed-1b-v1", provider="nvidia", model="nvidia/nemotron-3-embed-1b", dimension=128)
    assert deterministic.profile_id != nvidia.profile_id and deterministic.dimension != nvidia.dimension
    with pytest.raises(Exception):
        StoredEmbedding(space=nvidia, vector=[0.0] * 64)
