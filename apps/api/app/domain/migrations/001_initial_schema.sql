CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    title TEXT,
    lifecycle_status TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    case_revision INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS assertions (
    assertion_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    source TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS propositions (
    proposition_id TEXT PRIMARY KEY,
    case_id TEXT REFERENCES cases(case_id),
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    semantic_key TEXT,
    support_state TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS assertion_propositions (
    assertion_id TEXT NOT NULL REFERENCES assertions(assertion_id),
    proposition_id TEXT NOT NULL REFERENCES propositions(proposition_id),
    PRIMARY KEY(assertion_id, proposition_id)
);

CREATE TABLE IF NOT EXISTS facts (
    fact_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    semantic_key TEXT
);

CREATE TABLE IF NOT EXISTS fact_versions (
    version_id TEXT PRIMARY KEY,
    fact_id TEXT NOT NULL REFERENCES facts(fact_id),
    proposition_id TEXT NOT NULL REFERENCES propositions(proposition_id),
    status TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    superseded_by TEXT
);
-- Ensure only one active version per fact
CREATE UNIQUE INDEX IF NOT EXISTS ux_fact_active_version 
ON fact_versions(fact_id) 
WHERE superseded_by IS NULL;

CREATE TABLE IF NOT EXISTS clarification_questions (
    question_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    semantic_key TEXT NOT NULL,
    current_wording TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL,
    resolution_ref_json TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_clarification_semantic_key 
ON clarification_questions(case_id, semantic_key);

CREATE TABLE IF NOT EXISTS clarification_answers (
    answer_id TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES clarification_questions(question_id),
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    text TEXT NOT NULL,
    disposition TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS corrections (
    correction_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    target_fact_id TEXT NOT NULL REFERENCES facts(fact_id),
    previous_version_id TEXT NOT NULL REFERENCES fact_versions(version_id),
    proposed_proposition_id TEXT NOT NULL REFERENCES propositions(proposition_id),
    provenance_json TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS contradictions (
    contradiction_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    description TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contradiction_propositions (
    contradiction_id TEXT NOT NULL REFERENCES contradictions(contradiction_id),
    proposition_id TEXT NOT NULL REFERENCES propositions(proposition_id),
    PRIMARY KEY(contradiction_id, proposition_id)
);

CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id TEXT PRIMARY KEY,
    base_case_id TEXT NOT NULL REFERENCES cases(case_id),
    scenario_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scenario_assumptions (
    scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
    proposition_id TEXT NOT NULL REFERENCES propositions(proposition_id),
    PRIMARY KEY(scenario_id, proposition_id)
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    analysis_run_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    input_case_revision INTEGER NOT NULL,
    status TEXT NOT NULL,
    provider TEXT,
    model TEXT,
    failure_type TEXT,
    research_status TEXT,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);
