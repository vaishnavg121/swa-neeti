"""Profiles, usage counts and account deletion."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.domain.repositories_v2 import transaction
from app.domain.postgres import PostgresDatabase


class AccountDeletedError(RuntimeError):
    pass


class UsageLimitError(RuntimeError):
    """The person, or the whole service, has used its allowance. The message can be shown as is."""

    def __init__(self, message: str, *, retry_after: int | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class AccountRepository:
    """One person's profile and usage. ``maintenance`` is the unrestricted connection."""

    def __init__(self, conn, user_id: str, maintenance):
        self.conn = conn
        self.user_id = user_id
        self.maintenance = maintenance

    def ensure_profile(self) -> None:
        if self.conn.execute("SELECT 1 FROM profiles WHERE user_id = ?", (self.user_id,)).fetchone():
            return
        if self.conn.execute("SELECT 1 FROM deleted_accounts WHERE user_id = ?", (self.user_id,)).fetchone():
            raise AccountDeletedError("This account has been deleted.")
        with transaction(self.conn):
            self.conn.execute("INSERT INTO profiles (user_id) VALUES (?) ON CONFLICT (user_id) DO NOTHING", (self.user_id,))

    def profile(self) -> dict:
        self.ensure_profile()
        row = self.conn.execute("SELECT display_name, created_at FROM profiles WHERE user_id = ?", (self.user_id,)).fetchone()
        return {"display_name": row[0], "created_at": str(row[1]).replace(" ", "T") + "Z"}

    def set_display_name(self, name: str | None) -> None:
        self.ensure_profile()
        with transaction(self.conn):
            self.conn.execute("UPDATE profiles SET display_name = ? WHERE user_id = ?", (name, self.user_id))

    def case_count(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM cases WHERE owner_id = ?", (self.user_id,)).fetchone()[0])

    def used_today(self, kind: str) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM usage_events WHERE owner_id = ? AND kind = ? AND created_at >= ?", (self.user_id, kind, _today())).fetchone()[0])

    def used_today_by_everyone(self, kind: str) -> int:
        return int(self.maintenance.execute("SELECT COUNT(*) FROM usage_events WHERE kind = ? AND created_at >= ?", (kind, _today())).fetchone()[0])

    def lock_analysis_allowance(self, shared: bool) -> None:
        """Serialize competing reservations until the scoped transaction commits."""
        if isinstance(self.conn, PostgresDatabase):
            # A shared allowance contends globally. A per-user allowance alone
            # only contends when that person starts multiple cases.
            self.conn.execute(
                "SELECT pg_advisory_xact_lock(7240118, hashtext(?))",
                ("everyone" if shared else self.user_id,),
            )

    def record_use(self, kind: str) -> str:
        event_id = str(uuid4())
        with transaction(self.conn):
            self.conn.execute("INSERT INTO usage_events (event_id, owner_id, kind) VALUES (?, ?, ?)", (event_id, self.user_id, kind))
        return event_id

    def refund(self, event_id: str) -> None:
        with transaction(self.conn):
            self.conn.execute("DELETE FROM usage_events WHERE event_id = ? AND owner_id = ?", (event_id, self.user_id))

    def delete_everything(self) -> None:
        """Remove what is left once the person's cases are gone, and remember the id."""
        with transaction(self.maintenance):
            self.maintenance.execute("INSERT INTO deleted_accounts (user_id) VALUES (?) ON CONFLICT (user_id) DO NOTHING", (self.user_id,))
            for table in ("usage_events", "idempotency_records"):
                self.maintenance.execute(f"DELETE FROM {table} WHERE owner_id = ?", (self.user_id,))
            self.maintenance.execute("DELETE FROM user_provider_keys WHERE user_id = ?", (self.user_id,))
            self.maintenance.execute("DELETE FROM profiles WHERE user_id = ?", (self.user_id,))


def _today() -> str:
    """Start of the current day in UTC, in the format both databases compare correctly."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d 00:00:00")


def purge_expired(maintenance) -> None:
    """Retry records hold case text for a day at most; usage counts are kept for a week."""
    now = datetime.now(timezone.utc)
    with transaction(maintenance):
        maintenance.execute("DELETE FROM idempotency_records WHERE created_at < ?", ((now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),))
        maintenance.execute("DELETE FROM usage_events WHERE created_at < ?", ((now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S"),))
        maintenance.execute("DELETE FROM deleted_accounts WHERE deleted_at < ?", ((now - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S"),))
