from __future__ import annotations

import asyncio
import base64
import json
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from ovenbird import __version__
from ovenbird.api.app import create_app
from ovenbird.api.auth import (
    ROLE_SCOPE_KEY,
    VIA_SCOPE_KEY,
    FailedAuthLimiter,
    LiveTickets,
    Role,
    Via,
    credentials_match,
    origin_allowed,
)
from ovenbird.api.ws import RECONNECT_CLOSE, Broadcaster, Channel
from ovenbird.config import Settings
from ovenbird.history import HistoryDatabase, Sample, SampleKind, TextSample, open_history
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock
from ovenbird_core import Heartbeat, LwtNotice, Reading, SourceKind

HEALTH_KEYS = {"live", "ready", "version", "api_version", "checks"}
SIGNAL_KEYS = {
    "value",
    "unit",
    "label",
    "age",
    "held",
    "max_age",
    "alive_by",
    "fresh",
    "source",
    "retained",
    "reason",
}


class OkHistory:
    """History stub that accepts samples and reports itself healthy."""

    def offer(self, sample: Sample | TextSample) -> None:
        """Discard the sample."""
        return

    def healthy(self) -> bool:
        """Report a healthy history database."""
        return True

    def starting(self) -> bool:
        """Report that the history database is not starting."""
        return False


class StartingHistory(OkHistory):
    """History stub that reports it is still starting up and not yet healthy."""

    def healthy(self) -> bool:
        """Report an unhealthy history database."""
        return False

    def starting(self) -> bool:
        """Report that the history database is still starting."""
        return True


@pytest.fixture
def clock() -> FakeClock:
    """Provide a controllable fake clock."""
    return FakeClock()


@pytest.fixture
def runtime(clock: FakeClock) -> Runtime:
    """Provide a runtime with a fake clock and a healthy history stub."""
    return Runtime(clock=clock, history=OkHistory())


