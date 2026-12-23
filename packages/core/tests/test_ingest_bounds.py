from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ovenbird_core.heishamon import (
    DEFAULT_BASE,
    MAX_COUNTER,
    Heartbeat,
    HeishaMonParser,
)
from ovenbird_core.instant import Instant
from ovenbird_core.readings import ParseError, ParseErrorKind, Reading, SourceKind
from ovenbird_core.store import MAX_BOARD_SIGNALS, StateStore

T0 = 1_794_528_000.0
NOW = Instant.from_unix(T0)
PARSER = HeishaMonParser()
HUGE = 10**400


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the test origin."""
    return Instant.from_unix(T0 + seconds)


def stats(**fields: object) -> str:
    """Return a stats payload with ``fields`` (spaces for underscores in the names)."""
    return json.dumps({name.replace("_", " "): value for name, value in fields.items()})


def onewire(sensor: int, value: float, seconds: float = 0.0) -> Reading:
    """Return a live 1-wire reading of sensor number ``sensor``."""
    return Reading(f"1wire/{sensor:016x}", value, "°C", at(seconds), SourceKind.HEISHAMON, False)


def board_error(signal: str, seconds: float = 0.0) -> ParseError:
    """Return a live malformed-payload error of a board signal."""
    return ParseError(signal, ParseErrorKind.MALFORMED, "x", "not a number", at(seconds), False)


@pytest.mark.parametrize(
    ("field", "attribute"),
    [
        ("total reads", "total_reads"),
        ("good reads", "good_reads"),
        ("free heap", "free_heap_bytes"),
        ("mqtt reconnects", "mqtt_reconnects"),
        ("bad crc reads", "bad_crc_reads"),
        ("timeout reads", "timeout_reads"),
        ("rules active", "rules_active"),
    ],
)
def test_a_counter_above_the_bound_is_left_out(field: str, attribute: str) -> None:
    """A counter beyond 2**53 gives a heartbeat without that counter."""
    payload = json.dumps({"uptime": 1000, field: HUGE})
    result = PARSER.parse(f"{DEFAULT_BASE}/stats", payload, retained=False, instant=NOW)
    assert isinstance(result, Heartbeat)
    assert result.uptime_s == 1.0
    assert getattr(result, attribute) is None
    assert set(result.metrics()) == {"uptime_s"}


def test_the_counter_bound_is_inclusive() -> None:
    """2**53 is kept; one more is left out."""
    kept = PARSER.parse(
        f"{DEFAULT_BASE}/stats", stats(total_reads=MAX_COUNTER), retained=False, instant=NOW
    )
    dropped = PARSER.parse(
        f"{DEFAULT_BASE}/stats", stats(total_reads=MAX_COUNTER + 1), retained=False, instant=NOW
    )
    assert isinstance(kept, Heartbeat)
    assert kept.total_reads == MAX_COUNTER
    assert isinstance(dropped, Heartbeat)
    assert dropped.total_reads is None


@pytest.mark.parametrize("wifi", [HUGE, -HUGE, MAX_COUNTER + 1])
def test_an_oversized_wifi_value_is_left_out(wifi: int) -> None:
    """A Wi-Fi value beyond the bound gives a heartbeat without it; -1 (wired) stays."""
    result = PARSER.parse(f"{DEFAULT_BASE}/stats", stats(wifi=wifi), retained=False, instant=NOW)
    wired = PARSER.parse(f"{DEFAULT_BASE}/stats", stats(wifi=-1), retained=False, instant=NOW)
    assert isinstance(result, Heartbeat)
    assert result.wifi_pct is None
    assert isinstance(wired, Heartbeat)
    assert wired.wifi_pct == -1


def test_heartbeat_metrics_skip_values_that_are_no_finite_float() -> None:
    """A heartbeat built with an oversized or non-finite value leaves it out of the metrics."""
    beat = Heartbeat(NOW, False, uptime_s=float("inf"), total_reads=HUGE, good_reads=7)
    assert beat.metrics() == {"good_reads": (7.0, None)}


def test_distinct_board_signals_are_capped() -> None:
    """Board signals beyond the cap are counted and dropped; known ones keep updating."""
    store = StateStore()
    extra = 25
    for sensor in range(MAX_BOARD_SIGNALS + extra):
        store.apply(onewire(sensor, 20.0))
    assert len(store.signals()) == MAX_BOARD_SIGNALS
    assert store.dropped_signals == extra
    assert store.knows(onewire(0, 0.0).signal)
    assert not store.knows(onewire(MAX_BOARD_SIGNALS, 0.0).signal)
    assert store.apply(onewire(0, 21.5, 10.0)) is True
    assert store.latest(onewire(0, 0.0).signal) == onewire(0, 21.5, 10.0)
    outlet = Reading("main/Main_Outlet_Temp", 30.0, "°C", at(1), SourceKind.HEISHAMON, False)
    room = Reading("ha/sensor.room", 21.0, "°C", at(1), SourceKind.HA, False)
    assert store.apply(outlet)
    assert store.apply(room)
    assert store.dropped_signals == extra
    assert store.copy().dropped_signals == extra


def test_errors_of_unknown_board_signals_are_not_recorded() -> None:
    """A parse error is kept for a known or catalogued signal, not for a never-seen board id."""
    store = StateStore()
    store.apply(onewire(1, 20.0))
    for sensor in range(500):
        store.apply(board_error(f"1wire/{sensor + 1000:016x}"))
    store.apply(board_error("opentherm/read/forged"))
    store.apply(board_error(onewire(1, 0.0).signal, 5.0))
    store.apply(board_error("main/Outside_Temp"))
    snapshot = store.snapshot(at(10))
    assert set(snapshot.errors) == {onewire(1, 0.0).signal, "main/Outside_Temp"}
    assert set(snapshot.error_counts) == set(snapshot.errors)
    assert store.dropped_signals == 501
    assert snapshot.signals[onewire(1, 0.0).signal].fresh is False


BOARD_SUFFIXES = st.one_of(
    st.from_regex(r"\A1wire/[0-9A-Za-z_-]{1,32}(/alias)?\Z"),
    st.from_regex(r"\As0/(Watt|Watthour|WatthourTotal)/[0-9]{1,2}\Z"),
    st.from_regex(r"\Aopentherm/(read|write)/[A-Za-z][A-Za-z0-9_]{0,40}\Z"),
)
JSON_LEAVES = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**400), max_value=10**400),
    st.floats(),
    st.text(max_size=20),
)
JSON_VALUES = st.recursive(
    JSON_LEAVES,
    lambda inner: st.lists(inner, max_size=4) | st.dictionaries(st.text(max_size=8), inner),
    max_leaves=20,
)
STATS_FIELDS = st.sampled_from(
    ["uptime", "total reads", "good reads", "wifi", "free heap", "voltage", "mqtt reconnects"]
)


def nested(depth: int) -> str:
    """Return a JSON array nested ``depth`` deep."""
    return "[" * depth + "]" * depth


@settings(max_examples=60, deadline=None)
@given(
    board=st.lists(st.tuples(BOARD_SUFFIXES, st.text(max_size=40)), max_size=300),
    stats_objects=st.lists(st.dictionaries(STATS_FIELDS, JSON_VALUES), max_size=10),
    depth=st.integers(1, 100_000),
)
def test_oversized_and_nested_payloads_keep_the_store_bounded(
    board: list[tuple[str, str]],
    stats_objects: list[dict[str, object]],
    depth: int,
) -> None:
    """No board or stats payload raises, and the store keeps at most the cap of board signals."""
    store = StateStore()
    payloads = [("stats", json.dumps(item)) for item in stats_objects]
    payloads.append(("stats", nested(depth)))
    payloads.extend(board)
    payloads.extend((f"1wire/{index:x}", "21.5") for index in range(MAX_BOARD_SIGNALS + 10))
    for seconds, (suffix, payload) in enumerate(payloads):
        result = PARSER.parse(
            f"{DEFAULT_BASE}/{suffix}", payload, retained=False, instant=at(seconds)
        )
        store.apply(result)
        if isinstance(result, Heartbeat):
            result.metrics()
    board_signals = {signal for signal in store.signals() if not signal.startswith("main/")}
    snapshot = store.snapshot(at(len(payloads)))
    assert len(board_signals) <= MAX_BOARD_SIGNALS
    assert len(snapshot.errors) <= MAX_BOARD_SIGNALS + 1
    assert set(snapshot.error_counts) == set(snapshot.errors)
