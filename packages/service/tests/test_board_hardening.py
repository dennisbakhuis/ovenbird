"""The board settings reader, the address guard, the uptime wrap and the alarm lifecycle."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

import pytest

from ovenbird.control.alarms import AlarmBoard, AlarmCode
from ovenbird.system.board import BoardLimits, BoardWatch
from ovenbird.system.boardalarms import board_alarm_hook, watch_board_alarms
from ovenbird.system.boardsettings import BoardSettingsReader, fetch_http
from ovenbird.system.netguard import BlockedAddressError, checked_addresses, is_blocked
from ovenbird.system.settings import normalise_host
from ovenbird_core import Heartbeat, Instant
from ovenbird_core.heishamon import UPTIME_WRAP_S, uptime_went_back

T0 = 1_797_000_000.0
LAN = "192.168.1.20"


def at(seconds: float) -> Instant:
    """Return the instant ``seconds`` after :data:`T0`."""
    return Instant(T0 + seconds, datetime.fromtimestamp(T0 + seconds, UTC))


def beat(seconds: float, **fields: Any) -> Heartbeat:
    """Build a healthy live heartbeat."""
    values: dict[str, Any] = {
        "uptime_s": 10_000.0 + seconds,
        "total_reads": 1000 + int(seconds / 5),
        "good_reads": 1000 + int(seconds / 5),
        "bad_crc_reads": 0,
        "timeout_reads": 0,
        "mqtt_reconnects": 1,
        "free_heap_bytes": 30_000,
        "wifi_pct": 80,
    }
    values.update(fields)
    return Heartbeat(at(seconds), False, **values)


@contextmanager
def raw_server(handler: Callable[[socket.socket], None]) -> Iterator[int]:
    """Serve ``handler`` per connection on a loopback port."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(8)
    server.settimeout(0.2)
    stop = threading.Event()

    def serve() -> None:
        """Accept until stopped."""
        while not stop.is_set():
            try:
                conn, _ = server.accept()
            except OSError:
                continue
            threading.Thread(target=handler, args=(conn,), daemon=True).start()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield server.getsockname()[1]
    finally:
        stop.set()
        thread.join()
        server.close()


def answer(body: bytes, seen: list[bytes] | None = None) -> Callable[[socket.socket], None]:
    """Return a handler answering every request with ``body``."""

    def handler(conn: socket.socket) -> None:
        """Send one HTTP answer."""
        request = conn.recv(4096)
        if seen is not None:
            seen.append(request)
        head = f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n"
        conn.sendall(head.encode() + body)
        conn.close()

    return handler


def resolving(*addresses: str) -> Callable[..., list[Any]]:
    """Return a resolver that answers ``addresses`` for any name."""

    def resolver(host: str, port: int, **_: Any) -> list[Any]:
        """Return getaddrinfo-shaped tuples."""
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port)) for address in addresses
        ]

    return resolver


def local(
    port: int, used: list[str] | None = None
) -> Callable[[tuple[str, int], float], socket.socket]:
    """Return a connector that records the address asked for and dials the local server."""

    def connect(address: tuple[str, int], timeout: float) -> socket.socket:
        """Connect to the test server whatever the address."""
        if used is not None:
            used.append(address[0])
        return socket.create_connection(("127.0.0.1", port), timeout=timeout)

    return connect


@pytest.mark.parametrize(
    "entered",
    ["2852039166", "0xa9fea9fe", "0251.0376.0251.0376", "169.254.43518", "0", "2130706433:80"],
)
def test_numeric_shorthand_hosts_are_refused_when_saved(entered: str) -> None:
    """Non-dotted numeric spellings, which a C resolver maps to any address, are refused."""
    with pytest.raises(ValueError, match="heishamon_host"):
        normalise_host(entered)


@pytest.mark.parametrize(
    "entered",
    ["127.0.0.1:22", "[::1]", "[::ffff:127.0.0.1]", "[::ffff:169.254.169.254]", "[fe80::1]"],
)
def test_loopback_and_mapped_forms_are_refused_when_saved(entered: str) -> None:
    """Loopback, link-local and their IPv4-mapped spellings are refused."""
    with pytest.raises(ValueError, match="heishamon_host"):
        normalise_host(entered)


@pytest.mark.parametrize("entered", ["10.1.2.3", "172.16.0.9", "192.168.1.20", "[fd00::5]"])
def test_private_ranges_stay_allowed(entered: str) -> None:
    """The board lives on the LAN."""
    assert normalise_host(entered).startswith("http://")


@pytest.mark.parametrize(
    ("address", "blocked"),
    [
        ("169.254.169.254", True),
        ("127.0.0.1", True),
        ("0.0.0.0", True),
        ("224.0.0.1", True),
        ("fe80::1", True),
        ("::1", True),
        ("::", True),
        ("ff02::1", True),
        ("::ffff:169.254.169.254", True),
        ("::ffff:127.0.0.1", True),
        ("10.0.0.5", False),
        ("172.16.5.5", False),
        ("192.168.1.20", False),
        ("fc00::1", False),
        ("::ffff:192.168.1.20", False),
    ],
)
def test_address_classes(address: str, blocked: bool) -> None:
    """Link-local, loopback, multicast and unspecified are blocked; private ranges are not."""
    assert is_blocked(ipaddress.ip_address(address)) is blocked


