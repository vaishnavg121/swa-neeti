-- A person's own NVIDIA key, encrypted by the application (SWANEETI_KEY_ENCRYPTION_SECRET).
-- last4 is the only part that can be read without that secret.
CREATE TABLE IF NOT EXISTS user_provider_keys (
    user_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL CHECK (provider = 'nvidia'),
    ciphertext TEXT NOT NULL,
    last4 TEXT NOT NULL,
    consent_version TEXT NOT NULL,
    consented_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
