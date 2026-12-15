DROP TRIGGER audit_no_delete;

CREATE TRIGGER audit_no_delete
BEFORE DELETE ON audit
WHEN NOT (OLD.action = 'auth_refused' AND OLD.ts < unixepoch('now') - 90 * 86400)
BEGIN
    SELECT RAISE(ABORT, 'audit is append-only');
END;
