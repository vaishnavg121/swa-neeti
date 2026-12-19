import json
from datetime import date
from pathlib import Path

import pytest

from app.legal.acquisition import LocalFileAdapter
from app.legal.embeddings import DeterministicEmbeddingProvider, NvidiaEmbeddingProvider
from app.core.config import Settings
from app.legal.evaluation import EvaluationCase, evaluate
from app.legal.extractors import PlainTextExtractor
from app.legal.models import DocumentType
from app.legal.parsers import IndianStatuteTextParser
from app.legal.registry import INDIA_CODE, INITIAL_DOCUMENTS
from app.legal.repositories import InMemoryLegalCorpusRepository
from app.legal.repositories import CorpusCoverageService
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery, QueryCategory, ReciprocalRankFusion, parse_query
from app.legal.services import LegalIngestionService


ROOT = Path(__file__).parent / "fixtures"


async def corpus() -> LegalRetrievalService:
    repository = InMemoryLegalCorpusRepository(); ingestion = LegalIngestionService(repository, IndianStatuteTextParser())
    await ingestion.ingest(INITIAL_DOCUMENTS["contract-act-1872"], INDIA_CODE, LocalFileAdapter(ROOT / "contract_act_excerpt.txt", "https://official.test/contract"), PlainTextExtractor(), version_label="test", effective_from=date(1872, 9, 1))
    await ingestion.ingest(INITIAL_DOCUMENTS["bns-2023"], INDIA_CODE, LocalFileAdapter(ROOT / "bns_excerpt.txt", "https://official.test/bns"), PlainTextExtractor(), version_label="test", effective_from=date(2024, 7, 1))
    service = LegalRetrievalService(repository, DeterministicEmbeddingProvider())
    await service.embed_missing()
    return service


def test_deterministic_query_analysis() -> None:
    parsed = parse_query(LegalSearchQuery(query_text="BNS Section 318(4)"))
    assert parsed.category == QueryCategory.EXACT_REFERENCE and parsed.exact_references[0].document_hint == "bns-2023" and parsed.exact_references[0].subsection == "4"
    assert parse_query(LegalSearchQuery(query_text="Section 10 of the Contract Act")).exact_references[0].document_hint == "contract-act-1872"
    assert parse_query(LegalSearchQuery(query_text="What makes an agreement enforceable?")).category == QueryCategory.CONCEPT_SEARCH
    article = parse_query(LegalSearchQuery(query_text="Article 19(1)(a) of the Constitution")).exact_references[0]
    assert article.document_hint == "constitution-of-india" and article.article == "19" and article.subsection == "1"


def test_centralized_coverage_tracks_actual_documents() -> None:
    repository = InMemoryLegalCorpusRepository(); coverage = CorpusCoverageService(repository)
    assert "evidence law (Bharatiya Sakshya Adhiniyam)" in coverage.missing_domains_for_query("electronic evidence")
    repository.save_document(INITIAL_DOCUMENTS["bsa-2023"])
    assert coverage.has_evidence_law() and not coverage.missing_domains_for_query("electronic evidence")
    repository.save_document(INITIAL_DOCUMENTS["bnss-2023"])
    assert coverage.has_procedural_law()


@pytest.mark.asyncio
async def test_exact_lookup_subsection_context_and_provenance() -> None:
    packet = await (await corpus()).search(LegalSearchQuery(query_text="BNS Section 318(4)"))
    assert packet.results[0].legal_path.endswith("section-318/subsection-4")
    assert "Section 318" in packet.results[0].context_text and packet.results[0].provenance["source_id"] == "india-code"


@pytest.mark.asyncio
async def test_filters_temporal_lexical_dense_and_coverage_warning() -> None:
    service = await corpus()
    contract = await service.search(LegalSearchQuery(query_text="free consent agreement", document_ids=["contract-act-1872"], relevant_date=date(2025, 1, 1)))
    assert contract.results and all(item.document_id == "contract-act-1872" for item in contract.results) and contract.results[0].temporal_status.value == "applicable"
    old = await service.search(LegalSearchQuery(query_text="BNS Section 318", relevant_date=date(2020, 1, 1)))
    assert not old.results
    semantic = await service.search(LegalSearchQuery(query_text="false promise to obtain money"))
    assert semantic.results[0].document_id == "bns-2023" and semantic.diagnostics.dense_candidate_count > 0
    incomplete = await service.search(LegalSearchQuery(query_text="consumer complaint"))
    assert any("coverage" in warning.lower() for warning in incomplete.warnings)


@pytest.mark.asyncio
async def test_rrf_authority_irrelevance_and_evaluation() -> None:
    assert ReciprocalRankFusion(60).fuse([[__import__("uuid").uuid4()]])
    service = await corpus()
    irrelevant = await service.search(LegalSearchQuery(query_text="What is the capital of France?"))
    assert not irrelevant.results
    cases = [EvaluationCase(**item) for item in json.loads((ROOT / "retrieval_eval.json").read_text())]
    metrics = await evaluate(service, cases)
    assert metrics["statutes"]["hit_at_3"] >= 0.8 and metrics["statutes"]["mrr"] >= 0.6


@pytest.mark.asyncio
async def test_nvidia_profile_never_falls_back_to_deterministic_vectors() -> None:
    service = await corpus()
    nvidia = NvidiaEmbeddingProvider(Settings(nvidia_api_key="test-only", legal_embedding_profile="nvidia"))
    nvidia_service = LegalRetrievalService(service.repository, nvidia)
    packet = await nvidia_service.search(LegalSearchQuery(query_text="free consent agreement"))
    assert packet.results  # lexical retrieval remains available
    assert packet.diagnostics.dense_candidate_count == 0
    assert any("nvidia-nemotron" in warning for warning in packet.warnings)
@pytest.mark.asyncio
async def test_query_embeddings_are_reused_within_a_case_service_only():
    from app.legal.embeddings import DeterministicEmbeddingProvider, RequestQueryEmbeddings

    class CountingProvider(DeterministicEmbeddingProvider):
        calls = 0

        async def embed_texts(self, texts, input_type="passage"):
            self.calls += 1
            return await super().embed_texts(texts, input_type)

    upstream = CountingProvider()
    case = RequestQueryEmbeddings(upstream)
    query = ["refund of security deposit under a contract"]
    assert await case.embed_texts(query, "query") == await case.embed_texts(query, "query")
    assert upstream.calls == 1
    await case.embed_texts(query, "passage")
    await RequestQueryEmbeddings(upstream).embed_texts(query, "query")
    assert upstream.calls == 3