@pytest.fixture
def settings(make_settings: Callable[..., Settings], tmp_path: Path) -> Settings:
    """Provide settings with a small UI directory and a secret file outside it."""
    ui = tmp_path / "ui"
    (ui / "assets").mkdir(parents=True)
    (ui / "index.html").write_text("<!doctype html><title>ovenbird</title>", encoding="utf-8")
    (ui / "assets" / "app.js").write_text("console.log('ovenbird')", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("do not serve", encoding="utf-8")
    return make_settings()


@pytest.fixture
def client(runtime: Runtime, settings: Settings) -> Iterator[TestClient]:
    """Provide a test client with the app lifespan started."""
    with TestClient(create_app(runtime, settings)) as test_client:
        yield test_client


def reading(clock: FakeClock, signal: str, value: Any, unit: str | None = None) -> Reading:
    """Build a HeishaMon reading for the signal, stamped with the current fake time."""
    return Reading(signal, value, unit, clock(), SourceKind.HEISHAMON)


def feed_pump(runtime: Runtime, clock: FakeClock) -> None:
    """Feed the runtime the readings and link state of a running pump."""
    runtime.apply(reading(clock, "main/Outside_Temp", 3, "°C"))
    runtime.apply(reading(clock, "main/Operating_Mode_State", 0))
    runtime.apply(reading(clock, "main/Compressor_Freq", 42, "Hz"))
    runtime.apply(Heartbeat(clock(), retained=False))
    runtime.apply(LwtNotice(True, clock(), retained=False))


def test_health_shape(client: TestClient, runtime: Runtime, clock: FakeClock) -> None:
    """Health reports the documented keys and follows history and MQTT status changes."""
    body = client.get("/api/v1/health").json()
    assert set(body) == HEALTH_KEYS
    assert body["api_version"] == 1
    assert body["version"] == __version__
    assert body["live"] is True
    assert body["ready"] is False
    assert body["checks"] == {
        "mqtt": "disconnected",
        "heishamon": "dead",
        "ha": "disabled",
        "history": "ok",
        "alarms": "disabled",
        "weather": "disabled",
    }
    runtime.history = StartingHistory()
    assert client.get("/api/v1/health").json()["checks"]["history"] == "starting"
    runtime.history = None
    assert client.get("/api/v1/health").json()["checks"]["history"] == "error"
    runtime.history = OkHistory()
    runtime.mqtt_connected = True
    runtime.apply(Heartbeat(clock(), retained=False))
    body = client.get("/api/v1/health").json()
    assert body["ready"] is True
    assert body["checks"]["heishamon"] == "alive"


def test_snapshot_shape(client: TestClient, runtime: Runtime, clock: FakeClock) -> None:
    """The snapshot endpoint returns the documented keys, signal fields and derived values."""
    feed_pump(runtime, clock)
    clock.advance(12.04)
    body = client.get("/api/v1/snapshot").json()
    assert set(body) == {"at", "heishamon", "links", "signals", "derived", "defrost"}
    assert body["at"].endswith("Z")
    assert body["heishamon"] == {"alive": True, "last_heartbeat_age": 12.0, "lwt": "Online"}
    outside = body["signals"]["main/Outside_Temp"]
    assert set(outside) == SIGNAL_KEYS
    assert outside == {
        "value": 3,
        "unit": "°C",
        "label": None,
        "age": 12.0,
        "held": 12.0,
        "max_age": 330.0,
        "alive_by": None,
        "fresh": True,
        "source": "heishamon",
        "retained": False,
        "reason": None,
    }
    assert body["signals"]["main/Operating_Mode_State"]["label"] == "heat"
    derived = body["derived"]
    assert derived["compressor_running"] == {"value": True, "reason": None}
    assert derived["defrost_active"]["value"] is None
    assert "main/Defrosting_State" in derived["defrost_active"]["reason"]
    assert body["defrost"] == {
        "active": False,
        "mode": None,
        "since": None,
        "inlet_at_start_c": None,
        "outside_at_start_c": None,
        "max_s": None,
    }
    assert derived["heat_delivered_w"]["value"] is None
    assert derived["heat_delivered_w"]["reason"].startswith("missing")


RECORD_ONLY = ("main/Fan1_Motor_Speed", "extra/Heat_Power_Consumption_Extra", "1wire/28ff01")


def feed_record_only(runtime: Runtime, clock: FakeClock) -> None:
    """Feed the runtime HeishaMon signals the controller never reads, and a plain input."""
    for signal in RECORD_ONLY:
        runtime.apply(reading(clock, signal, 12.5))
    runtime.apply(Reading("s0/Watt/1", 300.0, "W", clock(), SourceKind.MQTT))


def test_snapshot_leaves_out_record_only_signals(
    client: TestClient, runtime: Runtime, clock: FakeClock
) -> None:
    """The snapshot holds the control signals; ``all=true`` adds the record-only ones."""
    feed_pump(runtime, clock)
    feed_record_only(runtime, clock)
    trimmed = client.get("/api/v1/snapshot").json()["signals"]
    assert "main/Outside_Temp" in trimmed
    assert "s0/Watt/1" in trimmed
    assert not set(RECORD_ONLY) & set(trimmed)
    full = client.get("/api/v1/snapshot", params={"all": "true"}).json()["signals"]
    assert set(RECORD_ONLY) | set(trimmed) == set(full)
    assert client.get("/api/v1/snapshot", params={"all": "false"}).json()["signals"] == trimmed


def test_websocket_snapshot_leaves_out_record_only_signals(
    runtime: Runtime, settings: Settings, clock: FakeClock
) -> None:
    """The pushed snapshot carries no record-only signal."""
    feed_pump(runtime, clock)
    feed_record_only(runtime, clock)
    with (
        TestClient(create_app(runtime, settings)) as test_client,
        test_client.websocket_connect("/api/v1/ws") as ws,
    ):
        signals = next_of_type(ws, "snapshot")["data"]["signals"]
    assert "main/Outside_Temp" in signals
    assert not set(RECORD_ONLY) & set(signals)


def write_history(path: Path, base: float) -> None:
    """Write ten outside-temperature samples, 30 s apart, to a history database."""
    db = HistoryDatabase(open_history(path))
    samples = [
        Sample("main/Outside_Temp", "°C", SampleKind.NUMBER, base + i * 30, float(i % 4), 330.0)
        for i in range(10)
    ]
    db.write_batch(samples)
    db.close()


def test_history_endpoint(client: TestClient, settings: Settings) -> None:
    """History resamples to the step, pads unknown signals and serves raw points at step 0."""
    base = 1_800_000_000.0
    write_history(settings.history_path, base)
    body = client.get(
        "/api/v1/history",
        params={
            "signals": "main/Outside_Temp,unknown/x",
            "from": "2027-01-15T08:00:00Z",
            "to": "2027-01-15T08:05:00Z",
        },
    ).json()
    assert body["from"] == "2027-01-15T08:00:00Z"
    assert body["to"] == "2027-01-15T08:05:00Z"
    assert body["step"] == 60
    series = body["series"]["main/Outside_Temp"]
    assert series["unit"] == "°C"
    assert [point[0] for point in series["points"]] == [
        f"2027-01-15T08:0{minute}:00Z" for minute in range(5)
    ]
    assert series["points"][0][1] == pytest.approx(0.5)
    assert body["series"]["unknown/x"] == {"unit": None, "points": []}
    raw = client.get(
        "/api/v1/history",
        params={
            "signals": "main/Outside_Temp",
            "from": "2027-01-15T08:00:00Z",
            "step": 0,
            "to": "2027-01-15T08:01:00Z",
        },
    ).json()
    assert raw["series"]["main/Outside_Temp"]["points"] == [
        ["2027-01-15T08:00:00Z", 0.0],
        ["2027-01-15T08:00:30Z", 1.0],
    ]


def test_history_default_window(client: TestClient) -> None:
    """The history endpoint defaults to a one-day window at 60 s resolution."""
    body = client.get("/api/v1/history", params={"signals": "main/Outside_Temp"}).json()
    assert body["step"] == 60
    assert len(body["series"]["main/Outside_Temp"]["points"]) in (1440, 1441)


@pytest.mark.parametrize(
    "params",
    [
        {"signals": ""},
        {"signals": "a", "step": 30},
        {"signals": "a", "from": "yesterday"},
        {"signals": "a", "from": "2027-01-02T00:00:00Z", "to": "2027-01-01T00:00:00Z"},
        {"signals": ",".join(f"s{i}" for i in range(51))},
    ],
)
def test_history_rejects_bad_requests(client: TestClient, params: dict[str, Any]) -> None:
    """The history endpoint answers 400 for malformed or out-of-range requests."""
    assert client.get("/api/v1/history", params=params).status_code == 400


def test_static_ui_and_spa_fallback(client: TestClient) -> None:
    """The UI is served uncached, unknown routes fall back to the index and traversal is refused."""
    index = client.get("/")
    assert index.status_code == 200
    assert "ovenbird" in index.text
    assert index.headers["cache-control"] == "no-cache"
    assert client.get("/history/today").text == index.text
    script = client.get("/assets/app.js")
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert client.get("/assets/missing.js").status_code == 404
    assert client.get("/%2e%2e/secret.txt").status_code == 404
    assert "do not serve" not in client.get("/..%2fsecret.txt").text
    api_404 = client.get("/api/v1/nope")
    assert api_404.status_code == 404
    assert api_404.json() == {"detail": "Not Found"}
    assert client.get("/docs").text == index.text


def test_without_ui_dir_is_404(
    runtime: Runtime, make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    """Without a UI directory the root is 404 while the API keeps working."""
    settings = make_settings(ui_dir=tmp_path / "absent")
    with TestClient(create_app(runtime, settings)) as test_client:
        assert test_client.get("/").status_code == 404
        assert test_client.get("/api/v1/health").status_code == 200


def basic(user: str, password: str) -> dict[str, str]:
    """Build a Basic authorization header for the credentials."""
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_basic_auth_on_everything_but_health(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """With a password set, everything but health, websocket included, needs Basic credentials."""
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    with TestClient(create_app(runtime, secured)) as test_client:
        assert test_client.get("/api/v1/health").status_code == 200
        for path in ("/api/v1/snapshot", "/api/v1/history?signals=a", "/", "/assets/app.js"):
            response = test_client.get(path)
            assert response.status_code == 401, path
            assert response.headers["www-authenticate"].startswith("Basic")
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("admin", "wrong")).status_code == 401
        )
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("root", "pw-123")).status_code == 401
        )
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("admin", "pw-123")).status_code == 200
        )
        assert test_client.get("/", headers=basic("admin", "pw-123")).status_code == 200
        with pytest.raises(WebSocketDisconnect), test_client.websocket_connect("/api/v1/ws") as ws:
            ws.receive_json()
        with test_client.websocket_connect("/api/v1/ws", headers=basic("admin", "pw-123")) as ws:
            assert ws.receive_json()["type"] == "snapshot"


