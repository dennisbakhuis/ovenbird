"""House-curve candidates in ``config.db`` (table ``house_curve_candidate``).

The table is created by :data:`SCHEMA` (``schema.sql`` next to this module) when the
store is opened, in one transaction, with ``IF NOT EXISTS`` throughout. It is on purpose
**not** a numbered migration of :mod:`ovenbird.configstore.migrations`: a numbered one
raises ``PRAGMA user_version`` to 5, and every older image refuses a ``config.db``
newer than it knows (:class:`~ovenbird.history.schema.SchemaTooNewError`), so going back
to 0.10.1 would stop the service. An extra table at ``user_version`` 4 is ignored by
0.10.1 and found again by a newer image.

Rules the triggers enforce:

- the parameters, bands, backtest and summary of a row never change;
- status moves ``pending`` to ``approved``, ``superseded`` or ``rejected``; ``approved``
  to ``superseded`` (a newer approval) or ``rejected`` (rolled back); ``superseded`` back
  to ``approved`` only for a row approved before (a rollback restores it);
- ``approved_at`` / ``approved_by`` change only with an approval;
- a row is deleted only when it was never approved, is ``superseded`` or ``rejected`` and
  is older than 90 days (:meth:`CandidateStore.prune`).
"""

from __future__ import annotations

import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import resources
from typing import Any, Final, Literal

from ovenbird.configstore import ConfigStore

type Status = Literal["pending", "approved", "superseded", "rejected"]

SCHEMA: Final = resources.files("ovenbird.housecurve").joinpath("schema.sql").read_text("utf-8")
COLUMNS: Final = (
    "id, created_at, params, bands, backtest, summary, credible, status, approved_at, approved_by"
)
PRUNE_AFTER_S: Final = 90 * 86400.0
COMPACT: Final = (",", ":")


class CandidateConflictError(Exception):
    """A status change found the row in another state than expected (compare-and-set)."""


@dataclass(frozen=True, slots=True)
class CandidateRow:
    """One stored candidate.

    Parameters
    ----------
    id
        ``hc-<UTC time>-<random>``.
    created_at
        When the learner made it (service clock, unix seconds).
    params
        The parameters (contract names without the setting prefix), ``priors`` and
        ``sources``.
    bands
        ``{h, g, sun, c_cycle}``: ``[low, high]`` each, or ``None``.
    backtest
        ``[{date, asked_c, held_c, error_k}]`` of the last seven days.
    summary
        ``days_used``, ``span_k``, ``band_at_minus10_k``, ``reasons`` and more.
    credible
        Whether it passes the candidate rules (only then can it be approved).
    status
        ``pending``, ``approved``, ``superseded`` or ``rejected``.
    approved_at, approved_by
        The last approval (``None`` before one).
    """

    id: str
    created_at: float
    params: dict[str, Any]
    bands: dict[str, Any]
    backtest: list[dict[str, Any]]
    summary: dict[str, Any]
    credible: bool
    status: Status = "pending"
    approved_at: float | None = None
    approved_by: str | None = None

    @classmethod
    def from_row(cls, row: tuple[Any, ...]) -> CandidateRow:
        """Build a candidate from a row in :data:`COLUMNS` order."""
        ident, created, params, bands, backtest, summary, credible, status, at, by = row
        return cls(
            id=str(ident),
            created_at=float(created),
            params=json.loads(params),
            bands=json.loads(bands),
            backtest=json.loads(backtest),
            summary=json.loads(summary),
            credible=bool(credible),
            status=status,
            approved_at=None if at is None else float(at),
            approved_by=None if by is None else str(by),
        )


