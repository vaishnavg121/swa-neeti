import pytest
from app.legal.benchmark_models import LegalRetrievalBenchmarkCase
from app.legal.benchmark_metrics import (
    calculate_mrr, calculate_recall_at_k, calculate_precision_at_k,
    calculate_ndcg_at_k, calculate_useful_authority_precision_at_5, grade_relevance
)

def test_mrr():
    assert calculate_mrr([1]) == 1.0
    assert calculate_mrr([3, 1]) == 1.0
    assert calculate_mrr([3]) == 1/3
    assert calculate_mrr([]) == 0.0

def test_recall():
    retrieved = ["a", "b", "c"]
    relevant = ["b", "d"]
    assert calculate_recall_at_k(retrieved, relevant, 1) == 0.0
    assert calculate_recall_at_k(retrieved, relevant, 3) == 0.5
    
def test_precision():
    retrieved = ["a", "b", "c"]
    relevant = ["b", "c", "d"]
    assert calculate_precision_at_k(retrieved, relevant, 1) == 0.0
    assert calculate_precision_at_k(retrieved, relevant, 2) == 0.5
    assert calculate_precision_at_k(retrieved, relevant, 3) == 2/3

def test_useful_authority_precision():
    retrieved = ["a", "b", "c"]
    scores = {"a": 3, "b": 1, "c": 2}
    # "a" (3) and "c" (2) are useful. "b" (1) is not.
    # Total retrieved = 3. Useful = 2.
    assert calculate_useful_authority_precision_at_5(retrieved, scores) == 2/3
