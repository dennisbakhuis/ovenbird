"""Exports for a daily pull: raw series without carry, text in raw series, capture JSONL."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.history import HistoryDatabase, Sample, SampleKind, open_history
from ovenbird.history.database import TextSample
from ovenbird.history.export import capture_records, resolve_signals, series_chunks
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock
from ovenbird_core import (
    Heartbeat,
    HeishaMonParser,
    InputRouter,
    Instant,
    Reading,
    StalenessPolicy,
    StateStore,
)
from ovenbird_core.capture import parse_capture_line, replay_results

T0 = 1_800_000_000.0
DAY = 86_400.0
NO_GZIP = {"Accept-Encoding": "identity"}
OUTLET = "main/Main_Outlet_Temp"
MODE = "main/Operating_Mode_State"
ERROR = "main/Error"
FLAG = "opentherm/write/chEnable"
WATT = "s0/Watt/1"
ROOM = "ha/sensor.living_room"
PLAIN = "room_mirror"
DERIVED = "derived/heat_delivered_w"


def number(signal: str, ts: float, value: float, unit: str | None = "°C") -> Sample:
    """Build a numeric sample."""
    return Sample(signal, unit, SampleKind.NUMBER, ts, value, 600.0)


def fill(path: Path) -> None:
    """Write two days of mixed signals: numbers, an enum, a flag, text and stats."""
    db = HistoryDatabase(open_history(path))
    try:
        samples = [number(OUTLET, T0 + 600 * i, 30.0 + (i % 4) * 0.25) for i in range(288)]
        samples += [
            Sample(MODE, None, SampleKind.ENUM, T0 + 100, 0.0, 600.0),
            Sample(MODE, None, SampleKind.ENUM, T0 + DAY + 100, 4.0, 600.0),
            Sample(FLAG, None, SampleKind.BOOL, T0 + 200, 1.0, 600.0),
            number(WATT, T0 + 300, 1840.0, "W"),
            number(ROOM, T0 + 400, 21.25),
            number(PLAIN, T0 + 500, 20.5),
            number(DERIVED, T0 + 600, 4000.0, "W"),
        ]
        for minute in range(0, 3 * 24 * 60, 60):
            ts = T0 + 60 * minute
            samples += [
                number("heishamon/uptime_s", ts, 1000.0 + 60 * minute, "s"),
                number("heishamon/voltage_v", ts, 3.3, "V"),
                number("heishamon/total_reads", ts, 10.0 * minute, None),
            ]
        texts = [
            TextSample(ERROR, T0 + 50, "No error"),
            TextSample(ERROR, T0 + DAY + 50, "H62"),
        ]
        db.write_batch(sorted(samples, key=lambda item: item.ts), texts)
    finally:
        db.close()


@pytest.fixture
def history(tmp_path: Path) -> Path:
    """Return a filled history database."""
    path = tmp_path / "history.db"
    fill(path)
    return path


def test_raw_series_without_carry_hold_only_changes_in_the_window(history: Path) -> None:
    """``carry=False`` leaves out the value held at the start of the window."""
    chosen = resolve_signals(history, [MODE])
    start = T0 + 300
    carried = [p for chunk in series_chunks(history, chosen, start, T0 + 2 * DAY, 0) for p in chunk]
    only = [
        p
        for chunk in series_chunks(history, chosen, start, T0 + 2 * DAY, 0, carry=False)
        for p in chunk
    ]
    assert [(p.ts, p.value) for p in carried] == [(start, 0.0), (T0 + DAY + 100, 4.0)]
    assert [(p.ts, p.value) for p in only] == [(T0 + DAY + 100, 4.0)]


def test_raw_series_include_text(history: Path) -> None:
    """Text samples are part of a raw export, carried in like numbers."""
    chosen = resolve_signals(history, [ERROR, OUTLET])
    points = [p for chunk in series_chunks(history, chosen, T0, T0 + 2 * DAY, 0) for p in chunk]
    assert [(p.ts, p.value) for p in points if p.signal == 0] == [
        (T0 + 50, "No error"),
        (T0 + DAY + 50, "H62"),
    ]
    late = [p for chunk in series_chunks(history, chosen, T0 + 300, T0 + 301, 0) for p in chunk]
    assert (T0 + 300, "No error") in [(p.ts, p.value) for p in late if p.signal == 0]


def records(
    history: Path, start: float, end: float, *, carry: bool = False, repeats: bool = False
) -> list[dict[str, Any]]:
    """Return the capture records of a window as JSON objects, without repeats by default."""
    found = [
        json.loads(line.to_json())
        for line in capture_records(
            history,
            start,
            end,
            base="aquarea",
            topics={PLAIN: "climate_manager_capture/room_temp"},
            carry=carry,
        )
    ]
    return found if repeats else [item for item in found if not item.get("syn")]


def test_capture_records_rebuild_the_topics(history: Path) -> None:
    """Stored changes come back as the topics and payloads their sources publish."""
    found = records(history, T0, T0 + 3600)
    by_key: dict[str, list[str]] = {}
    for item in found:
        by_key.setdefault(item["k"], []).append(item["p"])
    assert by_key["aquarea/main/Main_Outlet_Temp"][:3] == ["30", "30.25", "30.5"]
    assert by_key["aquarea/main/Operating_Mode_State"] == ["0"]
    assert by_key["aquarea/main/Error"] == ["No error"]
    assert by_key["aquarea/opentherm/write/chEnable"] == ["true"]
    assert by_key["aquarea/s0/Watt/1"] == ["1840"]
    assert by_key["climate_manager_capture/room_temp"] == ["20.5"]
    room = json.loads(by_key["ha/sensor.living_room"][0])
    assert room["state"] == "21.25"
    assert room["unit"] == "°C"
    assert json.loads(by_key["aquarea/stats"][0]) == {
        "uptime": 1_000_000,
        "voltage": 3.3,
        "total reads": 0,
    }
    assert not [item for item in found if "derived" in item["k"]]
    assert [item["t"] for item in found] == sorted(item["t"] for item in found)
    assert not [item for item in found if "r" in item]


def test_capture_carry_starts_with_retained_values(history: Path) -> None:
    """``carry`` starts the window with the values held then, marked retained."""
    start = T0 + 250
    found = records(history, start, start + 10, carry=True)
    retained = {item["k"]: item["p"] for item in found if item.get("r")}
    assert retained["aquarea/main/Operating_Mode_State"] == "0"
    assert retained["aquarea/main/Error"] == "No error"
    assert all(item["t"] == start for item in found if item.get("r"))
    stats = [item for item in records(history, T0 + 3600, T0 + 3700) if item["k"].endswith("stats")]
    assert json.loads(stats[0]["p"])["voltage"] == 3.3


def test_capture_feeds_back_into_the_parser(history: Path) -> None:
    """The exported records parse back into the same readings and heartbeats."""
    lines = [parse_capture_line(json.dumps(item)) for item in records(history, T0, T0 + DAY)]
    router = InputRouter(HeishaMonParser("aquarea"))
    results = list(replay_results([line for line in lines if line is not None], router))
    readings = {r.signal: r.value for r in results if isinstance(r, Reading)}
    assert readings[OUTLET] in (30.0, 30.25, 30.5, 30.75)
    assert readings[ERROR] == "No error"
    assert readings[FLAG] is True
    assert readings[WATT] == 1840.0
    assert readings[ROOM] == 21.25
    beats = [r for r in results if isinstance(r, Heartbeat)]
    assert beats
    assert beats[0].uptime_s == 1000.0
    assert beats[0].voltage_v == 3.3


@pytest.fixture
def client(make_settings: Callable[..., Settings]) -> Iterator[TestClient]:
    """Yield a test client over an app backed by a filled history database."""
    settings = make_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    fill(settings.history_path)
    clock = FakeClock(T0 + 3 * DAY)
    manager = ConfigManager.open(settings, clock, locked={})
    app = create_app(Runtime(clock=clock), manager.settings, config=manager)
    with TestClient(app) as test_client:
        yield test_client


def test_capture_endpoint_streams_a_header_and_records(client: TestClient) -> None:
    """``GET export/capture`` streams the header line and then the records of the window."""
    response = client.get(
        "/api/v1/export/capture",
        params={"from": "2027-01-15T08:00:00Z", "to": "2027-01-16T08:00:00Z"},
        headers=NO_GZIP,
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert ".jsonl" in response.headers["content-disposition"]
    lines = [json.loads(line) for line in response.text.splitlines()]
    header = lines[0]
    assert header["v"] == 1
    assert header["filters"] == ["panasonic_heat_pump/#"]
    assert header["started"] == "2027-01-15T08:00:00Z"
    assert all(set(line) <= {"t", "k", "p", "r", "syn"} for line in lines[1:])
    assert any(line["k"] == "panasonic_heat_pump/main/Error" for line in lines[1:])
    assert all(T0 <= line["t"] < T0 + DAY for line in lines[1:])


def test_capture_endpoint_is_gzipped_when_accepted(client: TestClient) -> None:
    """The capture export is gzip-encoded when the client accepts gzip."""
    response = client.get(
        "/api/v1/export/capture",
        params={"from": "2027-01-15T08:00:00Z", "to": "2027-01-15T09:00:00Z"},
        headers={"Accept-Encoding": "gzip"},
    )
    assert response.headers["content-encoding"] == "gzip"
    assert response.text.startswith('{"v":1')


def test_series_endpoint_takes_carry(client: TestClient) -> None:
    """``carry=false`` on ``GET export/series`` leaves out the carried-in first value."""
    params = {
        "signals": MODE,
        "step": "raw",
        "format": "ndjson",
        "from": "2027-01-15T08:05:00Z",
        "to": "2027-01-17T00:00:00Z",
    }
    carried = client.get("/api/v1/export/series", params=params, headers=NO_GZIP)
    only = client.get("/api/v1/export/series", params={**params, "carry": "false"}, headers=NO_GZIP)
    assert len(carried.text.splitlines()) == 2
    assert [json.loads(line)["value"] for line in only.text.splitlines()] == [4.0]


HEATING = "main/Heating_Mode"
THERMOSTAT = "ha/climate.living_room#current_temperature"


def steady(path: Path) -> None:
    """Write an hour of a constant ``Heating_Mode`` sent every 300 s, then a gap, then a value.

    The error text and a thermostat attribute change once; ``Heatpump_State`` (the board's
    liveness for text repeats) is constant like ``Heating_Mode``.
    """
    db = HistoryDatabase(open_history(path))
    try:
        samples = []
        for i in range(13):
            ts = T0 + 300 * i
            samples += [
                Sample(HEATING, None, SampleKind.ENUM, ts, 0.0, 330.0),
                Sample("main/Heatpump_State", None, SampleKind.ENUM, ts, 1.0, 330.0),
            ]
        samples.append(number(THERMOSTAT, T0 + 30, 20.5))
        db.write_batch(samples, [TextSample(ERROR, T0 + 10, "No error")])
        db.write_batch([Sample(HEATING, None, SampleKind.ENUM, T0 + 3700, None, 0.0)])
        db.write_batch([Sample(HEATING, None, SampleKind.ENUM, T0 + 5000, 0.0, 330.0)])
    finally:
        db.close()


def test_held_values_repeat_every_300_s_until_a_gap(tmp_path: Path) -> None:
    """A value held unchanged is repeated every 300 s, marked ``syn``, until its gap."""
    path = tmp_path / "history.db"
    steady(path)
    found = records(path, T0, T0 + 2 * 3600, repeats=True)
    heating = [item for item in found if item["k"] == f"aquarea/{HEATING}"]
    changes = [item["t"] for item in heating if not item.get("syn")]
    repeats = [item["t"] for item in heating if item.get("syn")]
    assert changes == [T0, T0 + 5000]
    assert repeats == [T0 + 300 * i for i in range(1, 13)]
    assert all(item["p"] == "0" for item in heating)
    assert [item["t"] for item in found] == sorted(item["t"] for item in found)
    errors = [item["t"] for item in found if item["k"] == f"aquarea/{ERROR}"]
    assert errors == [T0 + 10] + [T0 + 10 + 300 * i for i in range(1, 13)]


def test_repeats_start_from_the_change_before_the_window(tmp_path: Path) -> None:
    """A day pull repeats the values held into it, on the grid of their last change."""
    path = tmp_path / "history.db"
    steady(path)
    found = records(path, T0 + 1000, T0 + 2000, repeats=True)
    heating = [item["t"] for item in found if item["k"] == f"aquarea/{HEATING}"]
    assert heating == [T0 + 1200, T0 + 1500, T0 + 1800]


def test_a_replay_of_the_export_keeps_constant_signals_fresh(tmp_path: Path) -> None:
    """Replayed through the staleness policy, a constant signal stays fresh between changes."""
    path = tmp_path / "history.db"
    steady(path)
    lines = [
        parse_capture_line(json.dumps(item)) for item in records(path, T0, T0 + 3600, repeats=True)
    ]
    store = StateStore(StalenessPolicy())
    router = InputRouter(HeishaMonParser("aquarea"))
    for result in replay_results([line for line in lines if line is not None], router):
        store.apply(result)
    view = store.view(HEATING, Instant.from_capture(T0 + 3599))
    assert view is not None
    assert view.fresh


def test_thermostat_attributes_are_exported_under_their_signal(tmp_path: Path) -> None:
    """``ha/climate.x#attribute`` becomes an HA state record that replays as the same signal."""
    path = tmp_path / "history.db"
    steady(path)
    found = [item for item in records(path, T0, T0 + 600) if item["k"] == THERMOSTAT]
    assert len(found) == 1
    assert json.loads(found[0]["p"])["state"] == "20.5"
    line = parse_capture_line(json.dumps(found[0]))
    assert line is not None
    readings = [r for r in replay_results([line]) if isinstance(r, Reading)]
    assert [(r.signal, r.value) for r in readings] == [(THERMOSTAT, 20.5)]
