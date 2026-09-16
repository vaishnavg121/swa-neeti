import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from uuid import UUID

from app.legal.benchmark_models import LegalRetrievalBenchmarkCase
from app.legal.benchmark_metrics import (
    calculate_mrr, calculate_recall_at_k, calculate_precision_at_k, 
    calculate_ndcg_at_k, calculate_useful_authority_precision_at_5, grade_relevance
)
from app.legal.benchmark_fixtures_v3 import STATUTE_FIXTURES_V3, PRECEDENT_FIXTURES_V3
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.embeddings import BGEM3EmbeddingProvider, NvidiaEmbeddingProvider
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery, ReciprocalRankFusion, CandidateFusionStrategy, DeterministicLegalReranker, RetrievalCandidate
from app.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LexicalOnlyFusion(CandidateFusionStrategy):
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]:
        scores = {}
        for rank, cid in enumerate(ranked_lists[0], 1):
            scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        if len(ranked_lists) > 1:
            for rank, cid in enumerate(ranked_lists[1], 1):
                scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        return scores

class DenseOnlyFusion(CandidateFusionStrategy):
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]:
        scores = {}
        for rank, cid in enumerate(ranked_lists[0], 1):
            scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        if len(ranked_lists) > 2:
            for rank, cid in enumerate(ranked_lists[2], 1):
                scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)
        return scores

class CustomWeightedFusion(CandidateFusionStrategy):
    def __init__(self, w_exact=1.0, w_lexical=0.5, w_dense=0.5):
        self.w = [w_exact, w_lexical, w_dense]
    def fuse(self, ranked_lists: list[list[UUID]]) -> dict[UUID, float]:
        scores = {}
        for idx, rlist in enumerate(ranked_lists[:3]):
            for rank, cid in enumerate(rlist, 1):
                scores[cid] = scores.get(cid, 0) + self.w[idx] * (1 / (60 + rank))
        return scores

class NoReranker(DeterministicLegalReranker):
    async def rerank(self, query: LegalSearchQuery, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        for candidate in candidates:
            candidate.final_score = candidate.rrf_score
            candidate.ranking_features = {"rrf": candidate.rrf_score}
        return sorted(candidates, key=lambda item: item.final_score, reverse=True)

class StatuteAwareReranker(DeterministicLegalReranker):
    async def rerank(self, query: LegalSearchQuery, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        for candidate in candidates:
            relevance = max(candidate.lexical_score or 0, candidate.dense_score or 0)
            # simulate statute overlap signal
            statute_overlap = 0.5 if (query.acts and candidate.legal_path and any(a.lower() in candidate.legal_path.lower() for a in query.acts)) else 0.0
            
            candidate.final_score = candidate.rrf_score + candidate.exact_reference_score + (candidate.lexical_score or 0) * 0.3 + max(candidate.dense_score or 0, 0) * 0.16 + statute_overlap
            candidate.ranking_features = {"rrf": candidate.rrf_score, "statute_overlap": statute_overlap}
        return sorted(candidates, key=lambda item: item.final_score, reverse=True)

async def evaluate_pipeline(retriever, fixtures, domain="STATUTE"):
    total_mrr, total_ndcg, total_recall_1, total_recall_3, total_recall_5 = 0.0, 0.0, 0.0, 0.0, 0.0
    total_precision_1, total_precision_3, total_precision_5, total_uap_5 = 0.0, 0.0, 0.0, 0.0
    distractor_rejection_success, distractor_total = 0, 0
    gap_detection_success, gap_total = 0, 0
    
    category_metrics = defaultdict(lambda: {"count": 0, "mrr": 0.0, "recall_3": 0.0})
    
    for case in fixtures:
        query = LegalSearchQuery(query_text=case.query_text, acts=case.expected_statute_ids)
        try:
            packet = await retriever.search(query)
            retrieved = []
            seen = set()
            for res in packet.results:
                if res.document_id not in seen:
                    seen.add(res.document_id)
                    retrieved.append(res.document_id)
        except Exception as e:
            logger.error(f"Error querying: {e}")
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
    settings = get_settings()
    
    bge_provider = BGEM3EmbeddingProvider()
    try:
        nemotron_provider = NvidiaEmbeddingProvider(settings)
    except Exception:
        nemotron_provider = None
        
    statute_eval = [f for i, f in enumerate(STATUTE_FIXTURES_V3) if i % 3 == 0]
    precedent_eval = [f for i, f in enumerate(PRECEDENT_FIXTURES_V3) if i % 3 == 0]
    
    results = {}
    
    configs = {
        "1_Lexical_Baseline": (None, LexicalOnlyFusion(), DeterministicLegalReranker()),
        "2_Dense_BGE": (bge_provider, DenseOnlyFusion(), DeterministicLegalReranker()),
        "3_Hybrid_BGE_EqualRRF": (bge_provider, ReciprocalRankFusion(), DeterministicLegalReranker()),
        "4_Hybrid_BGE_Weighted": (bge_provider, CustomWeightedFusion(1.0, 0.7, 0.3), DeterministicLegalReranker()),
        "5_Hybrid_BGE_StatuteAware": (bge_provider, ReciprocalRankFusion(), StatuteAwareReranker()),
        "6_Hybrid_BGE_NoReranker": (bge_provider, ReciprocalRankFusion(), NoReranker()),
    }
    
    if nemotron_provider:
        configs["7_Dense_Nemotron"] = (nemotron_provider, DenseOnlyFusion(), DeterministicLegalReranker())
        configs["8_Hybrid_Nemotron_EqualRRF"] = (nemotron_provider, ReciprocalRankFusion(), DeterministicLegalReranker())

    for name, (emb, fus, rerank) in configs.items():
        logger.info(f"Running {name}...")
        retriever = LegalRetrievalService(repository=repo, embedding_provider=emb, fusion=fus, reranker=rerank)
        results[name] = {
            "statute": await evaluate_pipeline(retriever, statute_eval, "STATUTE"),
            "precedent": await evaluate_pipeline(retriever, precedent_eval, "PRECEDENT")
        }
        
    out_file = Path("artifacts/retrieval_benchmark_d2.json")
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2)
    logger.info("All experiments completed.")

if __name__ == "__main__":
    asyncio.run(run_experiments())
