from dataclasses import dataclass
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery

@dataclass(frozen=True)
class EvaluationCase:
    query: str
    expected_document: str | None = None
    expected_section: str | None = None
    must_be_top_k: int = 3
    category: str = "concept"
    expected_no_result: bool = False
    is_negative: bool = False
    rejected_document: str | None = None

async def evaluate(service: LegalRetrievalService, cases: list[EvaluationCase]) -> dict[str, object]:
    statute_cases = [c for c in cases if c.category in ("exact_provision", "statute_concept", "statute", "concept")]
    precedent_cases = [c for c in cases if c.category not in ("exact_provision", "statute_concept", "statute")]
    
    async def eval_subset(subset: list[EvaluationCase]) -> dict:
        hits = {1: 0, 3: 0, 5: 0}
        reciprocal_rank = 0.0
        category_hits: dict[str, list[float]] = {}
        negative_rejection_count = 0
        negative_total = 0
        
        for case in subset:
            packet = await service.search(LegalSearchQuery(query_text=case.query, limit=5))
            rank = None
            
            if case.is_negative:
                negative_total += 1
                if not any(r.document_id == case.rejected_document for r in packet.results):
                    negative_rejection_count += 1
                    rank = 1  # Success metric for negative
            elif case.expected_no_result:
                rank = 1 if not packet.results else None
            else:
                rank = next((result.rank for result in packet.results if (case.expected_document is None or result.document_id == case.expected_document) and (case.expected_section is None or any(f"{kind}-{case.expected_section.lower()}" in result.legal_path for kind in ("section", "article")))), None)
            
            if rank:
                reciprocal_rank += 1 / rank
                for limit in hits:
                    if rank <= limit: hits[limit] += 1
                    
            category_hits.setdefault(case.category, []).append(1 / rank if rank else 0.0)
            
        count = len(subset) or 1
        return {
            "cases": len(subset),
            "hit_at_1": hits[1] / count,
            "hit_at_3": hits[3] / count,
            "hit_at_5": hits[5] / count,
            "mrr": reciprocal_rank / count,
            "category_mrr": {key: sum(values)/len(values) for key, values in category_hits.items()},
            "negative_rejection_rate": (negative_rejection_count / negative_total) if negative_total > 0 else None
        }
        
    return {
        "statutes": await eval_subset(statute_cases),
        "precedents": await eval_subset(precedent_cases)
    }