def new_id(now_ts: float) -> str:
    """Return a fresh candidate id for unix time ``now_ts``."""
    stamp = datetime.fromtimestamp(now_ts, UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"hc-{stamp}-{secrets.token_hex(3)}"


def _text(value: Any) -> str:
    """Return the compact JSON text of a stored value."""
    return json.dumps(value, sort_keys=True, separators=COMPACT, allow_nan=False)


def ensure_schema(conn: sqlite3.Connection, script: str = SCHEMA) -> None:
    """Create the candidate table and its triggers when missing, all in one transaction.

    Parameters
    ----------
    conn
        Connection in autocommit mode.
    script
        The schema (tests pass a broken one to prove a failure leaves nothing).

    Raises
    ------
    sqlite3.Error
        When the script fails (rolled back first).
    """
    try:
        conn.executescript(f"BEGIN;\n{script}\nCOMMIT;")
    except sqlite3.Error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


class CandidateStore:
    """Reads and writes the candidates through the configuration store's connection.

    Parameters
    ----------
    store
        The open configuration store; the table is created on construction.
    """

    def __init__(self, store: ConfigStore) -> None:
        self.store = store
        with store.locked() as conn:
            ensure_schema(conn)

    def _select(self, where: str, params: tuple[Any, ...] = ()) -> list[CandidateRow]:
        """Return the rows matching ``where`` (a fixed SQL condition with ``?`` marks)."""
        query = f"SELECT {COLUMNS} FROM house_curve_candidate WHERE {where}"  # noqa: S608
        with self.store.locked() as conn:
            rows = conn.execute(query, params).fetchall()
        return [CandidateRow.from_row(row) for row in rows]

    def get(self, candidate_id: str) -> CandidateRow | None:
        """Return the candidate ``candidate_id``, if stored."""
        found = self._select("id = ?", (candidate_id,))
        return found[0] if found else None

    def latest(self) -> CandidateRow | None:
        """Return the newest candidate of any status."""
        found = self._select("1 ORDER BY created_at DESC, rowid DESC LIMIT 1")
        return found[0] if found else None

    def pending(self) -> CandidateRow | None:
        """Return the pending candidate (there is at most one)."""
        found = self._select("status = 'pending' ORDER BY created_at DESC LIMIT 1")
        return found[0] if found else None

    def approved(self) -> CandidateRow | None:
        """Return the approved candidate (there is at most one)."""
        found = self._select("status = 'approved' ORDER BY approved_at DESC LIMIT 1")
        return found[0] if found else None

    def previous(self) -> CandidateRow | None:
        """Return the newest superseded candidate that was approved before (rollback target)."""
        found = self._select(
            "status = 'superseded' AND approved_at IS NOT NULL "
            "ORDER BY approved_at DESC, rowid DESC LIMIT 1"
        )
        return found[0] if found else None

    def insert(self, row: CandidateRow) -> CandidateRow:
        """Store a new pending candidate; the pending one before it is superseded.

        Parameters
        ----------
        row
            The candidate (its status is stored as ``pending``).

        Returns
        -------
        CandidateRow
            The stored row.
        """
        with self.store.locked() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(
                    "UPDATE house_curve_candidate SET status = 'superseded' "
                    "WHERE status = 'pending'"
                )
                conn.execute(
                    f"INSERT INTO house_curve_candidate ({COLUMNS}) "  # noqa: S608
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', NULL, NULL)",
                    (
                        row.id,
                        row.created_at,
                        _text(row.params),
                        _text(row.bands),
                        _text(row.backtest),
                        _text(row.summary),
                        int(row.credible),
                    ),
                )
                conn.execute("COMMIT")
            except sqlite3.Error:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        stored = self.get(row.id)
        if stored is None:
            raise CandidateConflictError(row.id)
        return stored

    def _move(
        self, moves: list[tuple[str, Status, Status]], approval: tuple[str, float, str] | None
    ) -> None:
        """Apply status moves (id, from, to) and an approval stamp in one transaction.

        Parameters
        ----------
        moves
            Each row must still be in its ``from`` status (compare-and-set).
        approval
            ``(id, at, by)`` stamped on the row that becomes approved.

        Raises
        ------
        CandidateConflictError
            When a row was not in its expected status (nothing is changed).
        """
        with self.store.locked() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                for ident, before, after in moves:
                    cursor = conn.execute(
                        "UPDATE house_curve_candidate SET status = ? WHERE id = ? AND status = ?",
                        (after, ident, before),
                    )
                    if cursor.rowcount != 1:
                        raise CandidateConflictError(ident)
                if approval is not None:
                    conn.execute(
                        "UPDATE house_curve_candidate SET approved_at = ?, approved_by = ? "
                        "WHERE id = ? AND status = 'approved'",
                        (approval[1], approval[2], approval[0]),
                    )
                conn.execute("COMMIT")
            except sqlite3.Error, CandidateConflictError:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def approve(self, candidate_id: str, at: float, by: str) -> None:
        """Approve a pending candidate; the approved one before it is superseded.

        Parameters
        ----------
        candidate_id
            Must still be pending.
        at, by
            When and by whom.

        Raises
        ------
        CandidateConflictError
            When it is no longer pending.
        """
        current = self.approved()
        moves: list[tuple[str, Status, Status]] = []
        if current is not None:
            moves.append((current.id, "approved", "superseded"))
        moves.append((candidate_id, "pending", "approved"))
        self._move(moves, (candidate_id, at, by))

    def roll_back(self, current_id: str, previous_id: str, at: float, by: str) -> None:
        """Reject the approved candidate and approve the previous one again.

        Parameters
        ----------
        current_id
            The approved candidate (becomes ``rejected``).
        previous_id
            The superseded candidate approved before it (becomes ``approved``).
        at, by
            When and by whom.

        Raises
        ------
        CandidateConflictError
            When either is no longer in the expected status.
        """
        self._move(
            [(current_id, "approved", "rejected"), (previous_id, "superseded", "approved")],
            (previous_id, at, by),
        )

    def prune(self, now_ts: float) -> int:
        """Delete never-approved superseded or rejected candidates older than 90 days.

        Parameters
        ----------
        now_ts
            Service-clock time.

        Returns
        -------
        int
            Rows deleted.
        """
        with self.store.locked() as conn:
            cursor = conn.execute(
                "DELETE FROM house_curve_candidate WHERE approved_at IS NULL "
                "AND status IN ('superseded', 'rejected') AND created_at < ? "
                "AND created_at < unixepoch('now') - ?",
                (now_ts - PRUNE_AFTER_S, PRUNE_AFTER_S),
            )
            return cursor.rowcount