def test_every_resolved_address_is_checked() -> None:
    """One bad address among several makes the host unusable; a name without answers too."""
    assert checked_addresses("board", 80, resolving(LAN, LAN)) == [LAN]
    with pytest.raises(BlockedAddressError):
        checked_addresses("board", 80, resolving(LAN, "169.254.169.254"))

    def nothing(*_: Any, **__: Any) -> list[Any]:
        """Fail like a missing name."""
        raise socket.gaierror

    with pytest.raises(BlockedAddressError):
        checked_addresses("nowhere.invalid", 80, nothing)


def test_a_name_resolving_to_metadata_is_not_fetched() -> None:
    """DNS cannot lead the fetch to a link-local address."""
    used: list[str] = []
    with pytest.raises(OSError, match="not allowed"):
        fetch_http(
            "http://sneaky.example/getsettings",
            3.0,
            1000,
            resolver=resolving("169.254.169.254"),
            connector=local(1, used),
        )
    assert used == []


def test_the_connection_goes_to_the_checked_address_with_the_original_host() -> None:
    """The resolved address is dialled and the configured name is the Host header."""
    seen: list[bytes] = []
    used: list[str] = []
    with raw_server(answer(b'{"opentherm":"enabled"}', seen)) as port:
        body = fetch_http(
            f"http://board.lan:{port}/getsettings",
            3.0,
            1000,
            resolver=resolving(LAN),
            connector=local(port, used),
        )
    assert body == b'{"opentherm":"enabled"}'
    assert used == [LAN]
    assert f"Host: board.lan:{port}".encode() in seen[0]


def test_a_host_that_is_not_http_is_a_bad_response() -> None:
    """A port that answers with something else than HTTP is an answer, cached as such."""

    def banner(conn: socket.socket) -> None:
        """Answer like an SSH daemon."""
        conn.sendall(b"SSH-2.0-OpenSSH_9.9\r\n")
        time.sleep(0.2)
        conn.close()

    calls: list[str] = []

    def fetch(url: str, timeout: float, limit: int) -> bytes:
        """Fetch through the guard-free path against the local banner server."""
        calls.append(url)
        return fetch_http(url, timeout, limit, resolver=resolving(LAN), connector=local(port))

    with raw_server(banner) as port:
        reader = BoardSettingsReader(fetch)
        first = reader.read("http://board", 0.0)
        second = reader.read("http://board", 1.0)
    assert first["ok"] is False
    assert first["error"] == "bad_response"
    assert second is first
    assert len(calls) == 1


def test_deeply_nested_json_is_a_bad_response_and_cached() -> None:
    """A body of 60 kB of ``[`` does not raise out of the reader."""
    calls: list[str] = []

    def fetch(url: str, timeout: float, limit: int) -> bytes:
        """Answer with deep nesting."""
        calls.append(url)
        return b"[" * 60_000

    reader = BoardSettingsReader(fetch)
    for second in range(3):
        body = reader.read("http://board", float(second))
        assert body["error"] == "bad_response"
    assert len(calls) == 1


def test_an_unexpected_exception_is_an_answer() -> None:
    """Whatever the fetch raises, the reader answers."""

    def fetch(url: str, timeout: float, limit: int) -> bytes:
        """Raise something odd."""
        raise RuntimeError("boom")

    assert BoardSettingsReader(fetch).read("http://board", 0.0)["ok"] is False


def test_a_slow_drip_is_cut_off_at_the_total_deadline() -> None:
    """A peer sending a byte per 0.2 s cannot hold the fetch past the deadline.

    The drip lasts 20 s and the deadline is 1 s, so the generous 10 s bound tells the
    two apart on a loaded machine too.
    """

    def drip(conn: socket.socket) -> None:
        """Promise 64 kB and send one byte at a time."""
        conn.recv(4096)
        conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 65536\r\n\r\n")
        try:
            for _ in range(100):
                conn.sendall(b" ")
                time.sleep(0.2)
        except OSError:
            return
        finally:
            conn.close()

    with raw_server(drip) as port:
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            fetch_http(
                "http://board/getsettings",
                1.0,
                65_536,
                resolver=resolving(LAN),
                connector=local(port),
            )
        took = time.monotonic() - started
    assert took < 10.0