REQUEST_HEADERS = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}


def get_ticket(client: TestClient, headers: dict[str, str]) -> str:
    """Request a live-connection ticket and return it after checking it is not cacheable."""
    response = client.post("/api/v1/live/ticket", headers={**REQUEST_HEADERS, **headers})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    return cast(str, response.json()["ticket"])


def test_live_connection_opens_with_a_single_use_pass(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """A live ticket opens one websocket connection and is refused when reused or made up."""
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    with TestClient(create_app(runtime, secured)) as test_client:
        assert test_client.post("/api/v1/live/ticket", headers=REQUEST_HEADERS).status_code == 401
        assert (
            test_client.post("/api/v1/live/ticket", headers=basic("admin", "pw-123")).status_code
            == 415
        )
        ticket = get_ticket(test_client, basic("admin", "pw-123"))
        with test_client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
            assert ws.receive_json()["type"] == "snapshot"
        with (
            pytest.raises(WebSocketDisconnect),
            test_client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws,
        ):
            ws.receive_json()
        with (
            pytest.raises(WebSocketDisconnect),
            test_client.websocket_connect("/api/v1/ws?ticket=made-up") as ws,
        ):
            ws.receive_json()
        stale = get_ticket(test_client, basic("admin", "pw-123"))
        with test_client.websocket_connect(
            f"/api/v1/ws?ticket={stale}x", headers=basic("admin", "pw-123")
        ) as ws:
            assert ws.receive_json()["type"] == "snapshot"


def test_live_pass_does_not_skip_the_origin_check(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """A valid live ticket does not bypass the websocket origin check."""
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    with TestClient(create_app(runtime, secured)) as test_client:
        ticket = get_ticket(test_client, basic("admin", "pw-123"))
        with (
            pytest.raises(WebSocketDisconnect),
            test_client.websocket_connect(
                f"/api/v1/ws?ticket={ticket}", headers={"Origin": "http://evil.example"}
            ) as ws,
        ):
            ws.receive_json()


def test_live_passes_expire_are_single_use_and_bounded() -> None:
    """Live tickets expire, work once and the oldest is dropped beyond capacity."""
    clock = FakeClock(1000.0)
    passes = LiveTickets(ttl=30.0, capacity=2, clock=lambda: clock.t)
    first = passes.issue(Role.ADMIN)
    assert passes.redeem(first) is Role.ADMIN
    assert passes.redeem(first) is None
    late = passes.issue(Role.READ)
    clock.advance(30.0)
    assert passes.redeem(late) is None
    a, b, c = passes.issue(Role.READ), passes.issue(Role.OPERATE), passes.issue(Role.ADMIN)
    assert passes.redeem(a) is None
    assert passes.redeem(b) is Role.OPERATE
    assert passes.redeem(c) is Role.ADMIN
    assert passes.redeem(None) is None
    assert passes.redeem("") is None


def test_tab_icons_need_no_login(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """Tab icons are served without login but other files stay protected."""
    (settings.ui_dir / "favicon.svg").write_text("<svg/>")
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    with TestClient(create_app(runtime, secured)) as test_client:
        assert test_client.get("/favicon.svg").status_code == 200
        assert test_client.get("/favicon.ico").status_code != 401
        assert test_client.get("/favicon.svg.map").status_code == 401


@pytest.mark.parametrize(
    ("destination", "prompts"),
    [
        (None, True),
        ("document", True),
        ("empty", True),
        ("script", True),
        ("image", False),
        ("font", False),
        ("websocket", False),
    ],
)
def test_background_loads_do_not_prompt_for_the_login(
    runtime: Runtime,
    make_settings: Callable[..., Settings],
    settings: Settings,
    destination: str | None,
    prompts: bool,
) -> None:
    """A 401 prompts for login only for documents, scripts and fetches, not images or fonts."""
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    headers = {"Sec-Fetch-Dest": destination} if destination else {}
    with TestClient(create_app(runtime, secured)) as test_client:
        response = test_client.get("/assets/app.js", headers=headers)
    assert response.status_code == 401
    assert ("www-authenticate" in response.headers) is prompts


def test_ingress_trusts_only_the_supervisor_address(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """In ingress mode only the supervisor address is trusted without credentials."""
    ingress = make_settings(ingress=True, admin_password="pw-123", ui_dir=settings.ui_dir)
    for address, expected in (("172.30.32.2", 200), ("192.168.1.20", 401)):
        with TestClient(create_app(runtime, ingress), client=(address, 50000)) as test_client:
            assert test_client.get("/api/v1/snapshot").status_code == expected, address
            assert test_client.get("/").status_code == expected, address
            assert test_client.get("/api/v1/health").status_code == 200
    with TestClient(create_app(runtime, ingress), client=("192.168.1.20", 50000)) as test_client:
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("admin", "pw-123")).status_code == 200
        )


def test_ingress_without_password_rejects_other_sources(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """Ingress without a password rejects other sources, even with an empty password."""
    ingress = make_settings(ingress=True, ui_dir=settings.ui_dir)
    with TestClient(create_app(runtime, ingress), client=("192.168.1.20", 50000)) as test_client:
        assert test_client.get("/api/v1/snapshot").status_code == 401
        headers = basic("admin", "")
        assert test_client.get("/api/v1/snapshot", headers=headers).status_code == 401
    trusted = TestClient(create_app(runtime, ingress), client=("172.30.32.2", 50000))
    with trusted as test_client, test_client.websocket_connect("/api/v1/ws") as ws:
        assert ws.receive_json()["type"] == "snapshot"


@pytest.mark.parametrize(
    "header",
    [None, b"Bearer x", b"Basic !!!", b"Basic " + base64.b64encode(b"no-colon")],
)
def test_credentials_match_rejects_malformed(header: bytes | None) -> None:
    """Missing or malformed Authorization headers never match the credentials."""
    assert credentials_match(header, "admin", "pw") is False


def test_websocket_initial_messages_and_coalescing(
    runtime: Runtime, settings: Settings, clock: FakeClock
) -> None:
    """A websocket client gets snapshot and health first, then only the latest updates."""
    broadcaster = Broadcaster(runtime, snapshot_interval=0.3, health_interval=0.05)
    app = create_app(runtime, settings, broadcaster=broadcaster)
    with TestClient(app) as test_client, test_client.websocket_connect("/api/v1/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "snapshot"
        assert set(first["data"]) == {
            "at",
            "heishamon",
            "links",
            "signals",
            "derived",
            "defrost",
        }
        assert ws.receive_json()["type"] == "health"
        for value in range(1, 6):
            runtime.apply(reading(clock, "main/Outside_Temp", value, "°C"))
        snapshot = next_of_type(ws, "snapshot")
        assert snapshot["data"]["signals"]["main/Outside_Temp"]["value"] == 5
        runtime.apply(reading(clock, "main/Outside_Temp", 6, "°C"))
        snapshot = next_of_type(ws, "snapshot")
        assert snapshot["data"]["signals"]["main/Outside_Temp"]["value"] == 6
        runtime.mqtt_connected = True
        health = next_of_type(ws, "health")
        assert health["data"]["checks"]["mqtt"] == "connected"


def next_of_type(ws: Any, kind: str) -> dict[str, Any]:
    """Return the next websocket message of the given type, failing after five seconds."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        message: dict[str, Any] = ws.receive_json()
        if message["type"] == kind:
            return message
    raise AssertionError(f"no {kind} message")


async def test_channel_coalesces_per_type_and_flags_slow_clients() -> None:
    """A channel keeps the latest message per type and flags clients that overflow as slow."""
    channel = Channel(max_overwrites=3)
    assert channel.offer("snapshot", "s1")
    assert channel.offer("health", "h1")
    assert channel.offer("snapshot", "s2")
    assert await channel.take() == ["s2", "h1"]
    assert channel.overwrites == 0
    channel.offer("snapshot", "a")
    channel.offer("snapshot", "b")
    channel.offer("snapshot", "c")
    assert not channel.offer("snapshot", "d")
    assert channel.slow


class StuckWebSocket:
    """Websocket stand-in whose sends never complete."""

    def __init__(self) -> None:
        """Create a socket with no close code and no sent messages."""
        self.closed_with: int | None = None
        self.sent: list[str] = []
        self.client: Any = SimpleNamespace(host="10.0.0.1", port=1)
        self.scope: dict[str, Any] = {}

    async def accept(self) -> None:
        """Accept the connection."""
        return

    async def send_text(self, text: str) -> None:
        """Record the text and then block forever."""
        self.sent.append(text)
        await asyncio.Event().wait()

    async def receive(self) -> dict[str, Any]:
        """Block forever."""
        await asyncio.Event().wait()
        return {}

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        """Record the close code."""
        self.closed_with = code


async def test_slow_client_is_disconnected(runtime: Runtime) -> None:
    """A client whose send blocks is disconnected with code 1013 and counted as slow."""
    broadcaster = Broadcaster(runtime, send_timeout=0.05)
    socket = StuckWebSocket()
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, socket)), 2)
    assert socket.closed_with == 1013
    assert broadcaster.disconnected_slow == 1
    assert broadcaster.channels == set()
    assert json.loads(socket.sent[0])["type"] == "snapshot"


async def test_too_many_clients_are_refused(runtime: Runtime) -> None:
    """Clients beyond the maximum are closed with 1013 before receiving anything."""
    broadcaster = Broadcaster(runtime, max_clients=0)
    socket = StuckWebSocket()
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, socket)), 2)
    assert socket.closed_with == 1013
    assert socket.sent == []


def _stuck(host: str, role: Role | None = None, via: Via | None = None) -> StuckWebSocket:
    """Return a stuck socket from ``host`` carrying the role the middleware would stamp."""
    socket = StuckWebSocket()
    socket.client = SimpleNamespace(host=host, port=1)
    if role is not None:
        socket.scope[ROLE_SCOPE_KEY] = role
    if via is not None:
        socket.scope[VIA_SCOPE_KEY] = via
    return socket


async def _serve_all(
    broadcaster: Broadcaster, sockets: list[StuckWebSocket]
) -> list[asyncio.Task[None]]:
    """Start serving every socket and let the tasks reach their first wait."""
    tasks = [asyncio.create_task(broadcaster.serve(cast(WebSocket, s))) for s in sockets]
    await asyncio.sleep(0.05)
    return tasks


async def _stop_all(tasks: list[asyncio.Task[None]]) -> None:
    """Cancel serving tasks and wait for them to finish."""
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


async def test_ninth_connection_from_one_source_is_refused(runtime: Runtime) -> None:
    """One source may hold at most eight connections."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck("10.0.0.9") for _ in range(8)]
    tasks = await _serve_all(broadcaster, held)
    ninth = _stuck("10.0.0.9")
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, ninth)), 2)
    assert ninth.closed_with == 1013
    other = _stuck("10.0.0.10")
    tasks += await _serve_all(broadcaster, [other])
    assert other.closed_with is None
    await _stop_all(tasks)


async def test_admin_keeps_reserved_slots(runtime: Runtime) -> None:
    """Non-admin clients leave four slots free for admins."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck(f"10.0.1.{i}", Role.OPERATE) for i in range(28)]
    tasks = await _serve_all(broadcaster, held)
    assert all(s.closed_with is None for s in held)
    extra = _stuck("10.0.2.1", Role.OPERATE)
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, extra)), 2)
    assert extra.closed_with == 1013
    admin = _stuck("10.0.2.2", Role.ADMIN)
    tasks += await _serve_all(broadcaster, [admin])
    assert admin.closed_with is None
    assert len(broadcaster.channels) == 29
    await _stop_all(tasks)


async def test_admins_from_one_source_are_bounded_only_by_the_global_cap(
    runtime: Runtime,
) -> None:
    """Admins behind one proxy address are not held to the per-source cap."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck("172.30.32.2", Role.ADMIN) for _ in range(12)]
    tasks = await _serve_all(broadcaster, held)
    assert all(s.closed_with is None for s in held)
    await _stop_all(tasks)


async def test_ninth_operate_connection_from_one_source_is_refused(runtime: Runtime) -> None:
    """The per-source cap still holds for the operate role."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck("10.0.0.9", Role.OPERATE) for _ in range(8)]
    tasks = await _serve_all(broadcaster, held)
    ninth = _stuck("10.0.0.9", Role.OPERATE)
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, ninth)), 2)
    assert ninth.closed_with == 1013
    await _stop_all(tasks)


async def test_read_clients_leave_slots_for_operate(runtime: Runtime) -> None:
    """The read role leaves four slots for operate besides the four admin slots (#17)."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck(f"10.0.3.{i}", Role.READ) for i in range(24)]
    tasks = await _serve_all(broadcaster, held)
    assert all(s.closed_with is None for s in held)
    extra = _stuck("10.0.4.1", Role.READ)
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, extra)), 2)
    assert extra.closed_with == 1013
    operate = _stuck("10.0.4.2", Role.OPERATE)
    tasks += await _serve_all(broadcaster, [operate])
    assert operate.closed_with is None
    await _stop_all(tasks)


