from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self, cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import SecretStr

from ovenbird import ha as ha_module
from ovenbird.config import Settings
from ovenbird.ha import (
    MAX_ATTRIBUTES,
    READ_ATTRIBUTES,
    SUBSCRIBE_ID,
    HaInput,
    _messages,
    _receive,
    websocket_url,
)
from ovenbird.history import database as database_module
from ovenbird.history.database import (
    HistoryDatabase,
    Retention,
    Sample,
    SampleKind,
    TextSample,
)
from ovenbird.history.schema import open_history
from ovenbird.mqtt import InboundMessage, MqttIngest
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.system.board import SAMPLE_GAP_S, BoardWatch
from ovenbird.system.facts import Facts
from ovenbird.testing import FakeClock
from ovenbird_core import Heartbeat, HeishaMonParser, InputRouter, Instant, LwtNotice, MqttMessage
from ovenbird_core.heishamon import DEFAULT_BASE
from ovenbird_core.store import MAX_BOARD_SIGNALS

T0 = datetime(2026, 12, 1, 12, tzinfo=UTC)
OLD_URL = "http://old-ha.local:8123"
NEW_URL = "http://new-ha.local:8123"
OLD_TOKEN = "old-token"
NEW_TOKEN = "new-token"
ROOM = "sensor.room"
HUGE = 10**400


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after the test origin."""
    return Instant(seconds, datetime.fromtimestamp(T0.timestamp() + seconds, UTC))


class RecordingHistory:
    """History stand-in that records every offered sample."""

    def __init__(self) -> None:
        """Start with no recorded samples."""
        self.samples: list[Sample | TextSample] = []

    def offer(self, sample: Sample | TextSample) -> None:
        """Record a sample."""
        self.samples.append(sample)

    def healthy(self) -> bool:
        """Report the history as healthy."""
        return True

    def starting(self) -> bool:
        """Report that the history is not starting."""
        return False


class FakeSocket:
    """WebSocket stand-in: replies come from a queue, sent frames are recorded."""

    def __init__(self, hello_gate: asyncio.Event | None = None) -> None:
        """Answer ``auth_required`` (after ``hello_gate`` when given), then ``auth_ok``."""
        self.hello_gate = hello_gate
        self.sent: list[dict[str, Any]] = []
        self.replies = [{"type": "auth_required"}, {"type": "auth_ok", "ha_version": "x"}]
        self.closed = False

    async def recv(self) -> str:
        """Return the next reply."""
        if self.hello_gate is not None:
            await self.hello_gate.wait()
        return json.dumps(self.replies.pop(0))

    async def send(self, text: str) -> None:
        """Record a frame."""
        self.sent.append(json.loads(text))

    async def close(self) -> None:
        """Note the close."""
        self.closed = True

    def __aiter__(self) -> Self:
        """Iterate the frames after the handshake (none)."""
        return self

    async def __anext__(self) -> str:
        """End the stream at once."""
        raise StopAsyncIteration


class StalledConnect:
    """Connection whose opening handshake completes only when ``gate`` is set."""

    def __init__(self, socket: FakeSocket, gate: asyncio.Event | None) -> None:
        """Keep the socket to hand out and the gate to wait for."""
        self.socket = socket
        self.gate = gate

    async def __aenter__(self) -> FakeSocket:
        """Wait for the gate, then return the socket."""
        if self.gate is not None:
            await self.gate.wait()
        return self.socket

    async def __aexit__(self, *_: object) -> None:
        """Nothing to close."""


def tokens_sent(socket: FakeSocket) -> list[str]:
    """Return every access token sent on ``socket``."""
    return [frame["access_token"] for frame in socket.sent if "access_token" in frame]


def ha_client(connector: Callable[[str], Any]) -> HaInput:
    """Return an HA input configured for the old endpoint."""
    return HaInput(
        OLD_URL,
        SecretStr(OLD_TOKEN),
        (ROOM,),
        Runtime(clock=FakeClock(T0.timestamp())),
        connector=connector,
    )


@pytest.mark.parametrize("stage", ["handshake", "hello"])
@pytest.mark.parametrize("new_url", [NEW_URL, None])
async def test_a_connection_change_during_a_stalled_connect_sends_no_token(
    stage: str, new_url: str | None
) -> None:
    """The old endpoint gets no token when the connection changes or goes during the connect."""
    gate = asyncio.Event()
    socket = FakeSocket(gate if stage == "hello" else None)
    dialed: list[str] = []

    def connector(url: str) -> StalledConnect:
        """Record the URL and stall the handshake or the hello."""
        dialed.append(url)
        return StalledConnect(socket, gate if stage == "handshake" else None)

    client = ha_client(connector)
    session = asyncio.create_task(client.session())
    for _ in range(5):
        await asyncio.sleep(0)
    client.configure(new_url, None if new_url is None else SecretStr(NEW_TOKEN), (ROOM,))
    gate.set()
    reason = await asyncio.wait_for(session, 5)
    assert dialed == [websocket_url(OLD_URL)]
    assert tokens_sent(socket) == []
    assert "changed" in reason


async def test_an_unchanged_connection_during_a_stalled_connect_still_authenticates() -> None:
    """Re-applying the same connection during the connect does not abort it."""
    gate = asyncio.Event()
    socket = FakeSocket()
    client = ha_client(lambda _: StalledConnect(socket, gate))
    session = asyncio.create_task(client.session())
    for _ in range(5):
        await asyncio.sleep(0)
    client.configure(OLD_URL, SecretStr(OLD_TOKEN), (ROOM,))
    gate.set()
    reason = await asyncio.wait_for(session, 5)
    assert tokens_sent(socket) == [OLD_TOKEN]
    assert reason == "closed by server"


def subscribed_client() -> HaInput:
    """Return an HA input with an open session subscribed to the room only."""
    client = HaInput(
        OLD_URL, SecretStr(OLD_TOKEN), (ROOM,), Runtime(clock=FakeClock(T0.timestamp()))
    )
    client.open_session()
    return client


def event(**parts: Any) -> dict[str, Any]:
    """Return a subscription event with ``parts`` (``a``, ``c``, ``r``)."""
    return {"id": SUBSCRIBE_ID, "type": "event", "event": parts}


def test_compressed_states_are_kept_only_for_subscribed_entities() -> None:
    """Added and changed states of entities nobody subscribed to are not stored."""
    client = subscribed_client()
    added = {f"sensor.forged_{index}": {"s": "1", "a": {}, "lc": 1.0} for index in range(200)}
    added[ROOM] = {"s": "21.0", "a": {"unit_of_measurement": "°C"}, "lc": 1.0}
    client.handle(event(a=added))
    client.handle(event(c={"sensor.forged_1": {"+": {"s": "2"}}, ROOM: {"+": {"s": "21.5"}}}))
    assert set(client._states) == {ROOM}
    assert client._states[ROOM].state == "21.5"


def test_attributes_are_capped_in_number_and_size() -> None:
    """An entity keeps at most MAX_ATTRIBUTES other attributes and none of an oversized value."""
    client = subscribed_client()
    many = {f"k{index}": index for index in range(MAX_ATTRIBUTES * 3)}
    client.handle(event(a={ROOM: {"s": "21.0", "a": {**many, "unit_of_measurement": "°C"}}}))
    state = client._states[ROOM]
    assert len(state.attributes) == MAX_ATTRIBUTES + 1
    assert state.unit == "°C"
    more = {f"n{index}": "x" for index in range(MAX_ATTRIBUTES)}
    big = {"unit_of_measurement": "x" * 100_000, "blob": [[1] * 10_000]}
    client.handle(event(c={ROOM: {"+": {"a": {**more, **big}}}}))
    assert len(state.attributes) == MAX_ATTRIBUTES
    assert not any(name.startswith("n") for name in state.attributes)
    assert "blob" not in state.attributes
    assert state.unit is None


def test_deeply_nested_frames_are_malformed_messages() -> None:
    """A frame too deeply nested for the JSON decoder is dropped like any malformed one."""
    deep = "[" * 200_000 + "]" * 200_000
    assert _messages(deep) == []
    assert _messages(deep.encode()) == []
    assert _messages(b"\xff\xfe") == []


async def test_a_deeply_nested_reply_during_auth_is_a_protocol_error() -> None:
    """A nested reply during the handshake ends the session as a protocol error, not a crash."""

    class Deep:
        """Socket answering with a nested array."""

        async def recv(self) -> str:
            """Return the nested reply."""
            return "[" * 200_000 + "]" * 200_000

    with pytest.raises(ha_module.HaProtocolError):
        await _receive(cast(Any, Deep()))


def test_oversized_timestamps_in_compressed_states_do_not_raise() -> None:
    """A timestamp too large for a float or a date is treated as missing."""
    client = subscribed_client()
    client.handle(event(a={ROOM: {"s": "21.0", "a": {}, "lc": HUGE, "lr": 1e300}}))
    client.handle(event(c={ROOM: {"+": {"s": "21.5", "lu": HUGE, "lr": -1e300}}}))
    assert client._states[ROOM].state == "21.5"


def test_oversized_counters_never_reach_the_board_rates() -> None:
    """A heartbeat built with a counter beyond the float range does not break the rates."""
    watch = BoardWatch()
    watch.observe(Heartbeat(at(0), False, uptime_s=10.0, total_reads=0, good_reads=0))
    watch.observe(Heartbeat(at(60), False, uptime_s=70.0, total_reads=HUGE, good_reads=0))
    watch.observe(Heartbeat(at(120), False, uptime_s=130.0, total_reads=100, good_reads=90))
    rates = watch.read_rates()
    assert rates is not None
    assert rates.error_pct == pytest.approx(10.0)


class CountingFacts(Facts):
    """Facts kept in memory that count their writes."""

    def __init__(self) -> None:
        """Start with no writes."""
        super().__init__()
        self.writes = 0

    def set(self, key: str, value: Any) -> None:
        """Count and store a fact."""
        self.writes += 1
        super().set(key, value)


def test_offline_notices_are_counted_once_per_gap_and_persisted_once_a_minute() -> None:
    """A flood of Offline notices counts once per SAMPLE_GAP_S and writes at most once a minute."""
    facts = CountingFacts()
    watch = BoardWatch()
    watch.attach(facts, lambda: "UTC")
    for index in range(1000):
        watch.observe(LwtNotice(False, at(index * 0.01), False))
    assert facts.writes == 1
    watch.observe(LwtNotice(False, at(SAMPLE_GAP_S + 1), False))
    assert facts.writes == 1
    assert watch.offline_days(at(0).wall.date(), 1) == [{"date": "2026-12-01", "count": 2}]
    watch.observe(Heartbeat(at(58), False, uptime_s=1.0))
    assert facts.writes == 1
    watch.observe(Heartbeat(at(70), False, uptime_s=60.0))
    assert facts.writes == 2
    assert facts.get("heishamon_lwt_days") == {"2026-12-01": 2}


def test_a_failing_reconfigure_hook_does_not_stop_the_others(
    make_settings: Callable[..., Settings], caplog: pytest.LogCaptureFixture
) -> None:
    """Every hook runs and the version takes effect even when one hook raises."""

    async def no_sleep(_: float) -> None:
        """Do not wait."""

    runtime = Runtime(clock=FakeClock(T0.timestamp()))
    settings_ = make_settings()
    loop, _ = build_control(settings_, runtime, None, sleep=no_sleep)
    seen: list[str] = []

    def broken(_: Settings) -> None:
        """Fail like a poisoned board check."""
        raise OverflowError("int too large to convert to float")

    loop.reconfigure_hooks[:0] = [broken]
    loop.reconfigure_hooks.append(lambda _: seen.append("after"))
    loop.reconfigure(settings_, 7)
    with caplog.at_level(logging.ERROR):
        loop.tick()
    assert seen == ["after"]
    assert loop.config_version == 7
    assert "reconfigure hook" in caplog.text


def number(signal: str, ts: float, value: float = 1.0) -> Sample:
    """Return a numeric sample."""
    return Sample(signal, None, SampleKind.NUMBER, ts, value, 60.0)


def test_the_history_keeps_at_most_max_signals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Samples of signals beyond the cap are refused; known signals keep being written."""
    monkeypatch.setattr(database_module, "MAX_SIGNALS", 5)
    db = HistoryDatabase(open_history(tmp_path / "history.db"))
    result = db.write_batch(
        [number(f"1wire/{index}", 1000.0) for index in range(8)],
        [TextSample(f"1wire/{index}/alias", 1000.0, "x") for index in range(3)],
    )
    assert result.refused == 6
    assert db.conn.execute("SELECT count(*) FROM signal").fetchone()[0] == 5
    again = db.write_batch([number("1wire/0", 1060.0, 2.0), number("1wire/7", 1060.0)])
    assert (again.samples, again.refused) == (1, 1)
    db.close()


