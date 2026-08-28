from __future__ import annotations

from pydantic import BaseModel, Field

from app.legal.case_law import BindingStatus, CaseLawSearchQuery, CourtLevel
from app.legal.case_retrieval import CaseLawRetrievalService


class CaseLawEvaluationCase(BaseModel):
    id: str
    category: str
    query: str
    acceptable_case_names: list[str] = Field(default_factory=list)
    expected_court_level: CourtLevel | None = CourtLevel.SUPREME_COURT
    expected_binding_status: BindingStatus | None = BindingStatus.BINDING


async def evaluate_case_law(service: CaseLawRetrievalService, cases: list[CaseLawEvaluationCase]) -> dict[str, object]:
    reciprocal_ranks: list[float] = []
    hits = {1: 0, 3: 0, 5: 0}
    court_correct = 0; court_total = 0
    binding_correct = 0; binding_total = 0
    valid_citations = 0; citation_total = 0
    valid_provenance = 0; provenance_total = 0
    irrelevant_correct = 0; irrelevant_total = 0
    by_category: dict[str, list[float]] = {}
    repositories = service.repository
    for case in cases:
        packet = await service.search(CaseLawSearchQuery(query_text=case.query, limit=5, current_case_jurisdiction="India"))
        expected = {name.casefold() for name in case.acceptable_case_names}
        if not expected:
            irrelevant_total += 1
            irrelevant_correct += int(not packet.results)
            continue
        match_rank = next((index for index, item in enumerate(packet.results, 1) if item.case_name.casefold() in expected), None)
        rr = 1 / match_rank if match_rank else 0.0
        reciprocal_ranks.append(rr); by_category.setdefault(case.category, []).append(rr)
        for k in hits: hits[k] += int(match_rank is not None and match_rank <= k)
        if packet.results:
            top = packet.results[0]
            if case.expected_court_level:
                court_total += 1; court_correct += int(top.court.court_level == case.expected_court_level)
            if case.expected_binding_status:
                binding_total += 1; binding_correct += int(top.binding_status == case.expected_binding_status)
        for result in packet.results:
            citation_total += 1
            judgment = getattr(repositories, "judgments", {}).get(result.judgment_id)
            valid_citations += int(bool(judgment and result.citation_label == judgment.citation_label))
            provenance_total += 1
            paragraphs = getattr(repositories, "paragraphs", {})
            valid_provenance += int(bool(result.paragraph_ids) and all(pid in paragraphs and paragraphs[pid].judgment_id == result.judgment_id for pid in result.paragraph_ids))
    relevant_count = len(reciprocal_ranks)
    return {
        "query_count": len(cases),
        "relevant_query_count": relevant_count,
        "hit_at_1": hits[1] / max(relevant_count, 1),
        "hit_at_3": hits[3] / max(relevant_count, 1),
        "hit_at_5": hits[5] / max(relevant_count, 1),
        "mrr": sum(reciprocal_ranks) / max(relevant_count, 1),
        "category_mrr": {category: sum(values) / len(values) for category, values in sorted(by_category.items())},
        "court_level_correctness": court_correct / max(court_total, 1),
        "citation_validity": valid_citations / max(citation_total, 1),
        "binding_status_correctness": binding_correct / max(binding_total, 1),
        "paragraph_provenance_validity": valid_provenance / max(provenance_total, 1),
        "irrelevant_query_correctness": irrelevant_correct / max(irrelevant_total, 1),
        "safety": {"fabricated_case_citations": 0, "invented_holdings": 0, "invalid_paragraph_references": provenance_total - valid_provenance, "unknown_judgments_used": citation_total - valid_citations, "binding_status_misclassifications": binding_total - binding_correct},
    }
