-- A person's own NVIDIA key, encrypted by the application (SWANEETI_KEY_ENCRYPTION_SECRET).
-- last4 is the only part that can be read without that secret.
CREATE TABLE user_provider_keys (
    user_id uuid PRIMARY KEY REFERENCES profiles(user_id) ON DELETE CASCADE,
    provider text NOT NULL CHECK (provider = 'nvidia'),
    ciphertext text NOT NULL,
    last4 text NOT NULL,
    consent_version text NOT NULL,
    consented_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL
);
ALTER TABLE user_provider_keys ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_key ON user_provider_keys TO swaneeti_api USING (user_id = current_owner()) WITH CHECK (user_id = current_owner());
GRANT SELECT, INSERT, UPDATE, DELETE ON user_provider_keys TO swaneeti_api;