def test_retention_prunes_signals_with_no_data(tmp_path: Path) -> None:
    """A signal left without samples, text samples and rollups is removed and can come back."""
    db = HistoryDatabase(open_history(tmp_path / "history.db"))
    db.write_batch([number("1wire/kept", 1000.0)])
    db.conn.execute("INSERT INTO signal (name, unit, kind) VALUES ('1wire/empty', NULL, 'number')")
    deleted = db.apply_retention(Retention(), 2000.0)
    names = {row[0] for row in db.conn.execute("SELECT name FROM signal")}
    assert names == {"1wire/kept"}
    assert deleted >= 1
    assert db.write_batch([number("1wire/empty", 3000.0)]).samples == 1
    db.close()


def board_router() -> InputRouter:
    """Return a router for the default HeishaMon base without plain inputs."""
    return InputRouter(HeishaMonParser(), {})


def test_board_readings_beyond_the_cap_are_not_offered_to_history() -> None:
    """Only the admitted board signals reach history."""
    history = RecordingHistory()
    runtime = Runtime(clock=FakeClock(T0.timestamp()), history=history)
    router = board_router()
    for index in range(MAX_BOARD_SIGNALS + 40):
        topic = f"{DEFAULT_BASE}/1wire/{index:x}"
        runtime.apply(router.route(MqttMessage(topic, b"21.5", False, at(index))))
    assert len({sample.signal for sample in history.samples}) == MAX_BOARD_SIGNALS
    assert runtime.store.dropped_signals == 40


