-- Accounts: every case belongs to one person. Cases made before accounts belong to the
-- single local user of this installation ('local').
ALTER TABLE cases ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'local';
CREATE INDEX IF NOT EXISTS ix_cases_owner ON cases(owner_id, updated_at);

-- Counts shown in the case library, so listing cases does not read every full result.
ALTER TABLE analysis_runs ADD COLUMN overview_json TEXT;

ALTER TABLE idempotency_records ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'local';

CREATE TABLE IF NOT EXISTS profiles (
    user_id TEXT PRIMARY KEY,
    display_name TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- Ids only. An access token outlives a deleted account by up to an hour; this stops it
-- from creating new data in that time.
CREATE TABLE IF NOT EXISTS deleted_accounts (
    user_id TEXT PRIMARY KEY,
    deleted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS usage_events (
    event_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_usage_owner ON usage_events(owner_id, kind, created_at);
