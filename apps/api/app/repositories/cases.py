from typing import Protocol
from uuid import UUID

from app.domain.models import CaseState


class CaseRepository(Protocol):
    async def save(self, case: CaseState) -> CaseState: ...
    async def get(self, case_id: UUID) -> CaseState | None: ...


class InMemoryCaseRepository:
    """M0 adapter; replace with a PostgreSQL implementation without changing services."""
    def __init__(self) -> None:
        self._items: dict[UUID, CaseState] = {}

    async def save(self, case: CaseState) -> CaseState:
        self._items[case.case_id] = case.model_copy(deep=True)
        return case

    async def get(self, case_id: UUID) -> CaseState | None:
        item = self._items.get(case_id)
        return item.model_copy(deep=True) if item else None

