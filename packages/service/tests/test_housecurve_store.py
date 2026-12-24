"""The house-curve candidate table: creation, status rules, history and the older image."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from ovenbird.config import Settings
from ovenbird.configstore.store import MIGRATIONS_PACKAGE, ConfigStore
from ovenbird.history.schema import SchemaTooNewError, bundled_migrations, connect, migrate
from ovenbird.housecurve.store import (
    SCHEMA,
    CandidateConflictError,
    CandidateRow,
    CandidateStore,
    ensure_schema,
    new_id,
)

DAY = 86400.0


@pytest.fixture
def config_store(make_settings: Callable[..., Settings]) -> Iterator[ConfigStore]:
    """An open configuration store in a fresh data directory."""
    store, _ = ConfigStore.open(make_settings().data_dir)
    try:
        yield store
    finally:
        store.close()


def row(ident: str, created_at: float, *, credible: bool = True) -> CandidateRow:
    """Return a candidate with fixed parameters."""
    return CandidateRow(
        id=ident,
        created_at=created_at,
        params={"h_w_per_k": 300.0, "priors": [], "sources": {}},
        bands={"h": [280.0, 320.0]},
        backtest=[],
        summary={"days_used": 30, "reasons": []},
        credible=credible,
    )


def tables(conn: sqlite3.Connection) -> set[str]:
    """Return the table and trigger names."""
    return {
        str(name)
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'trigger')"
        )
    }


def test_the_table_is_created_once_and_keeps_the_schema_version(
    config_store: ConfigStore,
) -> None:
    """The table is made idempotently next to the migrations; ``user_version`` stays 4."""
    CandidateStore(config_store)
    CandidateStore(config_store)
    with config_store.locked() as conn:
        assert "house_curve_candidate" in tables(conn)
        assert "house_curve_candidate_no_delete" in tables(conn)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 4


def test_a_failing_schema_leaves_nothing(config_store: ConfigStore) -> None:
    """A schema that fails half way is rolled back as a whole."""
    broken = SCHEMA + "\nCREATE TABLE broken (;"
    with config_store.locked() as conn:
        with pytest.raises(sqlite3.Error):
            ensure_schema(conn, broken)
        assert not conn.in_transaction
        assert "house_curve_candidate" not in tables(conn)


def test_an_older_image_opens_the_store_with_the_table(
    make_settings: Callable[..., Settings],
) -> None:
    """0.10.1 (migrations 1 to 4) opens a store that holds the candidate table."""
    data_dir = make_settings().data_dir
    store, _ = ConfigStore.open(data_dir)
    CandidateStore(store).insert(row("hc-a", time.time()))
    store.close()
    conn = connect(data_dir / "config.db", shared=True)
    try:
        migrate(conn, bundled_migrations(MIGRATIONS_PACKAGE)[:4], label="config.db")
        assert conn.execute("SELECT count(*) FROM house_curve_candidate").fetchone()[0] == 1
    finally:
        conn.close()


def test_a_numbered_migration_would_brick_the_older_image(
    make_settings: Callable[..., Settings],
) -> None:
    """Why the table is not migration 0005: a store at version 5 stops 0.10.1 from starting."""
    data_dir = make_settings().data_dir
    store, _ = ConfigStore.open(data_dir)
    store.close()
    conn = connect(data_dir / "config.db", shared=True)
    conn.execute("PRAGMA user_version = 5")
    try:
        with pytest.raises(SchemaTooNewError):
            migrate(conn, bundled_migrations(MIGRATIONS_PACKAGE)[:4], label="config.db")
    finally:
        conn.close()


def test_a_new_candidate_supersedes_the_pending_one(config_store: ConfigStore) -> None:
    """There is at most one pending candidate: the newest."""
    store = CandidateStore(config_store)
    now = time.time()
    store.insert(row("hc-1", now - 10))
    store.insert(row("hc-2", now))
    pending = store.pending()
    assert pending is not None
    assert pending.id == "hc-2"
    first = store.get("hc-1")
    assert first is not None
    assert first.status == "superseded"
    latest = store.latest()
    assert latest is not None
    assert latest.id == "hc-2"


def test_approve_and_roll_back_move_the_statuses(config_store: ConfigStore) -> None:
    """Approve supersedes the approved one; a rollback rejects it and approves the one before."""
    store = CandidateStore(config_store)
    now = time.time()
    store.insert(row("hc-1", now - 20))
    store.approve("hc-1", now - 15, "admin")
    store.insert(row("hc-2", now - 10))
    store.approve("hc-2", now - 5, "admin")
    previous = store.previous()
    assert previous is not None
    assert previous.id == "hc-1"
    store.roll_back("hc-2", "hc-1", now, "admin")
    approved = store.approved()
    assert approved is not None
    assert approved.id == "hc-1"
    assert approved.approved_at == now
    second = store.get("hc-2")
    assert second is not None
    assert second.status == "rejected"


def test_approve_is_compare_and_set(config_store: ConfigStore) -> None:
    """An approval of a candidate that is no longer pending changes nothing."""
    store = CandidateStore(config_store)
    now = time.time()
    store.insert(row("hc-1", now - 10))
    store.insert(row("hc-2", now))
    with pytest.raises(CandidateConflictError):
        store.approve("hc-1", now, "admin")
    assert store.approved() is None
    pending = store.pending()
    assert pending is not None
    assert pending.id == "hc-2"


def test_the_stored_parameters_are_immutable(config_store: ConfigStore) -> None:
    """A candidate's parameters cannot be changed after it was stored."""
    store = CandidateStore(config_store)
    store.insert(row("hc-1", time.time()))
    with config_store.locked() as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE house_curve_candidate SET params = '{}' WHERE id = 'hc-1'")


def test_a_status_cannot_skip_its_rules(config_store: ConfigStore) -> None:
    """A rejected candidate cannot be approved again; an approval stamp needs ``approved``."""
    store = CandidateStore(config_store)
    store.insert(row("hc-1", time.time()))
    with config_store.locked() as conn:
        conn.execute("UPDATE house_curve_candidate SET status = 'rejected' WHERE id = 'hc-1'")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE house_curve_candidate SET status = 'approved' WHERE id = 'hc-1'")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE house_curve_candidate SET approved_by = 'x' WHERE id = 'hc-1'")


def test_approved_history_is_never_deleted(config_store: ConfigStore) -> None:
    """Pruning removes old never-approved candidates only; approved ones resist a delete."""
    store = CandidateStore(config_store)
    now = time.time()
    store.insert(row("hc-old", now - 200 * DAY))
    store.approve("hc-old", now - 199 * DAY, "admin")
    store.insert(row("hc-stale", now - 150 * DAY))
    store.insert(row("hc-new", now - 1 * DAY))
    assert store.prune(now) == 1
    assert store.get("hc-stale") is None
    assert store.get("hc-old") is not None
    with config_store.locked() as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM house_curve_candidate WHERE id = 'hc-old'")


def test_ids_are_unique_and_sortable() -> None:
    """Ids carry the UTC time and a random tail."""
    first, second = new_id(0.0), new_id(0.0)
    assert first.startswith("hc-19700101T000000Z-")
    assert first != second


def test_the_schema_file_ships_with_the_package(tmp_path: Path) -> None:
    """The schema is read from the installed package and creates the table in a new file."""
    conn = sqlite3.connect(tmp_path / "x.db", isolation_level=None)
    try:
        ensure_schema(conn)
        assert "house_curve_candidate" in tables(conn)
    finally:
        conn.close()
