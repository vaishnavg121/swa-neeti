import pytest
from pathlib import Path
from app.legal.corpus import LegalCorpusLocation
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.research_models import ResearchQuestion, ResearchQuestionStatus
from app.legal.sufficiency import ResearchSufficiencyService, SufficiencyStatus
from app.legal.embeddings import DeterministicEmbeddingProvider
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery


def test_cwd_path_regression(monkeypatch):
    # Verify absolute path matches regardless of starting CWD
    import os
    
    # Simulate from root
    root_dir = Path(__file__).resolve().parents[4]
    monkeypatch.chdir(root_dir)
    path_from_root = LegalCorpusLocation.get_absolute_path()
    
    # Simulate from apps/api
    api_dir = root_dir / "apps" / "api"
    monkeypatch.chdir(api_dir)
    path_from_api = LegalCorpusLocation.get_absolute_path()
    
    assert path_from_root.is_absolute()
    assert path_from_api.is_absolute()
    assert path_from_root == path_from_api
    assert "corpus.sqlite3" in str(path_from_root)


def test_profile_mismatch_disables_dense():
    # Setup mock repo with some chunks but no vectors
    repo = SqliteLegalCorpusRepository(Path(":memory:"))
    # Create service with an embedding provider
    provider = DeterministicEmbeddingProvider()
    provider.profile_id = "nemotron-test-profile"
    
    # The health check will fail because there's no corpus or no vectors
    health = repo.get_health("nemotron-test-profile")
    assert health.status.value in ("CORPUS_UNAVAILABLE", "PROFILE_MISMATCH")
    
    # But let's mock the health to be PROFILE_MISMATCH specifically
    health.status = __import__("app.legal.corpus", fromlist=["RetrievalHealthStatus"]).RetrievalHealthStatus.PROFILE_MISMATCH
    repo.get_health = lambda p: health

    service = LegalRetrievalService(repo, provider)
    
    import asyncio
    query = LegalSearchQuery(query_text="free consent")
    res = asyncio.run(service.search(query))
    
    # Assert provider was disabled during search because of mismatch
    assert service.embedding_provider is None
    # No dense candidates
    assert res.diagnostics.dense_candidate_count == 0


def test_corpus_gap_sufficiency():
    # Construct a question outside known corpus coverage
    question = ResearchQuestion(
        issue_id=__import__("uuid").uuid4(),
        text="What are the maritime shipping laws?",
        source_domain="maritime law",
        status=ResearchQuestionStatus.NO_RELEVANT_AUTHORITY
    )
    
    repo = SqliteLegalCorpusRepository(Path(":memory:"))
    caps = repo.get_capabilities()
    # Force the capabilities to not include maritime law
    caps.source_domains = ["contract law", "criminal law"]
    
    svc = ResearchSufficiencyService()
    result = svc.evaluate([question], caps)
    
    assert result.status == SufficiencyStatus.CORPUS_COVERAGE_GAP
    assert "maritime law" in result.reasons[0]
    assert question.status == ResearchQuestionStatus.CORPUS_COVERAGE_GAP


def test_realistic_smoke_test_criminal_precedent():
    # Residential rental/security deposit dispute.
    question = ResearchQuestion(
        issue_id=__import__("uuid").uuid4(),
        text="Can a landlord withhold a security deposit without providing a list of damages?",
        source_domain="property law"
    )
    
    repo = SqliteLegalCorpusRepository(Path(":memory:"))
    # Mocking some capabilities
    caps = repo.get_capabilities()
    caps.source_domains = ["contract law", "criminal law", "property law"]
    
    # Since we have no actual corpus in memory, we assume a search yields nothing
    svc = ResearchSufficiencyService()
    result = svc.evaluate([question], caps)
    
    assert result.status == SufficiencyStatus.INSUFFICIENT
    assert question.status == ResearchQuestionStatus.OPEN
