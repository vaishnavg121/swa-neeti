CREATE TABLE IF NOT EXISTS case_documents (
    document_id uuid PRIMARY KEY,
    case_id uuid NOT NULL,
    current_version_id uuid,
    display_name text NOT NULL,
    original_filename text NOT NULL,
    media_type text NOT NULL,
    size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
    sha256 text NOT NULL,
    uploaded_at timestamptz NOT NULL,
    extraction_status text NOT NULL,
    inspection_status text NOT NULL,
    page_count integer,
    warnings jsonb NOT NULL DEFAULT '[]'::jsonb,
    UNIQUE(case_id, sha256)
);

CREATE TABLE IF NOT EXISTS case_document_versions (
    version_id uuid PRIMARY KEY,
    document_id uuid NOT NULL REFERENCES case_documents(document_id) ON DELETE CASCADE,
    case_id uuid NOT NULL,
    version_number integer NOT NULL,
    sha256 text NOT NULL,
    size_bytes bigint NOT NULL,
    media_type text NOT NULL,
    uploaded_at timestamptz NOT NULL,
    extraction_status text NOT NULL,
    inspection_status text NOT NULL,
    page_count integer,
    UNIQUE(document_id, version_number)
);

ALTER TABLE case_documents DROP CONSTRAINT IF EXISTS case_documents_current_version_fk;
ALTER TABLE case_documents ADD CONSTRAINT case_documents_current_version_fk FOREIGN KEY (current_version_id) REFERENCES case_document_versions(version_id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS evidence_chunks (
    chunk_id uuid PRIMARY KEY,
    case_id uuid NOT NULL,
    document_id uuid NOT NULL REFERENCES case_documents(document_id) ON DELETE CASCADE,
    version_id uuid NOT NULL REFERENCES case_document_versions(version_id) ON DELETE CASCADE,
    sequence integer NOT NULL,
    page_start integer,
    page_end integer,
    line_start integer,
    line_end integer,
    exact_text text NOT NULL,
    normalized_text text NOT NULL,
    content_hash text NOT NULL,
    evidence_type text NOT NULL,
    UNIQUE(version_id, sequence)
);

CREATE TABLE IF NOT EXISTS evidence_chunk_embeddings (
    chunk_id uuid NOT NULL REFERENCES evidence_chunks(chunk_id) ON DELETE CASCADE,
    profile_id text NOT NULL REFERENCES embedding_spaces(profile_id),
    embedding vector NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(chunk_id, profile_id)
);

CREATE TABLE IF NOT EXISTS candidate_document_facts (
    fact_id uuid PRIMARY KEY,
    case_id uuid NOT NULL,
    document_id uuid NOT NULL REFERENCES case_documents(document_id) ON DELETE CASCADE,
    statement text NOT NULL,
    fact_type text NOT NULL,
    confidence real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    status text NOT NULL,
    warnings jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate_fact_chunks (
    fact_id uuid NOT NULL REFERENCES candidate_document_facts(fact_id) ON DELETE CASCADE,
    chunk_id uuid NOT NULL REFERENCES evidence_chunks(chunk_id) ON DELETE CASCADE,
    PRIMARY KEY(fact_id, chunk_id)
);

CREATE TABLE IF NOT EXISTS fact_evidence_links (
    link_id uuid PRIMARY KEY,
    case_id uuid NOT NULL,
    fact_id uuid NOT NULL,
    relation text NOT NULL,
    confidence real NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    explanation text,
    created_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_evidence_link_chunks (
    link_id uuid NOT NULL REFERENCES fact_evidence_links(link_id) ON DELETE CASCADE,
    chunk_id uuid NOT NULL REFERENCES evidence_chunks(chunk_id) ON DELETE CASCADE,
    PRIMARY KEY(link_id, chunk_id)
);

CREATE INDEX IF NOT EXISTS ix_case_documents_case ON case_documents(case_id, uploaded_at DESC);
CREATE INDEX IF NOT EXISTS ix_evidence_chunks_case_document ON evidence_chunks(case_id, document_id, sequence);
CREATE INDEX IF NOT EXISTS ix_candidate_document_facts_case ON candidate_document_facts(case_id, document_id);
CREATE INDEX IF NOT EXISTS ix_fact_evidence_links_case_fact ON fact_evidence_links(case_id, fact_id);
