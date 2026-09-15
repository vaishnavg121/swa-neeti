import math
from typing import List, Dict, Any
from app.legal.benchmark_models import LegalRetrievalBenchmarkCase

def calculate_mrr(ranks: List[int]) -> float:
    if not ranks:
        return 0.0
    return 1.0 / min(ranks)

def calculate_recall_at_k(retrieved: List[str], relevant: List[str], k: int) -> float:
    if not relevant:
        return 1.0 if not retrieved else 0.0
    retrieved_k = retrieved[:k]
    hits = sum(1 for r in relevant if r in retrieved_k)
    return hits / len(relevant)

def calculate_precision_at_k(retrieved: List[str], relevant: List[str], k: int) -> float:
    if k == 0 or not retrieved:
        return 0.0
    retrieved_k = retrieved[:k]
    hits = sum(1 for r in retrieved_k if r in relevant)
    return hits / len(retrieved_k)

def calculate_ndcg_at_k(retrieved: List[str], relevant_scores: Dict[str, int], k: int) -> float:
    dcg = 0.0
    for i, doc_id in enumerate(retrieved[:k]):
        rel = relevant_scores.get(doc_id, 0)
        dcg += (2**rel - 1) / math.log2(i + 2)
        
    # Ideal DCG
    ideal_scores = sorted(relevant_scores.values(), reverse=True)[:k]
    idcg = 0.0
    for i, rel in enumerate(ideal_scores):
        idcg += (2**rel - 1) / math.log2(i + 2)
        
    return dcg / idcg if idcg > 0 else 0.0

def calculate_useful_authority_precision_at_5(retrieved: List[str], relevant_scores: Dict[str, int]) -> float:
    """
    Among first 5 returned legal authorities, how many are graded RELEVANT (2) or HIGHLY_RELEVANT (3)?
    """
    k = 5
    retrieved_k = retrieved[:k]
    if not retrieved_k:
        return 0.0
    useful_hits = sum(1 for r in retrieved_k if relevant_scores.get(r, 0) >= 2)
    return useful_hits / len(retrieved_k)

def grade_relevance(case: LegalRetrievalBenchmarkCase) -> Dict[str, int]:
    scores = {}
    for r in case.expected_highly_relevant_ids:
        scores[r] = 3
    for r in case.expected_relevant_ids:
        scores[r] = 2
    for r in case.acceptable_ids:
        scores[r] = 1
    for r in case.explicitly_irrelevant_ids:
        scores[r] = 0
    return scores
