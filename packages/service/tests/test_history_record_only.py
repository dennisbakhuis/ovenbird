"""Record-only signals in history: no 1 min rollups, 1 min values rebuilt from raw samples."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from ovenbird.history import HistoryDatabase, Sample, SampleKind, open_history, query_series
from ovenbird.history.database import HEAT_SIGNAL, minute_rollups, rollup_steps
from ovenbird.history.export import data_range, resolve_signals, series_chunks
from ovenbird.history.query import HistoryQueryError
from ovenbird.history.schema import bundled_migrations, connect, migrate, user_version
from ovenbird.insight import daily
from ovenbird_core import CONTROL_SIGNALS
from ovenbird_core.derived import GRID_SURPLUS_SIGNAL

T0 = 1_800_000_000.0
FAN = "main/Fan1_Motor_Speed"
WIRE = "1wire/28ff641e93acb036"
UPTIME = "heishamon/uptime_s"
OUTLET = "main/Main_Outlet_Temp"
SCHEDULE = "main/Main_Schedule_State"
HOLD = 330.0


def number(signal: str, ts: float, value: float) -> Sample:
    """Build a numeric sample held for at most :data:`HOLD` seconds."""
    return Sample(signal, None, SampleKind.NUMBER, ts, value, HOLD)


@pytest.fixture
def path(tmp_path: Path) -> Path:
    """Return a history with 10 min of 30 s readings of record-only and control signals.

    ``FAN`` is 10 at ``T0`` and 20 from ``T0 + 30`` on; the others are constant.
    """
    target = tmp_path / "history.db"
    db = HistoryDatabase(open_history(target))
    samples = []
    for i in range(21):
        ts = T0 + 30 * i
        samples += [
            number(FAN, ts, 10.0 if i == 0 else 20.0),
            number(WIRE, ts, 19.5),
            number(UPTIME, ts, 1000.0 + ts - T0),
            number(OUTLET, ts, 30.0),
            Sample(SCHEDULE, None, SampleKind.ENUM, ts, 0.0 if i < 5 else 1.0, HOLD),
        ]
    db.write_batch(samples)
    db.close()
    return target


def steps(path: Path, signal: str) -> set[int]:
    """Return the rollup steps stored for ``signal``."""
    with sqlite3.connect(path) as conn:
        rows = conn.execute(
            "SELECT DISTINCT step FROM rollup JOIN signal ON signal.id = signal_id WHERE name = ?",
            (signal,),
        ).fetchall()
    return {int(row[0]) for row in rows}


def test_record_only_signals_have_no_minute_rollups(path: Path) -> None:
    """Record-only HeishaMon signals and the stats get 15 min and 1 h rollups only."""
    for signal in (FAN, WIRE, UPTIME, SCHEDULE):
        assert steps(path, signal) == {900, 3600}, signal
    assert steps(path, OUTLET) == {60, 900, 3600}


def test_the_rule_by_signal() -> None:
    """Every control signal, derived value and plain input keeps its 1 min rollups."""
    assert all(minute_rollups(signal) for signal in CONTROL_SIGNALS)
    for signal in (HEAT_SIGNAL, GRID_SURPLUS_SIGNAL, "ha/sensor.room", "mqtt/garden/temp"):
        assert minute_rollups(signal)
        assert rollup_steps(signal) == (60, 900, 3600)
    for signal in (FAN, WIRE, UPTIME, "extra/Heat_Power_Consumption_Extra", "s0/Watt/1"):
        assert not minute_rollups(signal)
        assert rollup_steps(signal) == (900, 3600)


def test_daily_figures_read_only_signals_with_minute_rollups() -> None:
    """``insight/daily`` and the ``daily`` table never depend on a record-only signal."""
    used = {
        daily.ELECTRIC,
        daily.HEAT,
        daily.DHW_ELECTRIC,
        daily.DHW_HEAT,
        daily.COMPRESSOR,
        daily.DEFROST,
        daily.VALVE,
        daily.OUTSIDE,
        daily.SETPOINT,
        daily.INLET,
        daily.OUTLET,
        daily.FLOW,
        HEAT_SIGNAL,
    }
    assert all(minute_rollups(signal) for signal in used)


def test_minute_query_of_a_record_only_signal_comes_from_raw(path: Path) -> None:
    """A 1 min series of a record-only signal is rebuilt from its raw changes."""
    series = query_series(path, [FAN, SCHEDULE, OUTLET], T0, T0 + 1800, 60)
    fan = dict(series[FAN].points)
    assert fan[T0] == pytest.approx(15.0)
    assert fan[T0 + 60] == 20.0
    assert fan[T0 + 840] == 20.0
    assert fan[T0 + 900] is None
    schedule = dict(series[SCHEDULE].points)
    assert schedule[T0 + 60] == 0.0
    assert schedule[T0 + 120] == 1.0
    outlet = dict(series[OUTLET].points)
    assert outlet[T0 + 600] == 30.0
    assert outlet[T0 + 660] is None


def test_minute_query_of_a_record_only_signal_refuses_too_many_raw_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 1 min series rebuilt from more raw samples than the point cap is refused."""
    target = tmp_path / "history.db"
    db = HistoryDatabase(open_history(target))
    db.write_batch([number(FAN, T0 + 30 * i, float(i)) for i in range(20)])
    db.close()
    monkeypatch.setattr("ovenbird.history.query.MAX_TOTAL_POINTS", 10)
    with pytest.raises(HistoryQueryError, match="too many raw samples"):
        query_series(target, [FAN], T0, T0 + 600, 60)
    monkeypatch.setattr("ovenbird.history.query.MAX_TOTAL_POINTS", 20)
    assert dict(query_series(target, [FAN], T0, T0 + 600, 60)[FAN].points)[T0 + 60] == 2.5