async def test_one_token_holds_at_most_eight_connections(runtime: Runtime) -> None:
    """A bearer token is one principal however many addresses it connects from (#17)."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck(f"10.0.5.{i}", Role.READ, Via.TOKEN) for i in range(8)]
    tasks = await _serve_all(broadcaster, held)
    assert all(s.closed_with is None for s in held)
    ninth = _stuck("10.0.5.99", Role.READ, Via.TOKEN)
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, ninth)), 2)
    assert ninth.closed_with == 1013
    anonymous = _stuck("10.0.5.100", Role.READ)
    tasks += await _serve_all(broadcaster, [anonymous])
    assert anonymous.closed_with is None
    await _stop_all(tasks)


async def test_open_access_admins_keep_the_per_source_cap(runtime: Runtime) -> None:
    """With authentication off one LAN address cannot take every slot."""
    broadcaster = Broadcaster(runtime)
    held = [_stuck("192.168.1.5", Role.ADMIN, Via.OPEN) for _ in range(8)]
    tasks = await _serve_all(broadcaster, held)
    ninth = _stuck("192.168.1.5", Role.ADMIN, Via.OPEN)
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, ninth)), 2)
    assert ninth.closed_with == 1013
    await _stop_all(tasks)


async def test_a_connection_is_closed_after_its_lifetime(runtime: Runtime) -> None:
    """A connection ends with the reconnect code after its lifetime and frees its slots."""
    broadcaster = Broadcaster(runtime, max_lifetime=0.05, jitter=lambda: 0.0)
    socket = _stuck("10.0.6.1", Role.READ, Via.TOKEN)
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, socket)), 2)
    assert socket.closed_with == RECONNECT_CLOSE == 4000
    assert broadcaster.channels == set()
    assert broadcaster._per_source == {}
    assert broadcaster._per_principal == {}
    assert broadcaster.disconnected_slow == 0


async def test_a_failing_first_snapshot_releases_the_source_slot(
    runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A snapshot that raises leaves no per-source count behind."""
    broadcaster = Broadcaster(runtime)

    def broken(now: Any = None) -> Any:
        """Raise like a failing runtime."""
        raise RuntimeError("snapshot failed")

    monkeypatch.setattr(runtime, "snapshot", broken)
    with pytest.raises(RuntimeError):
        await broadcaster.serve(cast(WebSocket, _stuck("10.0.0.9", Role.OPERATE)))
    assert broadcaster._per_source == {}
    assert broadcaster.channels == set()


