-- Production schema. Same tables as the local SQLite database, with owner ids, foreign keys
-- that cascade, and row level security.
--
-- Two roles use it:
--   * the connection's own role runs migrations and the few maintenance statements;
--   * swaneeti_api runs everything done for a signed-in person. It is subject to the policies
--     below, so a query that forgets to check ownership returns nothing.
-- The schema is not one Supabase publishes through its Data API, and no policy or grant is
-- given to its anon and authenticated roles.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'swaneeti_api') THEN
        CREATE ROLE swaneeti_api NOLOGIN NOBYPASSRLS;
    END IF;
    EXECUTE format('GRANT swaneeti_api TO %I', current_user);
END $$;

CREATE FUNCTION current_owner() RETURNS uuid LANGUAGE sql STABLE
    AS $$ SELECT NULLIF(current_setting('app.user_id', true), '')::uuid $$;

CREATE TABLE profiles (
    user_id uuid PRIMARY KEY,
    display_name text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE deleted_accounts (
    user_id uuid PRIMARY KEY,
    deleted_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cases (
    seq bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    case_id uuid PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
    title text,
    title_source text NOT NULL DEFAULT 'intake',
    summary text,
    lifecycle_status text NOT NULL,
    pinned integer NOT NULL DEFAULT 0,
    archived integer NOT NULL DEFAULT 0,
    case_revision integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);
CREATE INDEX ix_cases_owner ON cases(owner_id, updated_at DESC);

CREATE TABLE assertions (
    seq bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    assertion_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    source text NOT NULL,
    lifecycle text NOT NULL,
    provenance_json text NOT NULL,
    created_at timestamptz NOT NULL
);
CREATE INDEX ix_assertions_case ON assertions(case_id, seq);

CREATE TABLE propositions (
    proposition_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    kind text NOT NULL,
    text text NOT NULL,
    semantic_key text,
    support_state text NOT NULL,
    provenance_json text NOT NULL,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);
CREATE TABLE assertion_propositions (
    assertion_id uuid NOT NULL REFERENCES assertions(assertion_id) ON DELETE CASCADE,
    proposition_id uuid NOT NULL REFERENCES propositions(proposition_id) ON DELETE CASCADE,
    PRIMARY KEY (assertion_id, proposition_id)
);
CREATE TABLE facts (
    fact_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    semantic_key text
);
CREATE TABLE fact_versions (
    version_id uuid PRIMARY KEY,
    fact_id uuid NOT NULL REFERENCES facts(fact_id) ON DELETE CASCADE,
    proposition_id uuid NOT NULL REFERENCES propositions(proposition_id) ON DELETE CASCADE,
    status text NOT NULL,
    created_at timestamptz NOT NULL,
    superseded_by uuid
);
CREATE UNIQUE INDEX ux_fact_active_version ON fact_versions(fact_id) WHERE superseded_by IS NULL;

CREATE TABLE clarification_questions (
    question_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    semantic_key text NOT NULL,
    current_wording text NOT NULL,
    reason text NOT NULL,
    status text NOT NULL,
    resolution_ref_json text,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    UNIQUE (case_id, semantic_key)
);
CREATE TABLE clarification_answers (
    answer_id uuid PRIMARY KEY,
    question_id uuid NOT NULL REFERENCES clarification_questions(question_id) ON DELETE CASCADE,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    text text NOT NULL,
    disposition text NOT NULL,
    timestamp timestamptz NOT NULL
);
CREATE TABLE corrections (
    correction_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    target_fact_id uuid NOT NULL REFERENCES facts(fact_id) ON DELETE CASCADE,
    previous_version_id uuid NOT NULL REFERENCES fact_versions(version_id) ON DELETE CASCADE,
    proposed_proposition_id uuid NOT NULL REFERENCES propositions(proposition_id) ON DELETE CASCADE,
    provenance_json text NOT NULL,
    timestamp timestamptz NOT NULL
);
CREATE TABLE contradictions (
    contradiction_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    description text NOT NULL,
    status text NOT NULL
);
CREATE TABLE contradiction_propositions (
    contradiction_id uuid NOT NULL REFERENCES contradictions(contradiction_id) ON DELETE CASCADE,
    proposition_id uuid NOT NULL REFERENCES propositions(proposition_id) ON DELETE CASCADE,
    PRIMARY KEY (contradiction_id, proposition_id)
);
CREATE TABLE scenarios (
    scenario_id uuid PRIMARY KEY,
    base_case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    scenario_type text NOT NULL
);
CREATE TABLE scenario_assumptions (
    scenario_id uuid NOT NULL REFERENCES scenarios(scenario_id) ON DELETE CASCADE,
    proposition_id uuid NOT NULL REFERENCES propositions(proposition_id) ON DELETE CASCADE,
    PRIMARY KEY (scenario_id, proposition_id)
);

CREATE TABLE analysis_runs (
    seq bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    analysis_run_id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    input_case_revision integer NOT NULL,
    status text NOT NULL,
    provider text,
    model text,
    failure_type text,
    failure_detail text,
    research_status text,
    started_at timestamptz NOT NULL,
    completed_at timestamptz,
    result_snapshot text,
    overview_json text,
    events_json text,
    diagnostics_json text,
    retrieval_json text
);
CREATE INDEX ix_runs_case ON analysis_runs(case_id, seq DESC);
CREATE INDEX ix_runs_unfinished ON analysis_runs(status) WHERE status IN ('RUNNING', 'PENDING', 'PLANNED');

-- Documents, their extracted passages and the links made from them.
CREATE TABLE evidence_records (
    record_type text NOT NULL,
    record_id uuid NOT NULL,
    case_id uuid NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    payload text NOT NULL,
    PRIMARY KEY (record_type, record_id)
);
CREATE INDEX ix_evidence_case ON evidence_records(case_id, record_type);

CREATE TABLE idempotency_records (
    key text PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
    operation text NOT NULL,
    request_fingerprint text NOT NULL,
    response_status integer,
    response_payload text,
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz
);
CREATE TABLE usage_events (
    event_id uuid PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES profiles(user_id) ON DELETE CASCADE,
    kind text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_usage_owner ON usage_events(owner_id, kind, created_at);
CREATE INDEX ix_usage_kind ON usage_events(kind, created_at);

-- Row level security. Child rows are visible exactly when their case is.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['profiles','cases','assertions','propositions','assertion_propositions','facts','fact_versions',
        'clarification_questions','clarification_answers','corrections','contradictions','contradiction_propositions','scenarios',
        'scenario_assumptions','analysis_runs','evidence_records','idempotency_records','usage_events','deleted_accounts','schema_migrations']
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['cases','idempotency_records','usage_events']
    LOOP
        EXECUTE format('CREATE POLICY owner_only ON %I TO swaneeti_api USING (owner_id = current_owner()) WITH CHECK (owner_id = current_owner())', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['assertions','propositions','facts','clarification_questions','clarification_answers','corrections','contradictions','analysis_runs','evidence_records']
    LOOP
        EXECUTE format('CREATE POLICY case_owner ON %I TO swaneeti_api USING (EXISTS (SELECT 1 FROM cases c WHERE c.case_id = %I.case_id)) WITH CHECK (EXISTS (SELECT 1 FROM cases c WHERE c.case_id = %I.case_id))', t, t, t);
    END LOOP;
END $$;
CREATE POLICY own_profile ON profiles TO swaneeti_api USING (user_id = current_owner()) WITH CHECK (user_id = current_owner());
CREATE POLICY own_marker ON deleted_accounts FOR SELECT TO swaneeti_api USING (user_id = current_owner());
CREATE POLICY case_owner ON scenarios TO swaneeti_api USING (EXISTS (SELECT 1 FROM cases c WHERE c.case_id = base_case_id)) WITH CHECK (EXISTS (SELECT 1 FROM cases c WHERE c.case_id = base_case_id));
CREATE POLICY case_owner ON fact_versions TO swaneeti_api USING (EXISTS (SELECT 1 FROM facts f WHERE f.fact_id = fact_versions.fact_id)) WITH CHECK (EXISTS (SELECT 1 FROM facts f WHERE f.fact_id = fact_versions.fact_id));
CREATE POLICY case_owner ON assertion_propositions TO swaneeti_api USING (EXISTS (SELECT 1 FROM assertions a WHERE a.assertion_id = assertion_propositions.assertion_id)) WITH CHECK (EXISTS (SELECT 1 FROM assertions a WHERE a.assertion_id = assertion_propositions.assertion_id));
CREATE POLICY case_owner ON contradiction_propositions TO swaneeti_api USING (EXISTS (SELECT 1 FROM contradictions x WHERE x.contradiction_id = contradiction_propositions.contradiction_id)) WITH CHECK (EXISTS (SELECT 1 FROM contradictions x WHERE x.contradiction_id = contradiction_propositions.contradiction_id));
CREATE POLICY case_owner ON scenario_assumptions TO swaneeti_api USING (EXISTS (SELECT 1 FROM scenarios s WHERE s.scenario_id = scenario_assumptions.scenario_id)) WITH CHECK (EXISTS (SELECT 1 FROM scenarios s WHERE s.scenario_id = scenario_assumptions.scenario_id));

GRANT USAGE ON SCHEMA swaneeti TO swaneeti_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA swaneeti TO swaneeti_api;
REVOKE ALL ON deleted_accounts, schema_migrations FROM swaneeti_api;
GRANT SELECT ON deleted_accounts TO swaneeti_api;
