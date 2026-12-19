"""HeishaMon board health: rates, restarts, LWT days, alarms, address, settings page and API."""

from __future__ import annotations

import base64
import sqlite3
import urllib.error
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.control.alarms import AlarmBoard, AlarmCode
from ovenbird.history import open_history
from ovenbird.insight.lifetime import lifetime_totals
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.system.about import record_start
from ovenbird.system.board import BoardLimits, BoardWatch
from ovenbird.system.boardalarms import (
    BOARD_CODES,
    apply_findings,
    board_alarm_hook,
    board_findings,
)
from ovenbird.system.boardsettings import MAX_BYTES, BoardSettingsReader, parse_options
from ovenbird.system.facts import Facts
from ovenbird.system.settings import normalise_host
from ovenbird.testing import FakeClock
from ovenbird.trial.supervision import Supervision
from ovenbird_core import Heartbeat, Instant, LwtNotice

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=UTC).timestamp()
ADMIN = "pw-123"


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after :data:`T0`."""
    return Instant(T0 + seconds, datetime.fromtimestamp(T0 + seconds, UTC))


def beat(seconds: float, **fields: Any) -> Heartbeat:
    """Build a live heartbeat with healthy defaults at ``seconds``."""
    values: dict[str, Any] = {
        "uptime_s": 10_000.0 + seconds,
        "total_reads": 1000 + int(seconds / 2),
        "good_reads": 1000 + int(seconds / 2),
        "bad_crc_reads": 0,
        "bad_header_reads": 0,
        "too_short_reads": 0,
        "too_long_reads": 0,
        "timeout_reads": 0,
        "mqtt_reconnects": 3,
        "free_heap_bytes": 30_000,
        "wifi_pct": -1,
        "version": "v4.2.1",
        "board": "ESP32",
    }
    values.update(fields)
    return Heartbeat(at(seconds), False, **values)


def run_hour(watch: BoardWatch, **per_step: Any) -> None:
    """Feed a heartbeat per minute for an hour, the counters in ``per_step`` growing per minute."""
    for minute in range(61):
        fields = {
            name: 1000 + int(step * minute) if name != "good_reads" else None
            for name, step in per_step.items()
        }
        reads = per_step.get("total_reads", 30)
        bad = sum(per_step.get(kind, 0) for kind in ("bad_crc_reads", "timeout_reads"))
        fields["total_reads"] = 1000 + int(reads * minute)
        fields["good_reads"] = 1000 + int((reads - bad) * minute)
        watch.observe(beat(minute * 60.0, **{k: v for k, v in fields.items() if v is not None}))


def test_one_sample_per_minute_and_rates_from_differences() -> None:
    """Counter samples are kept once a minute; the rate is bad reads over all reads."""
    watch = BoardWatch()
    kept = [watch.observe(beat(second)) for second in range(0, 130, 10)]
    assert kept.count(True) == 3
    watch = BoardWatch()
    run_hour(watch, total_reads=30, bad_crc_reads=3, timeout_reads=0)
    rates = watch.read_rates()
    assert rates is not None
    assert rates.reads == 1800
    assert rates.error_pct == pytest.approx(10.0)
    assert rates.kinds["bad_crc_reads"] == pytest.approx(10.0)
    assert rates.kinds["timeout_reads"] == 0.0


def test_too_few_reads_give_no_rate() -> None:
    """A window with fewer than 50 reads has no rate."""
    watch = BoardWatch()
    watch.observe(beat(0, total_reads=100, good_reads=100))
    watch.observe(beat(60, total_reads=110, good_reads=100))
    assert watch.read_rates() is None


def test_a_board_restart_empties_the_counter_history() -> None:
    """Uptime going back resets the samples; the counters start from zero again."""
    watch = BoardWatch()
    watch.observe(beat(0))
    watch.observe(beat(60, total_reads=5000, good_reads=5000))
    watch.observe(beat(120, uptime_s=30.0, total_reads=10, good_reads=10, mqtt_reconnects=0))
    assert watch.restarts == 1
    assert watch.read_rates() is None
    assert watch.reconnects() is None
    watch.observe(beat(180, uptime_s=90.0, total_reads=400, good_reads=400, mqtt_reconnects=2))
    assert watch.reconnects() == 2
    assert watch.read_rates() is not None


def test_a_counter_going_down_is_a_restart_too() -> None:
    """A lower reconnect or read counter also means the board started over."""
    watch = BoardWatch()
    watch.observe(beat(0, uptime_s=None))
    watch.observe(beat(60, uptime_s=None, total_reads=10, good_reads=10))
    assert watch.restarts == 1


def test_retained_heartbeats_are_ignored() -> None:
    """A retained stats message never changes the board numbers."""
    watch = BoardWatch()
    assert watch.observe(Heartbeat(at(0), True, uptime_s=5.0)) is False
    assert watch.latest is None


def test_offline_notices_are_counted_per_local_day() -> None:
    """Only live Offline notices count, on their local day, kept across a new watch."""
    facts = Facts()
    watch = BoardWatch()
    watch.attach(facts, lambda: "Europe/Amsterdam")
    late = Instant(1.0, datetime(2026, 12, 1, 23, 30, tzinfo=UTC))
    watch.observe(LwtNotice(False, late, False))
    watch.observe(LwtNotice(False, at(10), False))
    watch.observe(LwtNotice(True, at(20), False))
    watch.observe(LwtNotice(False, at(30), True))
    again = BoardWatch()
    again.attach(facts, lambda: "Europe/Amsterdam")
    days = {row["date"]: row["count"] for row in again.offline_days(date(2026, 12, 2), 3)}
    assert days == {"2026-11-30": 0, "2026-12-01": 1, "2026-12-02": 1}


def test_offline_days_are_pruned() -> None:
    """Days older than 60 are dropped when a new one is counted."""
    facts = Facts()
    facts.set("heishamon_lwt_days", {"2026-01-01": 4, "2026-11-30": 2})
    watch = BoardWatch()
    watch.attach(facts, lambda: "UTC")
    watch.observe(LwtNotice(False, at(0), False))
    assert set(facts.get("heishamon_lwt_days")) == {"2026-11-30", "2026-12-01"}


def findings(watch: BoardWatch, active: set[AlarmCode] | None = None, **limits: Any) -> Any:
    """Evaluate the board alarms with the default limits changed by ``limits``."""
    return board_findings(watch, BoardLimits(**limits), lambda code: code in (active or set()))


def test_read_error_alarm_and_its_hysteresis() -> None:
    """The read-error alarm raises above the limit and clears only below half of it."""
    watch = BoardWatch()
    run_hour(watch, total_reads=30, bad_crc_reads=3)
    raised = findings(watch)[AlarmCode.HEISHAMON_READ_ERRORS]
    assert raised is not None
    assert "10.0 %" in raised[0]
    mild = BoardWatch()
    run_hour(mild, total_reads=30, bad_crc_reads=1)
    assert findings(mild)[AlarmCode.HEISHAMON_READ_ERRORS] is None
    assert findings(mild, {AlarmCode.HEISHAMON_READ_ERRORS})[AlarmCode.HEISHAMON_READ_ERRORS]
    assert (
        findings(mild, {AlarmCode.HEISHAMON_READ_ERRORS}, read_error_pct_max=8.0)[
            AlarmCode.HEISHAMON_READ_ERRORS
        ]
        is None
    )


def test_reconnect_burst_low_heap_and_weak_wifi() -> None:
    """The other three alarms follow their limits; a wired board never has a weak signal."""
    watch = BoardWatch()
    for minute in range(61):
        watch.observe(
            beat(minute * 60.0, mqtt_reconnects=3 + minute // 8, free_heap_bytes=4000, wifi_pct=10)
        )
    result = findings(watch)
    assert result[AlarmCode.HEISHAMON_RECONNECTS] is not None
    assert result[AlarmCode.HEISHAMON_LOW_HEAP] is not None
    assert result[AlarmCode.HEISHAMON_WEAK_WIFI] is not None
    assert findings(watch, free_heap_min_bytes=3000)[AlarmCode.HEISHAMON_LOW_HEAP] is None
    wired = BoardWatch()
    wired.observe(beat(0, wifi_pct=-1))
    assert findings(wired)[AlarmCode.HEISHAMON_WEAK_WIFI] is None
    healed = BoardWatch()
    healed.observe(beat(0, wifi_pct=28))
    assert findings(healed)[AlarmCode.HEISHAMON_WEAK_WIFI] is None
    assert findings(healed, {AlarmCode.HEISHAMON_WEAK_WIFI})[AlarmCode.HEISHAMON_WEAK_WIFI]


def test_alarms_off_or_board_unknown_find_nothing() -> None:
    """A disabled switch and a silent board produce no findings."""
    watch = BoardWatch()
    assert set(findings(watch).values()) == {None}
    run_hour(watch, total_reads=30, bad_crc_reads=3)
    assert set(findings(watch, enabled=False).values()) == {None}


def test_the_hook_raises_and_clears_on_the_board() -> None:
    """The hook raises an alarm with its detail and clears it when the number recovers."""
    alarms = AlarmBoard()
    watch = BoardWatch()
    limits = BoardLimits()
    hook = board_alarm_hook(watch, alarms, lambda: at(120), lambda: limits)
    for second in (0, 60, 120):
        watch.observe(beat(second, free_heap_bytes=5000))
        hook(None)
    assert alarms.is_active(AlarmCode.HEISHAMON_LOW_HEAP)
    alarm = alarms.get(AlarmCode.HEISHAMON_LOW_HEAP)
    assert alarm is not None
    assert alarm.detail["free_heap_bytes"] == 5000
    watch.observe(beat(180, free_heap_bytes=40_000))
    hook(None)
    assert not alarms.is_active(AlarmCode.HEISHAMON_LOW_HEAP)
    apply_findings(alarms, dict.fromkeys(BOARD_CODES), at(0))
    assert alarms.active() == ()


@pytest.mark.parametrize(
    ("entered", "expected"),
    [
        ("heishamon.local", "http://heishamon.local"),
        ("192.168.1.20:8080", "http://192.168.1.20:8080"),
        ("HTTPS://Board.LAN/", "https://board.lan"),
        ("http://[fd00::5]:81", "http://[fd00::5]:81"),
    ],
)
def test_the_board_address_is_normalised(entered: str, expected: str) -> None:
    """Hosts, host:port and http(s) URLs are reduced to scheme, host and port."""
    assert normalise_host(entered) == expected


@pytest.mark.parametrize(
    "entered",
    [
        "ftp://board",
        "http://user:pw@board",
        "http://board/path",
        "http://board?x=1",
        "http://169.254.169.254",
        "http://0.0.0.0",
        "http://224.0.0.1",
        "http://bo ard",
        "http://board:99999",
        "http://",
    ],
)
def test_unsafe_board_addresses_are_refused(entered: str) -> None:
    """Credentials, paths, odd schemes, metadata and unspecified addresses are refused."""
    with pytest.raises(ValueError, match=r"heishamon_host|."):
        normalise_host(entered)


def test_the_settings_page_keeps_only_the_options() -> None:
    """Only the allowlisted on/off options survive; secrets are never read out."""
    body = (
        b'{"wifi_password":"x","mqtt_password":"y","listenonly":"enabled","use_1wire":"disabled",'
        b'"opentherm":"enabled","wifi_ssid":"home","use_s0":"maybe"}'
    )
    assert parse_options(body) == {"listenonly": True, "use_1wire": False, "opentherm": True}
    with pytest.raises(ValueError, match="not an object"):
        parse_options(b"[1]")


def test_the_reader_answers_every_failure_and_caches() -> None:
    """Failures are answers, an unset host is not fetched and a result is cached 30 s."""
    calls: list[str] = []

    def fetch_ok(url: str, timeout: float, limit: int) -> bytes:
        """Answer with one option and note the URL."""
        calls.append(url)
        return b'{"listenonly":"enabled"}'

    reader = BoardSettingsReader(fetch_ok)
    assert reader.read(None, 0.0)["configured"] is False
    assert calls == []
    first = reader.read("http://board", 0.0)
    assert first["ok"]
    assert first["options"] == {"listenonly": True}
    assert calls == ["http://board/getsettings"]
    reader.read("http://board", 10.0)
    assert len(calls) == 1
    reader.read("http://board", 31.0)
    assert len(calls) == 2

    def failing(error: Exception) -> Callable[[str, float, int], bytes]:
        """Return a fetch that raises ``error``."""

        def fetch(url: str, timeout: float, limit: int) -> bytes:
            """Raise the error."""
            raise error

        return fetch

    cases = [
        (failing(TimeoutError()), "timeout"),
        (failing(urllib.error.URLError(TimeoutError())), "timeout"),
        (failing(urllib.error.URLError("refused")), "unreachable"),
        (failing(ConnectionResetError()), "unreachable"),
        (lambda *_: b"x" * (MAX_BYTES + 1), "too_large"),
        (lambda *_: b"<html>", "bad_response"),
    ]
    for fetch, error in cases:
        answer = BoardSettingsReader(fetch).read("http://board", 0.0)
        assert answer["ok"] is False
        assert answer["error"] == error


def test_lifetime_totals_sum_the_daily_table(tmp_path: Path) -> None:
    """Starts, defrosts, run hours and the highest frequency come from the daily rows."""
    path = tmp_path / "history.db"
    assert lifetime_totals(path)["days"] == 0
    conn = open_history(path)
    conn.close()
    assert lifetime_totals(path)["starts"] == 0
    conn = sqlite3.connect(path)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(daily)")]
    rows = [
        ("2026-11-01", 5, 2, 7200.0, 61.0),
        ("2026-11-02", 7, 1, 3600.0, 74.0),
        ("2026-11-03", 3, 0, 0.0, 74.0),
    ]
    for day, starts, defrosts, run_s, hz in rows:
        values = dict.fromkeys(columns)
        values.update(
            day=day,
            start_ts=0.0,
            end_ts=1.0,
            timezone="UTC",
            starts=starts,
            defrosts=defrosts,
            compressor_run_s=run_s,
            max_compressor_hz=hz,
            source="rollup",
            computed_at=0.0,
            coverage=1.0,
        )
        conn.execute(
            f"INSERT INTO daily ({', '.join(values)}) VALUES ({', '.join('?' for _ in values)})",  # noqa: S608
            tuple(values.values()),
        )
    conn.commit()
    conn.close()
    totals = lifetime_totals(path)
    assert totals["days"] == 3
    assert totals["starts"] == 15
    assert totals["defrosts"] == 3
    assert totals["run_hours"] == 3.0
    assert totals["max_compressor_hz"] == 74.0
    assert totals["max_compressor_hz_day"] == "2026-11-02"
    assert totals["first_day"] == "2026-11-01"
    assert totals["last_day"] == "2026-11-03"


def basic(user: str, password: str) -> dict[str, str]:
    """Build a Basic authorization header."""
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


async def _no_sleep(_: float) -> None:
    """Skip sleeping."""


@pytest.fixture
def service(make_settings: Callable[..., Settings]) -> dict[str, Any]:
    """Provide the app, its runtime and its clock."""
    settings = make_settings(
        http_host="0.0.0.0", admin_password=ADMIN, heishamon_host="192.168.1.20"
    )
    clock = FakeClock(T0)
    runtime = Runtime(clock=clock)
    manager = ConfigManager.open(settings, clock)
    facts = Facts(manager.store)
    runtime.board.attach(facts, lambda: manager.settings.control_timezone)
    loop, _ = build_control(manager.settings, runtime, None, sleep=_no_sleep, facts=facts)
    starts = record_start(facts, clock())
    supervision = Supervision(
        runtime, lambda: manager.settings, loop, manager, None, facts, clock(), starts
    )
    app = create_app(
        runtime, manager.settings, control=loop, config=manager, supervision=supervision
    )
    return {"app": app, "runtime": runtime, "settings": manager.settings}


def test_the_heishamon_endpoint_reports_board_and_lifetime(service: dict[str, Any]) -> None:
    """The endpoint shows the board numbers, a wired board and the lifetime counters."""
    runtime: Runtime = service["runtime"]
    with TestClient(service["app"]) as client:
        empty = client.get("/api/v1/system/heishamon", headers=basic("admin", ADMIN)).json()
        assert empty["board"]["known"] is False
        assert empty["lifetime"]["days"] == 0
        run_hour(runtime.board, total_reads=30, bad_crc_reads=3)
        runtime.board.observe(LwtNotice(False, at(3600), False))
        body = client.get("/api/v1/system/heishamon", headers=basic("admin", ADMIN)).json()
    board = body["board"]
    assert board["known"] is True
    assert board["wired"] is True
    assert board["wifi_pct"] is None
    assert board["firmware"] == "v4.2.1"
    assert board["reads"]["error_pct"] == pytest.approx(10.0)
    assert board["lwt_offline_days"][-1]["count"] == 1
    assert board["limits"]["read_error_pct_max"] == 5.0


def test_the_board_settings_need_admin_and_a_host(
    service: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only an admin reads the board's options and only from the configured host."""
    fetched: list[str] = []

    def fetch(url: str, timeout: float, limit: int) -> bytes:
        """Note the URL and answer with one option."""
        fetched.append(url)
        return b'{"opentherm":"enabled"}'

    monkeypatch.setattr("ovenbird.system.boardsettings.fetch_http", fetch)
    with TestClient(service["app"]) as client:
        anonymous = client.get("/api/v1/system/heishamon/settings")
        admin = client.get("/api/v1/system/heishamon/settings", headers=basic("admin", ADMIN))
    assert anonymous.status_code == 401
    assert admin.status_code == 200
    assert admin.json()["options"] == {"opentherm": True}
    assert fetched == ["http://192.168.1.20/getsettings"]


def test_the_runtime_feeds_the_board_and_runs_the_hook() -> None:
    """A live heartbeat and an Offline notice reach the watch; the hook runs per sample."""
    runtime = Runtime(clock=FakeClock(T0))
    calls: list[int] = []
    runtime.board_hook = lambda _: calls.append(1)
    runtime.apply(beat(0))
    runtime.apply(beat(10))
    runtime.apply(beat(70))
    runtime.apply(LwtNotice(False, at(80), False))
    assert calls == [1, 1]
    assert runtime.board.latest is not None
    assert runtime.board.offline_days(date(2026, 12, 1), 1) == [{"date": "2026-12-01", "count": 1}]


def test_the_board_address_setting_is_validated(make_settings: Callable[..., Settings]) -> None:
    """The address is stored normalised and an empty one is unset."""
    assert (
        make_settings(heishamon_host=" Board.lan:8080 ").heishamon_host == "http://board.lan:8080"
    )
    assert make_settings(heishamon_host="").heishamon_host is None
    with pytest.raises(ValueError, match="heishamon_host"):
        make_settings(heishamon_host="http://169.254.169.254")
