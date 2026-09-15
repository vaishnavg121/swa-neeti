import pytest
from app.legal.ingestion import PrecedentIngestionPipeline, deterministic_judgment_id
from app.legal.repositories import InMemoryLegalCorpusRepository

def test_canonical_judgment_identity_is_deterministic():
    id1 = deterministic_judgment_id("Case A vs Case B", "2023-01-01")
    id2 = deterministic_judgment_id("Case A vs Case B", "2023-01-01")
    id3 = deterministic_judgment_id("case a VS case b!!!", "2023-01-01")
    assert id1 == id2
    assert id1 == id3

def test_idempotent_duplicate_detection():
    repo = InMemoryLegalCorpusRepository()
    pipeline = PrecedentIngestionPipeline(repo)
    
    metadata = {"case_name": "Test Case", "date": "2024-01-01", "source_url": "https://sci.gov.in/test"}
    paras = ["This is a long paragraph to bypass the extraction length checker " * 10, "Para 2 text"]
    
    # First ingestion
    success1, reason1 = pipeline.process_judgment(metadata, paras)
    assert success1
    assert reason1 == "SUCCESS"
    
    # Second ingestion with same bytes
    success2, reason2 = pipeline.process_judgment(metadata, paras)
    assert success2
    assert reason2 == "DUPLICATE_BYTES_IGNORED"

def test_paragraph_boundaries_and_provenance():
    repo = InMemoryLegalCorpusRepository()
    pipeline = PrecedentIngestionPipeline(repo)
    
    metadata = {"case_name": "Para Case", "date": "2024-02-02", "source_url": "https://sci.gov.in/test2"}
    paras = ["This is a long paragraph to bypass the extraction length checker " * 10, "Second.", "Third."]
    pipeline.process_judgment(metadata, paras)
    
    doc_id = deterministic_judgment_id("Para Case", "2024-02-02")
    chunks = [c for c in repo.list_chunks() if c.document_id == doc_id]
    
    assert len(chunks) == 3
    assert chunks[0].legal_path == f"{doc_id}/para_1"
    assert chunks[1].legal_path == f"{doc_id}/para_2"
    assert chunks[2].legal_path == f"{doc_id}/para_3"
    
def test_extraction_quality_fails_closed():
    repo = InMemoryLegalCorpusRepository()
    pipeline = PrecedentIngestionPipeline(repo)
    
    metadata = {"case_name": "Bad Case", "date": "2024-02-02"}
    
    success, reason = pipeline.process_judgment(metadata, ["<html><body>Too short</body></html>"])
    assert not success
    assert reason == "EXTRACTION_VALIDATION_FAILED"