def test_concurrent_requests_share_one_fetch() -> None:
    """Requests during a slow fetch wait for it and take its answer."""
    calls: list[str] = []

    def fetch(url: str, timeout: float, limit: int) -> bytes:
        """Count and answer slowly."""
        calls.append(url)
        time.sleep(0.3)
        return b'{"opentherm":"enabled"}'

    reader = BoardSettingsReader(fetch)
    results: list[dict[str, Any]] = []
    threads = [
        threading.Thread(target=lambda: results.append(reader.read("http://board", 0.0)))
        for _ in range(5)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(calls) == 1
    assert [result["options"] for result in results] == [{"opentherm": True}] * 5


def test_uptime_drop_classification() -> None:
    """Only a drop that is not the 32-bit wrap counts."""
    assert uptime_went_back(1000.0, 10.0) is True
    assert uptime_went_back(1000.0, 2000.0) is False
    assert uptime_went_back(1000.0, 999.5, tolerance_s=1.0) is False
    assert uptime_went_back(UPTIME_WRAP_S - 5.0, 3.0) is False
    assert uptime_went_back(UPTIME_WRAP_S - 5.0, 20_000.0) is True
    assert uptime_went_back(30_000.0, 3.0) is True


def test_the_uptime_wrap_is_not_a_board_restart() -> None:
    """``millis()`` wrapping after 49.7 days keeps the counters and the restart count."""
    watch = BoardWatch()
    for minute in range(61):
        seconds = minute * 60.0
        uptime = (UPTIME_WRAP_S - 1800.0 + seconds) % UPTIME_WRAP_S
        watch.observe(beat(seconds, uptime_s=uptime, bad_crc_reads=minute))
    assert watch.restarts == 0
    rates = watch.read_rates()
    assert rates is not None
    assert rates.window_s == pytest.approx(3600.0)


def test_a_real_restart_near_the_wrap_still_counts() -> None:
    """When the counters go back as well, the board restarted."""
    watch = BoardWatch()
    watch.observe(beat(0.0, uptime_s=UPTIME_WRAP_S - 5.0))
    watch.observe(beat(60.0, uptime_s=2.0, total_reads=3, good_reads=3))
    assert watch.restarts == 1


def make_hook(
    now: dict[str, Instant], limits: dict[str, BoardLimits]
) -> tuple[BoardWatch, AlarmBoard, Callable[..., None]]:
    """Build a watch, alarm board and hook with a movable clock and limits."""
    watch = BoardWatch()
    alarms = AlarmBoard()
    hook = board_alarm_hook(watch, alarms, lambda: now["value"], lambda: limits["value"])
    return watch, alarms, hook


def test_alarms_clear_when_the_board_goes_silent() -> None:
    """After three minutes without a heartbeat the board alarms are cleared."""
    now = {"value": at(0.0)}
    watch, alarms, hook = make_hook(now, {"value": BoardLimits()})
    watch.observe(beat(0.0, wifi_pct=10))
    hook()
    assert alarms.is_active(AlarmCode.HEISHAMON_WEAK_WIFI)
    now["value"] = at(120.0)
    hook()
    assert alarms.is_active(AlarmCode.HEISHAMON_WEAK_WIFI)
    now["value"] = at(200.0)
    hook()
    assert not alarms.is_active(AlarmCode.HEISHAMON_WEAK_WIFI)


def test_alarms_clear_at_once_when_switched_off_or_a_limit_changes() -> None:
    """The hook takes the limits being applied, so the change shows at once."""
    now = {"value": at(0.0)}
    limits = {"value": BoardLimits()}
    watch, alarms, hook = make_hook(now, limits)
    watch.observe(beat(0.0, wifi_pct=20))
    hook()
    assert alarms.is_active(AlarmCode.HEISHAMON_WEAK_WIFI)
    hook(BoardLimits(wifi_min_pct=10))
    assert not alarms.is_active(AlarmCode.HEISHAMON_WEAK_WIFI)
    hook(BoardLimits(enabled=False))
    assert alarms.active() == ()


def test_low_heap_needs_three_low_samples_in_a_row() -> None:
    """One low sample among healthy ones raises nothing; three in a row do."""
    now = {"value": at(0.0)}
    watch, alarms, hook = make_hook(now, {"value": BoardLimits()})
    for step, heap in enumerate([30_000, 3_000, 30_000, 3_000, 3_000]):
        now["value"] = at(step * 60.0)
        watch.observe(beat(step * 60.0, free_heap_bytes=heap))
        hook()
        assert not alarms.is_active(AlarmCode.HEISHAMON_LOW_HEAP)
    now["value"] = at(300.0)
    watch.observe(beat(300.0, free_heap_bytes=3_000))
    hook()
    assert alarms.is_active(AlarmCode.HEISHAMON_LOW_HEAP)


def test_the_default_heap_limit_suits_an_esp8266() -> None:
    """A healthy ESP8266 HeishaMon reports roughly 10 to 25 kB free; that must not alarm."""
    assert BoardLimits().free_heap_min_bytes <= 8_000
    now = {"value": at(0.0)}
    watch, alarms, hook = make_hook(now, {"value": BoardLimits()})
    for step in range(5):
        now["value"] = at(step * 60.0)
        watch.observe(beat(step * 60.0, free_heap_bytes=10_500, board="ESP8266"))
        hook()
    assert alarms.active() == ()


@pytest.mark.asyncio
async def test_the_watcher_runs_the_hook_periodically() -> None:
    """The periodic watcher calls the hook with no override until cancelled."""
    calls: list[Any] = []

    async def sleep(_: float) -> None:
        """Return at once, then stop after three rounds."""
        if len(calls) >= 3:
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await watch_board_alarms(calls.append, sleep, 30.0)
    assert calls == [None, None, None]
