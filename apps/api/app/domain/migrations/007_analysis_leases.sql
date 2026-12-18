ALTER TABLE analysis_runs ADD COLUMN lease_expires_at TIMESTAMP;
ALTER TABLE analysis_runs ADD COLUMN usage_event_id TEXT;
ALTER TABLE analysis_runs ADD COLUMN start_key TEXT;
CREATE INDEX ix_runs_lease ON analysis_runs(lease_expires_at)
    WHERE status IN ('RUNNING', 'PENDING', 'PLANNED');
CREATE UNIQUE INDEX ix_runs_start ON analysis_runs(case_id, start_key) WHERE start_key IS NOT NULL;
