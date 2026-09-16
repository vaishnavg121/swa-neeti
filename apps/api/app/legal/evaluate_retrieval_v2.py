import asyncio
import json
import argparse
from datetime import datetime
from pathlib import Path
from collections import defaultdict

from app.legal.benchmark_models import LegalRetrievalBenchmarkCase, BenchmarkResult
from app.legal.benchmark_metrics import (
    calculate_mrr, calculate_recall_at_k, calculate_precision_at_k, 
    calculate_ndcg_at_k, calculate_useful_authority_precision_at_5, grade_relevance
)
from app.legal.benchmark_fixtures import STATUTE_FIXTURES
from app.legal.benchmark_fixtures_v3 import STATUTE_FIXTURES_V3, PRECEDENT_FIXTURES_V3
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.embeddings import BGEM3EmbeddingProvider, NvidiaEmbeddingProvider
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery, ReciprocalRankFusion, CandidateFusionStrategy
from uuid import UUID

class LexicalOnlyFusion(CandidateFusionStrategy):
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]:
        scores = {}
        # exact_ids, lexical, dense
        for i, rank_list in enumerate(ranked_lists[:2]): # exact and lexical only
            for rank, cid in enumerate(rank_list, 1):
                scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        return scores

class DenseOnlyFusion(CandidateFusionStrategy):
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]:
        scores = {}
        for rank, cid in enumerate(ranked_lists[0], 1): # exact
            scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        if len(ranked_lists) > 2:
            for rank, cid in enumerate(ranked_lists[2], 1): # dense
                scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        return scores

async def evaluate_pipeline(retriever, fixtures, domain="STATUTE"):
    total_mrr, total_ndcg, total_recall_1, total_recall_3, total_recall_5 = 0.0, 0.0, 0.0, 0.0, 0.0
    total_precision_1, total_precision_3, total_precision_5, total_uap_5 = 0.0, 0.0, 0.0, 0.0
    distractor_rejection_success, distractor_total = 0, 0
    gap_detection_success, gap_total = 0, 0
    
    category_metrics = defaultdict(lambda: {"count": 0, "mrr": 0.0, "recall_3": 0.0})
    
    for case in fixtures:
        query = LegalSearchQuery(query_text=case.query_text)
        try:
            packet = await retriever.search(query)
            retrieved = [res.document_id for res in packet.results]
            # dedup preserving order
            seen = set()
            dedup_retrieved = []
            for d in retrieved:
                if d not in seen:
                    seen.add(d)
                    dedup_retrieved.append(d)
            retrieved = dedup_retrieved
        except Exception as e:
            print(f"Error querying {case.query_text}: {e}")
            retrieved = []
            
        ranks = []
        relevant_scores = grade_relevance(case)
        for i, r in enumerate(retrieved):
            if r in relevant_scores and relevant_scores[r] > 0:
                ranks.append(i + 1)
                
        mrr = calculate_mrr(ranks)
        ndcg = calculate_ndcg_at_k(retrieved, relevant_scores, 5)
        
        all_relevant = case.expected_highly_relevant_ids + case.expected_relevant_ids + case.acceptable_ids
        
        r1 = calculate_recall_at_k(retrieved, all_relevant, 1)
        r3 = calculate_recall_at_k(retrieved, all_relevant, 3)
        r5 = calculate_recall_at_k(retrieved, all_relevant, 5)
        p1 = calculate_precision_at_k(retrieved, all_relevant, 1)
        p3 = calculate_precision_at_k(retrieved, all_relevant, 3)
        p5 = calculate_precision_at_k(retrieved, all_relevant, 5)
        uap = calculate_useful_authority_precision_at_5(retrieved, relevant_scores)
        
        total_mrr += mrr
        total_ndcg += ndcg
        total_recall_1 += r1
        total_recall_3 += r3
        total_recall_5 += r5
        total_precision_1 += p1
        total_precision_3 += p3
        total_precision_5 += p5
        total_uap_5 += uap
        
        if case.category == "distractor":
            distractor_total += 1
            if not retrieved: distractor_rejection_success += 1
        if case.expected_corpus_gap:
            gap_total += 1
            if not retrieved: gap_detection_success += 1

        cat = case.category
        category_metrics[cat]["count"] += 1
        category_metrics[cat]["mrr"] += mrr
        category_metrics[cat]["recall_3"] += r3

    n = len(fixtures)
    if n == 0: return {}

    for cat in category_metrics:
        c = category_metrics[cat]["count"]
        category_metrics[cat]["mrr"] /= c
        category_metrics[cat]["recall_3"] /= c

    return {
        "mrr": total_mrr / n,
        "ndcg_5": total_ndcg / n,
        "recall_1": total_recall_1 / n,
        "recall_3": total_recall_3 / n,
        "recall_5": total_recall_5 / n,
        "precision_1": total_precision_1 / n,
        "precision_3": total_precision_3 / n,
        "precision_5": total_precision_5 / n,
        "useful_authority_precision_5": total_uap_5 / n,
        "distractor_rejection_rate": (distractor_rejection_success / distractor_total) if distractor_total else 1.0,
        "corpus_gap_detection_accuracy": (gap_detection_success / gap_total) if gap_total else 1.0,
        "category_metrics": dict(category_metrics)
    }

async def run_experiments():
    db_path = Path("artifacts/supreme_court_corpus_d3c_v1.db")
    repo = SqliteLegalCorpusRepository(db_path)
    
    # Eval set is 30% of fixtures (pseudo-random split based on id)
    statute_eval = [f for i, f in enumerate(STATUTE_FIXTURES_V3) if i % 3 == 0]
    precedent_eval = [f for i, f in enumerate(PRECEDENT_FIXTURES_V3) if i % 3 == 0]
    
    results = {}
    
    # 1. Lexical Only
    print("Running A. Lexical Only...")
    lex_retriever = LegalRetrievalService(repository=repo, embedding_provider=None, fusion=LexicalOnlyFusion())
    results["A_Lexical_Statute"] = await evaluate_pipeline(lex_retriever, statute_eval, "STATUTE")
    results["A_Lexical_Precedent"] = await evaluate_pipeline(lex_retriever, precedent_eval, "PRECEDENT")
    
    # We will wait for BGE and Nemotron embeddings to finish first, but mock structure here
    
    out_file = Path("artifacts/retrieval_benchmark_d2.json")
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2)
    print("Baseline experiments saved.")

if __name__ == "__main__":
    asyncio.run(run_experiments())
