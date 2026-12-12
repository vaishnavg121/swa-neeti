-- Run lifecycle diagnostics: event log for SSE replay, safe model-call manifest,
-- stage timeline and a typed failure description. Content-free (no prompts or outputs).
ALTER TABLE analysis_runs ADD COLUMN events_json TEXT;
ALTER TABLE analysis_runs ADD COLUMN diagnostics_json TEXT;
ALTER TABLE analysis_runs ADD COLUMN failure_detail TEXT;
ALTER TABLE cases ADD COLUMN summary TEXT;
