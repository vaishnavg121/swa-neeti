from typing import List, Optional
from pydantic import BaseModel, Field

class LegalRetrievalBenchmarkCase(BaseModel):
    benchmark_id: str
    category: str
    query_text: str
    query_type: str
    source_domain: str  # STATUTE or PRECEDENT

    issue_concepts: List[str] = Field(default_factory=list)
    relevant_fact_pattern_tags: List[str] = Field(default_factory=list)

    expected_highly_relevant_ids: List[str] = Field(default_factory=list)
    expected_relevant_ids: List[str] = Field(default_factory=list)
    acceptable_ids: List[str] = Field(default_factory=list)

    explicitly_irrelevant_ids: List[str] = Field(default_factory=list)

    expected_statute_ids: List[str] = Field(default_factory=list)
    expected_provision_ids: List[str] = Field(default_factory=list)
    expected_judgment_ids: List[str] = Field(default_factory=list)

    expected_corpus_gap: bool = False

    rationale: str
    provenance: str = "curated"

class BenchmarkResult(BaseModel):
    run_id: str
    benchmark_version: str
    corpus_revision: str
    embedding_profile: str
    timestamp: str

    total_queries: int
    total_statute_queries: int
    total_precedent_queries: int
    
    # Aggregates
    mrr: float
    ndcg_5: float
    recall_1: float
    recall_3: float
    recall_5: float
    precision_1: float
    precision_3: float
    precision_5: float
    useful_authority_precision_5: float
    
    distractor_rejection_rate: float
    duplicate_rate_before_dedup: float
    duplicate_rate_after_dedup: float
    corpus_gap_detection_accuracy: float
    adverse_authority_retention_rate: float

    fabricated_id_count: int = 0
    fabricated_citation_count: int = 0

    category_metrics: dict = Field(default_factory=dict)
    failure_analysis: dict = Field(default_factory=dict)
