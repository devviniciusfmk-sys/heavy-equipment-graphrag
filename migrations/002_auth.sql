-- Bearer tokens. Store only the SHA-256 hex of the token. Never store the raw token.
-- technician may read public and dealer sections. reviewer may also read internal.

CREATE TABLE api_tokens (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  token_hash text NOT NULL UNIQUE,
  role text NOT NULL CHECK (role IN ('technician', 'reviewer')),
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  CHECK (token_hash ~ '^[0-9a-f]{64}$')
);

COMMENT ON COLUMN api_tokens.token_hash IS
  'Lowercase SHA-256 hex of the bearer token. The raw token is never stored.';
