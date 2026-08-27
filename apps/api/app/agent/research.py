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


@dataclass(frozen=True)
class ResearchActivity:
    kind: str
    title: str
    summary: str
    metadata: dict[str, object]


class RestrictedLegalRetrievalTool:
    """The only corpus capability exposed to research orchestration."""
    def __init__(self, service: LegalRetrievalService): self._service = service
    async def search_legal_authorities(self, query: LegalSearchQuery) -> LegalRetrievalPacket:
        return await self._service.search(query)


def validate_authority_support(state: CaseState) -> list[str]:
    known = {authority.id for authority in state.retrieved_authorities}
    unsupported: list[str] = []
    for analysis in state.issue_analyses:
        for support in analysis.authority_support:
            if not support.chunk_ids or any(chunk_id not in known for chunk_id in support.chunk_ids):
                unsupported.append(support.proposition)
    return unsupported