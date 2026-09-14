from typing import Protocol, List
from uuid import UUID

from app.legal.candidates import StatuteCandidate, PrecedentCandidate, ValidatedAuthority
from app.legal.models import LegalChunk


class SearchQuery(Protocol):
    query_text: str


class StatuteRetriever(Protocol):
    async def retrieve(self, query: SearchQuery) -> List[StatuteCandidate]: ...


class PrecedentRetriever(Protocol):
    async def retrieve(self, query: SearchQuery) -> List[PrecedentCandidate]: ...


class EvidenceRetriever(Protocol):
    # Bound to case scope
    async def retrieve(self, case_id: UUID, query: SearchQuery) -> List[LegalChunk]: ...


class ResearchContextBuilder(Protocol):
    def for_issue(self, case_id: UUID, issue_id: UUID) -> dict:
        """
        Builds a bounded context dictionary resolving:
        - relevant canonical facts
        - disputed facts
        - relevant evidence references
        - prior research outcomes
        """
        ...
