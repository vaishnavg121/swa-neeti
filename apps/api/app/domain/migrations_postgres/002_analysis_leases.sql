-- Give the previous deployment time to drain. Old binaries omit the new
-- column, so their inserts during the rollout also receive a bounded lease.
ALTER TABLE analysis_runs ADD COLUMN lease_expires_at timestamptz
    DEFAULT (CURRENT_TIMESTAMP + interval '11 minutes');
ALTER TABLE analysis_runs ADD COLUMN usage_event_id uuid;
ALTER TABLE analysis_runs ADD COLUMN start_key text;
CREATE INDEX ix_runs_lease ON analysis_runs(lease_expires_at)
    WHERE status IN ('RUNNING', 'PENDING', 'PLANNED');
CREATE UNIQUE INDEX ix_runs_start ON analysis_runs(case_id, start_key) WHERE start_key IS NOT NULL;
