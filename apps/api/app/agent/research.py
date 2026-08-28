from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import (
    AuthoritySupport,
    CaseState,
    LegalAuthority,
    ResearchGap,
    ResearchIteration,
    ResearchPlan,
    ResearchPriority,
    ResearchQuestion,
    ResearchStatus,
    ResearchSufficiency,
    SufficiencyLevel,
)
from app.legal.retrieval import LegalRetrievalPacket, LegalRetrievalResult, LegalRetrievalService, LegalSearchQuery
from app.legal.case_law import CaseLawRetrievalPacket, CaseLawSearchQuery
from app.legal.case_retrieval import CaseLawRetrievalService


@dataclass(frozen=True)
class ResearchActivity:
    kind: str
    title: str
    summary: str
    metadata: dict[str, object]


class RestrictedLegalRetrievalTool:
    """The only corpus capability exposed to research orchestration."""
    def __init__(self, service: LegalRetrievalService, case_law_service: CaseLawRetrievalService | None = None):
        self._service = service
        self._case_law_service = case_law_service
    async def search_legal_authorities(self, query: LegalSearchQuery) -> LegalRetrievalPacket:
        return await self._service.search(query)
    async def search_case_law(self, query: CaseLawSearchQuery) -> CaseLawRetrievalPacket:
        if not self._case_law_service:
            return CaseLawRetrievalPacket(query=query, results=[], candidates_considered=0, warnings=["Case-law corpus is not configured."])
        return await self._case_law_service.search(query)


def validate_authority_support(state: CaseState) -> list[str]:
    known = {authority.id for authority in state.retrieved_authorities}
    unsupported: list[str] = []
    for analysis in state.issue_analyses:
        for support in analysis.authority_support:
            if not support.chunk_ids or any(chunk_id not in known for chunk_id in support.chunk_ids):
                unsupported.append(support.proposition)
    return unsupported
