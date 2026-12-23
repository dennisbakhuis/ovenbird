CREATE TABLE api_key (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 64),
    role TEXT NOT NULL CHECK (role IN ('read', 'operate')),
    purpose TEXT NOT NULL CHECK (purpose IN ('api', 'mcp')),
    hash TEXT NOT NULL UNIQUE CHECK (length(hash) = 64),
    prefix TEXT NOT NULL,
    created_at REAL NOT NULL,
    created_by TEXT NOT NULL,
    expires_at REAL,
    last_used_at REAL,
    last_used_from TEXT,
    revoked_at REAL,
    revoked_by TEXT
);

CREATE UNIQUE INDEX api_key_active_name ON api_key (name COLLATE NOCASE)
WHERE revoked_at IS NULL;

CREATE TRIGGER api_key_identity_fixed
BEFORE UPDATE OF id, name, role, purpose, hash, prefix, created_at, created_by, expires_at
ON api_key
BEGIN
    SELECT RAISE(ABORT, 'an api_key keeps its identity');
END;

CREATE TRIGGER api_key_stays_revoked
BEFORE UPDATE OF revoked_at, revoked_by ON api_key
WHEN OLD.revoked_at IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'a revoked api_key stays revoked');
END;

CREATE TRIGGER api_key_no_delete
BEFORE DELETE ON api_key
BEGIN
    SELECT RAISE(ABORT, 'api_key rows are kept');
END;

ALTER TABLE audit ADD COLUMN principal TEXT;

CREATE INDEX audit_principal_ts ON audit (principal, ts) WHERE principal IS NOT NULL;
