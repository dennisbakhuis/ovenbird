CREATE TABLE IF NOT EXISTS house_curve_candidate (
    id TEXT PRIMARY KEY CHECK (length(id) BETWEEN 1 AND 64),
    created_at REAL NOT NULL,
    params TEXT NOT NULL,
    bands TEXT NOT NULL,
    backtest TEXT NOT NULL,
    summary TEXT NOT NULL,
    credible INTEGER NOT NULL CHECK (credible IN (0, 1)),
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'superseded', 'rejected')),
    approved_at REAL,
    approved_by TEXT
);

CREATE INDEX IF NOT EXISTS house_curve_candidate_created ON house_curve_candidate (created_at);

CREATE TRIGGER IF NOT EXISTS house_curve_candidate_fixed
BEFORE UPDATE OF id, created_at, params, bands, backtest, summary, credible
ON house_curve_candidate
BEGIN
    SELECT RAISE(ABORT, 'a house curve candidate keeps its parameters');
END;

CREATE TRIGGER IF NOT EXISTS house_curve_candidate_status
BEFORE UPDATE OF status ON house_curve_candidate
WHEN NOT (
    OLD.status = NEW.status
    OR (OLD.status = 'pending' AND NEW.status IN ('approved', 'superseded', 'rejected'))
    OR (OLD.status = 'approved' AND NEW.status IN ('superseded', 'rejected'))
    OR (OLD.status = 'superseded' AND NEW.status = 'approved' AND OLD.approved_at IS NOT NULL)
)
BEGIN
    SELECT RAISE(ABORT, 'this house curve candidate status change is not allowed');
END;

CREATE TRIGGER IF NOT EXISTS house_curve_candidate_approval
BEFORE UPDATE OF approved_at, approved_by ON house_curve_candidate
WHEN NEW.status != 'approved'
    AND (NEW.approved_at IS NOT OLD.approved_at OR NEW.approved_by IS NOT OLD.approved_by)
BEGIN
    SELECT RAISE(ABORT, 'only an approval sets approved_at and approved_by');
END;

CREATE TRIGGER IF NOT EXISTS house_curve_candidate_no_delete
BEFORE DELETE ON house_curve_candidate
WHEN NOT (
    OLD.approved_at IS NULL
    AND OLD.status IN ('superseded', 'rejected')
    AND OLD.created_at < unixepoch('now') - 90 * 86400
)
BEGIN
    SELECT RAISE(ABORT, 'house curve candidates that were approved or are recent are kept');
END;