class VanishingWebSocket(StuckWebSocket):
    """Websocket stand-in whose sends raise as if the client had disappeared."""

    async def send_text(self, text: str) -> None:
        """Raise as if the client had gone away."""
        raise RuntimeError("client went away")


async def test_client_failing_mid_send_is_dropped_quietly(runtime: Runtime) -> None:
    """A client that fails while being sent to is dropped without counting as slow."""
    broadcaster = Broadcaster(runtime)
    socket = VanishingWebSocket()
    await asyncio.wait_for(broadcaster.serve(cast(WebSocket, socket)), 2)
    assert broadcaster.channels == set()
    assert broadcaster.disconnected_slow == 0


def test_websocket_origin_check(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """Websockets need a same-host, allow-listed or absent origin; plain HTTP ignores Origin."""
    configured = make_settings(
        ui_dir=settings.ui_dir, http_allowed_origins="https://ha.example:8123"
    )
    with TestClient(create_app(runtime, configured)) as test_client:
        for origin in ("http://127.0.0.1", "http://127.0.0.1:80", "https://ha.example:8123"):
            with test_client.websocket_connect("/api/v1/ws", headers={"Origin": origin}) as ws:
                assert ws.receive_json()["type"] == "snapshot", origin
        with test_client.websocket_connect("/api/v1/ws") as ws:
            assert ws.receive_json()["type"] == "snapshot"
        for origin in (
            "https://evil.example",
            "http://127.0.0.1:8099",
            "null",
            "https://ha.example",
        ):
            with (
                pytest.raises(WebSocketDisconnect) as excinfo,
                test_client.websocket_connect("/api/v1/ws", headers={"Origin": origin}) as ws,
            ):
                ws.receive_json()
            assert excinfo.value.code == 1008, origin
        assert (
            test_client.get(
                "/api/v1/snapshot", headers={"Origin": "https://evil.example"}
            ).status_code
            == 200
        )


def test_websocket_origin_check_trusts_ingress(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """The ingress source may connect with a foreign origin."""
    ingress = make_settings(ingress=True, ui_dir=settings.ui_dir)
    trusted = TestClient(create_app(runtime, ingress), client=("172.30.32.2", 50000))
    headers = {"Origin": "https://homeassistant.local:8123"}
    with trusted as test_client, test_client.websocket_connect("/api/v1/ws", headers=headers) as ws:
        assert ws.receive_json()["type"] == "snapshot"


@pytest.mark.parametrize(
    ("origin", "host", "allowed"),
    [
        ("http://ha.local:8099", "ha.local:8099", True),
        ("https://ha.local", "ha.local:443", False),
        ("https://ha.local", "ha.local", False),
        ("http://[::1]:8099", "[::1]:8099", True),
        ("http://ha.local:8099", "ha.local:8100", False),
        ("http://ha.local:8099", None, False),
        ("file://", "ha.local", False),
        ("http://ha.local:notaport", "ha.local", False),
    ],
)
def test_origin_allowed(origin: str, host: str | None, allowed: bool) -> None:
    """An origin is allowed only if scheme-less host and port match the request host."""
    assert origin_allowed(origin, host, frozenset()) is allowed


@pytest.mark.parametrize(
    ("origin", "host", "scheme", "allowed"),
    [
        ("https://ha.local", "ha.local", "wss", True),
        ("https://ha.local:443", "ha.local:443", "https", True),
        ("http://ha.local", "ha.local", "wss", False),
        ("https://ha.local", "ha.local", "ws", False),
        ("https://ha.local:8099", "ha.local:8099", "ws", False),
        ("http://ha.local:8099", "ha.local:8099", "ws", True),
    ],
)
def test_origin_allowed_compares_scheme(origin: str, host: str, scheme: str, allowed: bool) -> None:
    """The origin scheme must match the request scheme (http with ws, https with wss)."""
    assert origin_allowed(origin, host, frozenset(), scheme) is allowed


def test_websocket_origin_check_refuses_https_origin_on_plain_request(
    runtime: Runtime, settings: Settings
) -> None:
    """An https origin on a plain-http request is refused with code 1008."""
    with TestClient(create_app(runtime, settings)) as test_client:
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            test_client.websocket_connect(
                "/api/v1/ws", headers={"Origin": "https://127.0.0.1"}
            ) as ws,
        ):
            ws.receive_json()
        assert excinfo.value.code == 1008


def test_lockout_is_per_source_and_username(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """Failed logins lock out per source and username, so another username is unaffected."""
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    with TestClient(create_app(runtime, secured)) as test_client:
        for _ in range(12):
            test_client.get("/api/v1/snapshot", headers=basic("root", "guess"))
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("root", "guess")).status_code == 429
        )
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("admin", "pw-123")).status_code == 200
        )
        for _ in range(12):
            test_client.get("/api/v1/snapshot", headers=basic("admin", "guess"))
        assert (
            test_client.get("/api/v1/snapshot", headers=basic("admin", "guess")).status_code == 429
        )


