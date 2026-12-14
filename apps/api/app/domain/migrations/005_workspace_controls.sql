-- Case library controls and the per-run retrieval record shown in the workspace.
ALTER TABLE cases ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0;
ALTER TABLE cases ADD COLUMN archived INTEGER NOT NULL DEFAULT 0;
ALTER TABLE cases ADD COLUMN title_source TEXT NOT NULL DEFAULT 'intake';
ALTER TABLE analysis_runs ADD COLUMN retrieval_json TEXT;
