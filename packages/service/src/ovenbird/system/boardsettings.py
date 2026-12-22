"""Read-only view of the HeishaMon board's own settings page (``GET /getsettings``).

Only the address configured as ``heishamon_host`` is ever contacted, over http or https,
with a fixed path and no credentials. The host name is resolved at each fetch, every
resolved address is checked (:mod:`ovenbird.system.netguard`: no loopback, link-local,
multicast or unspecified address, also not in IPv4-mapped form; private LAN ranges are
fine) and the connection goes to the checked address with the configured host as the
``Host`` header, so a changing DNS answer cannot redirect it. Redirects are refused,
proxies ignored, the whole fetch (connect, headers and body) must finish within
:data:`TIMEOUT_S` and the answer is capped at :data:`MAX_BYTES`. The result is cached
briefly, so the board is not asked more than once in :data:`CACHE_S`, and concurrent
requests share one fetch. A failure is an answer (``ok`` false with an ``error`` code),
never an exception, and is cached like a success: the board being slow, away or not a
HeishaMon must not block the service.

Only the on/off options an installer cares about are kept; the board's Wi-Fi, MQTT and
update passwords, SSID and user names are never read out of the answer.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import socket
import ssl
import threading
import time
import urllib.error
from collections.abc import Callable
from typing import Any, Final
from urllib.parse import urlsplit

from ovenbird.system.netguard import Resolver, checked_addresses

PATH: Final = "/getsettings"
TIMEOUT_S: Final = 3.0
WAIT_S: Final = TIMEOUT_S + 2.0
MAX_BYTES: Final = 65_536
CACHE_S: Final = 30.0
OPTIONS: Final = (
    "listenonly",
    "use_1wire",
    "use_s0",
    "optionalPCB",
    "opentherm",
    "proxy",
    "hotspot",
    "force_rules",
    "mqtt_tls_enabled",
    "logMqtt",
    "logHexdump",
    "logSerial1",
)
ENABLED: Final = "enabled"
DISABLED: Final = "disabled"

type Fetch = Callable[[str, float, int], bytes]


type Connector = Callable[[tuple[str, int], float], socket.socket]


def _connect(address: tuple[str, int], timeout: float) -> socket.socket:
    """Open a TCP connection to a checked ``(address, port)``."""
    return socket.create_connection(address, timeout=timeout)


class _Pinned(http.client.HTTPConnection):
    """An HTTP connection that goes to a given address while keeping the host name."""

    def __init__(
        self, host: str, port: int, address: str, timeout: float, connector: Connector
    ) -> None:
        """Remember the checked address.

        Parameters
        ----------
        host
            Host name for the ``Host`` header and certificate.
        port
            TCP port.
        address
            Checked address to connect to.
        timeout
            Seconds for the connection.
        connector
            Opens the TCP connection.
        """
        super().__init__(host, port, timeout=timeout)
        self._address = address
        self._connector = connector

    def connect(self) -> None:
        """Connect to the checked address."""
        self.sock = self._connector((self._address, self.port), float(self.timeout or 0.05))


class _PinnedTls(_Pinned):
    """:class:`_Pinned` with TLS verified against the configured host name."""

    def connect(self) -> None:
        """Connect to the checked address and verify the certificate for the host name."""
        super().connect()
        assert self.sock is not None
        self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=self.host)


def fetch_http(
    url: str,
    timeout: float,
    limit: int,
    *,
    resolver: Resolver = socket.getaddrinfo,
    connector: Connector = _connect,
) -> bytes:
    """GET ``url`` from a checked address and return at most ``limit + 1`` bytes.

    No redirect is followed, no proxy used. The whole exchange is cut off after
    ``timeout`` seconds, however slowly the peer sends.

    Parameters
    ----------
    url
        ``http(s)://host[:port]/path``.
    timeout
        Total seconds for connect, headers and body.
    limit
        Largest answer wanted; one byte more is read to tell it was exceeded.
    resolver
        ``getaddrinfo``-compatible lookup, replaceable in tests.
    connector
        Opens the TCP connection to ``(address, port)``, replaceable in tests.

    Raises
    ------
    TimeoutError
        When the deadline passes.
    OSError
        When the host is not allowed, not reachable or answers with a status other than 200.
    http.client.HTTPException
        When the peer does not speak HTTP.
    """
    parts = urlsplit(url)
    host = parts.hostname or ""
    secure = parts.scheme == "https"
    port = parts.port or (443 if secure else 80)
    deadline = time.monotonic() + timeout
    address = checked_addresses(host, port, resolver)[0]
    remaining = max(0.05, deadline - time.monotonic())
    connection = (_PinnedTls if secure else _Pinned)(host, port, address, remaining, connector)
    expired = threading.Event()

    def cut_off() -> None:
        """Close the socket under a fetch that ran out of time."""
        expired.set()
        sock = connection.sock
        if sock is not None:
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
            sock.close()

    timer = threading.Timer(remaining, cut_off)
    timer.daemon = True
    timer.start()
    try:
        connection.request("GET", parts.path or "/", headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ConnectionError(f"status {response.status}")
        body = bytes(response.read(limit + 1))
    except Exception:
        if expired.is_set():
            raise TimeoutError from None
        raise
    finally:
        timer.cancel()
        connection.close()
    if expired.is_set():
        raise TimeoutError
    return body


def parse_options(body: bytes) -> dict[str, bool]:
    """Return the board options of a ``/getsettings`` answer as booleans.

    Parameters
    ----------
    body
        The JSON object the board sent.

    Raises
    ------
    ValueError
        When the answer is not a JSON object.
    """
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return {
        name: data[name] == ENABLED for name in OPTIONS if data.get(name) in (ENABLED, DISABLED)
    }


class BoardSettingsReader:
    """Fetch and cache the board's options; concurrent reads share one fetch.

    Parameters
    ----------
    fetch
        Performs the GET; the stdlib one (:func:`fetch_http`) when ``None``.
    """

    def __init__(self, fetch: Fetch | None = None) -> None:
        self._fetch = fetch
        self._cached: tuple[str, float, dict[str, Any]] | None = None
        self._lock = threading.Lock()
        self._inflight: tuple[str, threading.Event] | None = None

    def read(self, host: str | None, now: float) -> dict[str, Any]:
        """Return ``{configured, host, ok, error, options}`` for ``host`` at unix time ``now``.

        Parameters
        ----------
        host
            The configured ``heishamon_host`` (``scheme://host[:port]``), ``None`` when unset.
        now
            Current unix time, for the cache.
        """
        if host is None:
            return {"configured": False, "host": None, "ok": False, "error": None, "options": {}}
        while True:
            with self._lock:
                cached = self._cached
                if cached is not None and cached[0] == host and 0.0 <= now - cached[1] < CACHE_S:
                    return cached[2]
                inflight = self._inflight
                if inflight is None or inflight[0] != host:
                    event = threading.Event()
                    self._inflight = (host, event)
                    break
            inflight[1].wait(WAIT_S)
            with self._lock:
                cached = self._cached
                if cached is not None and cached[0] == host:
                    return cached[2]
        body = self._failure(host, "unreachable")
        try:
            body = self._load(host)
        finally:
            with self._lock:
                self._cached = (host, now, body)
                self._inflight = None
            event.set()
        return body

    @staticmethod
    def _failure(host: str, error: str) -> dict[str, Any]:
        """Return the body for a failed fetch."""
        return {"configured": True, "host": host, "options": {}, "ok": False, "error": error}

    def _load(self, host: str) -> dict[str, Any]:
        """Ask the board and turn the outcome into a body; never raises."""
        try:
            raw = (self._fetch or fetch_http)(host + PATH, TIMEOUT_S, MAX_BYTES)
        except TimeoutError:
            return self._failure(host, "timeout")
        except urllib.error.URLError as error:
            slow = isinstance(error.reason, TimeoutError)
            return self._failure(host, "timeout" if slow else "unreachable")
        except OSError:
            return self._failure(host, "unreachable")
        except Exception:
            return self._failure(host, "bad_response")
        if len(raw) > MAX_BYTES:
            return self._failure(host, "too_large")
        try:
            options = parse_options(raw)
        except ValueError, RecursionError:
            return self._failure(host, "bad_response")
        return {
            "configured": True,
            "host": host,
            "options": options,
            "ok": True,
            "error": None,
        }