def test_limiter_keys_are_independent() -> None:
    """Failures of one key do not lock out other keys."""
    limiter = FailedAuthLimiter(free_attempts=0, max_sources=3)
    limiter.failure(("1.2.3.4", "root"))
    assert limiter.retry_after(("1.2.3.4", "root")) > 0
    assert limiter.retry_after(("1.2.3.4", "admin")) == 0
    assert limiter.retry_after(("5.6.7.8", "root")) == 0


def test_limiter_backs_off_exponentially_and_forgets() -> None:
    """Lockout starts after free attempts, doubles to a cap and resets after quiet or success."""
    now = {"t": 0.0}
    limiter = FailedAuthLimiter(
        free_attempts=2,
        base_lockout=1.0,
        max_lockout=8.0,
        forget_after=100.0,
        clock=lambda: now["t"],
    )
    limiter.failure("a")
    assert limiter.retry_after("a") == 0
    limiter.failure("a")
    assert limiter.retry_after("a") == 1.0
    limiter.failure("a")
    assert limiter.retry_after("a") == 2.0
    for _ in range(10):
        limiter.failure("a")
    assert limiter.retry_after("a") == 8.0
    assert limiter.retry_after("b") == 0
    now["t"] = 8.0
    assert limiter.retry_after("a") == 0
    now["t"] = 200.0
    limiter.failure("a")
    assert limiter.retry_after("a") == 0
    limiter.success("a")
    limiter.failure("a")
    assert limiter.retry_after("a") == 0