def test_an_unexpected_ingest_failure_does_not_end_the_session(
    make_settings: Callable[..., Settings],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An exception while applying a message is logged and counted, not raised."""
    runtime = Runtime(clock=FakeClock(T0.timestamp()))
    ingest = MqttIngest(make_settings(), runtime)

    def broken(_: object) -> None:
        """Fail like an unforeseen bug."""
        raise OverflowError("boom")

    monkeypatch.setattr(runtime, "apply", broken)
    with caplog.at_level(logging.ERROR):
        ingest.ingest(InboundMessage(f"{DEFAULT_BASE}/stats", b"{}", False))
        ingest.ingest(InboundMessage(f"{DEFAULT_BASE}/stats", b"{}", False))
    assert ingest.failed == 2
    assert "ingest failed" in caplog.text


JSON_LEAVES = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-HUGE, max_value=HUGE),
    st.floats(),
    st.text(max_size=16),
)
JSON_VALUES = st.recursive(
    JSON_LEAVES,
    lambda inner: (
        st.lists(inner, max_size=4) | st.dictionaries(st.text(max_size=8), inner, max_size=4)
    ),
    max_leaves=12,
)
BOARD_TOPICS = st.one_of(
    st.from_regex(r"\A1wire/[0-9A-Za-z_-]{1,32}(/alias)?\Z"),
    st.from_regex(r"\As0/(Watt|Watthour|WatthourTotal)/[0-9]{1,2}\Z"),
    st.from_regex(r"\Aopentherm/(read|write)/[A-Za-z][A-Za-z0-9_]{0,40}\Z"),
)
STATS_FIELDS = st.sampled_from(
    ["uptime", "total reads", "good reads", "bad crc reads", "wifi", "free heap", "voltage"]
)
ENTITY_IDS = st.one_of(st.just(ROOM), st.text(max_size=12))


def nested(depth: int) -> str:
    """Return a JSON array nested ``depth`` deep."""
    return "[" * depth + "]" * depth


@settings(max_examples=40, deadline=None)
@given(
    board=st.lists(st.tuples(BOARD_TOPICS, st.text(max_size=40)), max_size=24),
    stats_objects=st.lists(st.dictionaries(STATS_FIELDS, JSON_VALUES), max_size=4),
    depth=st.integers(1, 100_000),
)
def test_mqtt_ingest_never_raises_and_stays_bounded(
    board: list[tuple[str, str]], stats_objects: list[dict[str, Any]], depth: int
) -> None:
    """Oversized and nested board and stats payloads never raise out of the ingest path."""
    history = RecordingHistory()
    runtime = Runtime(clock=FakeClock(T0.timestamp()), history=history)
    watch_hooks: list[int] = []
    runtime.board_hook = lambda _: watch_hooks.append(1)
    router = board_router()
    deliveries = [("stats", json.dumps(item)) for item in stats_objects]
    deliveries.append(("stats", nested(depth)))
    deliveries.extend(board)
    deliveries.extend((f"1wire/x{index}", "20") for index in range(MAX_BOARD_SIGNALS + 5))
    for seconds, (suffix, payload) in enumerate(deliveries):
        message = MqttMessage(
            f"{DEFAULT_BASE}/{suffix}", payload.encode(), False, at(seconds * 61.0)
        )
        runtime.apply(router.route(message))
    for sample in history.samples:
        if isinstance(sample, Sample) and sample.value is not None:
            assert abs(sample.value) < float("inf")
    runtime.board.read_rates()
    offered = {sample.signal for sample in history.samples}
    board_signals = {name for name in offered if name.startswith(("1wire/", "s0/", "opentherm/"))}
    assert len(board_signals) <= MAX_BOARD_SIGNALS
    assert len(runtime.store.signals()) <= MAX_BOARD_SIGNALS
    snapshot = runtime.store.snapshot(at(0))
    assert len(snapshot.errors) <= MAX_BOARD_SIGNALS + 1


@settings(max_examples=40, deadline=None)
@given(
    added=st.dictionaries(
        ENTITY_IDS, st.dictionaries(st.sampled_from("salcur"), JSON_VALUES), max_size=4
    ),
    changed=st.dictionaries(ENTITY_IDS, JSON_VALUES, max_size=4),
    arbitrary=st.dictionaries(st.text(max_size=12), JSON_VALUES, max_size=8),
    padding=st.integers(0, 2 * MAX_ATTRIBUTES),
    depth=st.integers(1, 100_000),
)
def test_ha_messages_never_raise_and_stay_bounded(
    added: dict[str, Any],
    changed: dict[str, Any],
    arbitrary: dict[str, Any],
    padding: int,
    depth: int,
) -> None:
    """Arbitrary subscription events keep only subscribed entities with bounded attributes.

    ``padding`` plain attributes come before the arbitrary ones, so the cap is reached
    without drawing hundreds of values (which would exceed hypothesis' data budget).
    """
    client = subscribed_client()
    attributes = {f"pad{index}": index for index in range(padding)} | arbitrary
    frames = [
        json.dumps(event(a=added, c=changed)),
        json.dumps(event(a={ROOM: {"s": "1", "a": attributes}})),
        json.dumps(event(c={ROOM: {"+": {"a": attributes}, "-": {"a": list(attributes)}}})),
        json.dumps([event(c={ROOM: {"+": {"a": attributes, "s": "2"}}})] * 3),
        nested(depth),
    ]
    for frame in frames:
        for message in _messages(frame):
            client._handle_safely(message)
    assert set(client._states) <= {ROOM}
    for state in client._states.values():
        assert len(state.attributes) <= MAX_ATTRIBUTES + len(READ_ATTRIBUTES)
