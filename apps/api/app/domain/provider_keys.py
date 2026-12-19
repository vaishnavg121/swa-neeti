"""Storage of a person's own model key. Only encrypted text reaches this module."""
from __future__ import annotations

from datetime import datetime, timezone

from app.domain.accounts import AccountRepository
from app.domain.repositories_v2 import transaction


class ProviderKeyRepository:
    def __init__(self, account: AccountRepository):
        self.account = account
        self.conn = account.conn
        self.user_id = account.user_id

    def save(self, ciphertext: str, last4: str, consent_version: str) -> None:
        self.account.ensure_profile()  # refuses a deleted account
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with transaction(self.conn):
            self.conn.execute(
                "INSERT INTO user_provider_keys (user_id, provider, ciphertext, last4, consent_version, consented_at, created_at, updated_at) "
                "VALUES (?, 'nvidia', ?, ?, ?, ?, ?, ?) ON CONFLICT (user_id) DO UPDATE SET ciphertext = excluded.ciphertext, "
                "last4 = excluded.last4, consent_version = excluded.consent_version, consented_at = excluded.consented_at, updated_at = excluded.updated_at",
                (self.user_id, ciphertext, last4, consent_version, now, now, now),
            )

    def describe(self) -> dict | None:
        row = self.conn.execute("SELECT provider, last4, consented_at FROM user_provider_keys WHERE user_id = ?", (self.user_id,)).fetchone()
        return {"provider": row[0], "last4": row[1], "consented_at": str(row[2]).replace(" ", "T") + "Z"} if row else None

    def ciphertext(self) -> str | None:
        row = self.conn.execute("SELECT ciphertext FROM user_provider_keys WHERE user_id = ?", (self.user_id,)).fetchone()
        return row[0] if row else None

    def delete(self) -> None:
        with transaction(self.conn):
            self.conn.execute("DELETE FROM user_provider_keys WHERE user_id = ?", (self.user_id,))