def test_limiter_bounds_tracked_sources() -> None:
    """The limiter tracks at most its maximum; locked keys are kept, new ones not tracked."""
    limiter = FailedAuthLimiter(free_attempts=0, max_sources=3)
    for index in range(10):
        limiter.failure(f"10.0.0.{index}")
    assert len(limiter) == 3
    assert limiter.retry_after("10.0.0.0") > 0
    assert limiter.retry_after("10.0.0.9") == 0


def test_failed_logins_are_rate_limited(
    runtime: Runtime, make_settings: Callable[..., Settings], settings: Settings
) -> None:
    """Repeated failed logins lock a source out, websockets included, but not other sources."""
    secured = make_settings(http_host="0.0.0.0", admin_password="pw-123", ui_dir=settings.ui_dir)
    app = create_app(runtime, secured)
    with TestClient(app, client=("10.1.1.1", 4000)) as test_client:
        for _ in range(5):
            response = test_client.get("/api/v1/snapshot", headers=basic("admin", "guess"))
            assert response.status_code == 401
        locked = test_client.get("/api/v1/snapshot", headers=basic("admin", "pw-123"))
        assert locked.status_code == 429
        assert int(locked.headers["retry-after"]) >= 1
        assert test_client.get("/api/v1/snapshot").status_code == 401
        assert test_client.get("/api/v1/health").status_code == 200
        with (
            pytest.raises(WebSocketDisconnect) as excinfo,
            test_client.websocket_connect("/api/v1/ws", headers=basic("admin", "pw-123")) as ws,
        ):
            ws.receive_json()
        assert excinfo.value.code == 1008
    with TestClient(app, client=("10.1.1.2", 4000)) as other:
        assert other.get("/api/v1/snapshot", headers=basic("admin", "pw-123")).status_code == 200