def test_rebuilt_minutes_end_where_the_minute_rollups_end(tmp_path: Path) -> None:
    """Before an outage the rebuilt minutes cover what 1 min rollups would have covered."""
    target = tmp_path / "history.db"
    db = HistoryDatabase(open_history(target))
    readings = [number(signal, T0 + 30 * i, 20.0) for i in range(27) for signal in (FAN, OUTLET)]
    db.write_batch(readings)
    db.write_batch(
        [Sample(signal, None, SampleKind.NUMBER, T0 + 2000, None, 0.0) for signal in (FAN, OUTLET)]
    )
    db.close()
    series = query_series(target, [FAN, OUTLET], T0, T0 + 3600, 60)
    fan = {ts for ts, value in series[FAN].points if value is not None}
    outlet = {ts for ts, value in series[OUTLET].points if value is not None}
    assert fan == outlet == {T0 + 60 * k for k in range(19)}


def test_minute_export_of_a_record_only_signal(path: Path) -> None:
    """A step 60 export holds rebuilt minutes with their extremes, next to real rollups."""
    chosen = resolve_signals(path, [FAN, OUTLET])
    present = data_range(path, chosen, 60)
    assert present is not None
    assert present[0] == T0
    points = [p for chunk in series_chunks(path, chosen, T0, T0 + 3600, 60) for p in chunk]
    fan = {p.ts: p for p in points if p.signal == 0}
    assert (fan[T0].value, fan[T0].minimum, fan[T0].maximum) == (15.0, 10.0, 20.0)
    assert fan[T0 + 60].value == 20.0
    assert max(fan) == T0 + 840
    assert {p.ts for p in points if p.signal == 1} == {T0 + 60 * k for k in range(11)}


def schema_7_database(target: Path) -> None:
    """Create a schema 7 history with 1 min and 15 min rollups of four signals and a day."""
    conn = connect(target)
    try:
        migrate(conn, bundled_migrations()[:7])
        for name in (OUTLET, FAN, UPTIME, WIRE):
            conn.execute(
                "INSERT INTO signal (name, unit, kind) VALUES (?, NULL, 'number')", (name,)
            )
        for signal_id in range(1, 5):
            for step in (60, 900):
                conn.execute(
                    "INSERT INTO rollup VALUES (?, ?, ?, 600.0, 60.0, 10.0, 10.0, 10.0, ?)",
                    (step, signal_id, T0, T0),
                )
        conn.execute(
            "INSERT INTO daily (day, start_ts, end_ts, timezone, coverage, source, computed_at) "
            "VALUES ('2027-01-15', ?, ?, 'UTC', 0.0, 'rollup', ?)",
            (T0, T0 + 86_400.0, T0),
        )
    finally:
        conn.close()


def test_migration_8_drops_minute_rollups_of_record_only_signals(tmp_path: Path) -> None:
    """Schema 8 keeps 1 min rollups only where the writer still makes them; days gain a basis."""
    target = tmp_path / "history.db"
    schema_7_database(target)
    conn = open_history(target)
    try:
        assert user_version(conn) == len(bundled_migrations()) >= 8
        minute = conn.execute(
            "SELECT name FROM rollup JOIN signal ON signal.id = signal_id WHERE step = 60"
        ).fetchall()
        assert minute == [(OUTLET,)]
        assert conn.execute("SELECT count(*) FROM rollup WHERE step = 900").fetchone()[0] == 4
        assert conn.execute("SELECT day, coverage, basis FROM daily").fetchall() == [
            ("2027-01-15", 0.0, None)
        ]
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
