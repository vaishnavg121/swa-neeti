"""Allowances for a shared deployment. Every limit is off (0) on a local installation."""
from __future__ import annotations

from app.core.config import Settings
from app.domain.accounts import AccountRepository, UsageLimitError
from app.domain.repositories_v2 import transaction

_PER_USER = {"analysis": "analyses_per_user_per_day", "message": "messages_per_user_per_day", "upload": "uploads_per_user_per_day"}
_NAMES = {"analysis": "analyses", "message": "messages", "upload": "document uploads"}


class UsageLimiter:
    def __init__(self, account: AccountRepository, settings: Settings):
        self.account = account
        self.settings = settings

    def limit(self, kind: str) -> int:
        return getattr(self.settings, _PER_USER[kind])

    def consume(self, kind: str) -> str | None:
        """Count one use, or refuse. Returns a receipt that ``refund`` accepts."""
        limit = self.limit(kind)
        shared = self.settings.analyses_per_day if kind == "analysis" else 0
        if not limit and not shared:
            return None
        with transaction(self.account.conn):
            if kind == "analysis":
                self.account.lock_analysis_allowance(bool(shared))
            if limit and self.account.used_today(kind) >= limit:
                raise UsageLimitError(f"You have used all {limit} {_NAMES[kind]} for today. The allowance renews at 5:30 AM India time.")
            if shared and self.account.used_today_by_everyone(kind) >= shared:
                raise UsageLimitError("Swa.Neeti has reached its free research capacity for today. Your case is saved. Please try again after 5:30 AM India time.")
            return self.account.record_use(kind)

    def refund(self, receipt: str | None) -> None:
        if receipt:
            self.account.refund(receipt)

    def check_new_case(self) -> None:
        limit = self.settings.max_cases_per_user
        if limit and self.account.case_count() >= limit:
            raise UsageLimitError(f"You have reached the limit of {limit} cases. Delete one you no longer need to start another.")

    def summary(self) -> list[dict]:
        return [{"kind": kind, "limit": self.limit(kind), "used": self.account.used_today(kind)} for kind in _PER_USER if self.limit(kind)]
