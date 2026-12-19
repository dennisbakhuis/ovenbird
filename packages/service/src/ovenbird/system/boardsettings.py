"""Read-only view of the HeishaMon board's own settings page (``GET /getsettings``).

Only the address configured as ``heishamon_host`` is ever contacted, over http or https,
with a fixed path and no credentials. Redirects are refused, proxies ignored, the wait
is a few seconds and the answer is capped at :data:`MAX_BYTES`. The result is cached
briefly, so the board is not asked more than once in :data:`CACHE_S`. A failure is an
answer (``ok`` false with an ``error`` code), never an exception: the board being slow or
away must not block the service. The address is expected on the private network.

Only the on/off options an installer cares about are kept; the board's Wi-Fi, MQTT and
update passwords, SSID and user names are never read out of the answer.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, Final

PATH: Final = "/getsettings"
TIMEOUT_S: Final = 3.0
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect, so the request never leaves the configured address."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        """Return no new request."""
        return


def fetch_http(url: str, timeout: float, limit: int) -> bytes:
    """GET ``url`` without redirects or proxies and return at most ``limit + 1`` bytes."""
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, headers={"Accept": "application/json"})  # noqa: S310
    with opener.open(request, timeout=timeout) as response:
        return bytes(response.read(limit + 1))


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
    """Fetch and cache the board's options.

    Parameters
    ----------
    fetch
        Performs the GET; the stdlib one (:func:`fetch_http`) when ``None``.
    """

    def __init__(self, fetch: Fetch | None = None) -> None:
        self._fetch = fetch
        self._cached: tuple[str, float, dict[str, Any]] | None = None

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
        cached = self._cached
        if cached is not None and cached[0] == host and 0.0 <= now - cached[1] < CACHE_S:
            return cached[2]
        body = self._load(host)
        self._cached = (host, now, body)
        return body

    def _load(self, host: str) -> dict[str, Any]:
        """Ask the board and turn the outcome into a body."""
        base: dict[str, Any] = {"configured": True, "host": host, "options": {}}
        try:
            raw = (self._fetch or fetch_http)(host + PATH, TIMEOUT_S, MAX_BYTES)
        except TimeoutError:
            return base | {"ok": False, "error": "timeout"}
        except urllib.error.URLError as error:
            slow = isinstance(error.reason, TimeoutError)
            return base | {"ok": False, "error": "timeout" if slow else "unreachable"}
        except OSError:
            return base | {"ok": False, "error": "unreachable"}
        if len(raw) > MAX_BYTES:
            return base | {"ok": False, "error": "too_large"}
        try:
            options = parse_options(raw)
        except ValueError:
            return base | {"ok": False, "error": "bad_response"}
        return base | {"ok": True, "error": None, "options": options}
