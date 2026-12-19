"""HeishaMon board settings: alarm limits (``board_*``) and the board address."""

from __future__ import annotations

import ipaddress
from typing import Any
from urllib.parse import urlsplit

from pydantic import Field, field_validator

from ovenbird.config.fromcore import FeatureSettings
from ovenbird.system.board import BoardLimits
from ovenbird.system.netguard import is_blocked, is_numeric_shorthand

HOST_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789-._")


def normalise_host(value: str) -> str:
    """Return ``http(s)://host[:port]`` for a host, host:port or http(s) URL of the board.

    Only a scheme, a host and a port are kept: no credentials, path, query or fragment,
    and no loopback, link-local, multicast or unspecified address (the cloud metadata
    range), nor numeric shorthand such as ``2852039166`` or ``0xa9fea9fe``. The same
    check is made again on the resolved addresses at every request.

    Parameters
    ----------
    value
        What was entered: ``heishamon.local``, ``192.168.1.20:8080`` or ``http://192.168.1.20``.

    Raises
    ------
    ValueError
        When the value is not such an address.
    """
    text = value.strip()
    if "://" not in text:
        text = "http://" + text
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https"):
        raise ValueError("heishamon_host must be http or https")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("heishamon_host takes no credentials, query or fragment")
    if parts.path not in ("", "/"):
        raise ValueError("heishamon_host takes no path")
    host = parts.hostname
    if not host:
        raise ValueError("heishamon_host needs a host name or address")
    try:
        port = parts.port
    except ValueError as error:
        raise ValueError("heishamon_host has an invalid port") from error
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not set(host.lower()) <= HOST_CHARS:
            raise ValueError("heishamon_host is not a valid host name") from None
        if is_numeric_shorthand(host):
            raise ValueError(
                "heishamon_host must be a dotted address such as 192.168.1.20"
            ) from None
    else:
        if is_blocked(address):
            raise ValueError("heishamon_host must be a normal LAN address")
    shown = f"[{host}]" if ":" in host else host.lower()
    return f"{parts.scheme}://{shown}" + (f":{port}" if port is not None else "")


class BoardSettings(FeatureSettings):
    """Alarm limits for the HeishaMon board and its optional web address.

    Parameters
    ----------
    heishamon_host
        Address of the board's web interface (``host``, ``host:port`` or an http(s) URL),
        used only to read its settings page; unset leaves that off. Expected on the
        private network; ovenbird sends no credentials and never follows redirects.
    board_alarms_enabled
        Run the board alarms.
    board_read_error_pct_max
        Failed pump reads (percent of all reads in the last hour) that raise
        ``heishamon_read_errors``.
    board_reconnects_per_hour_max
        MQTT reconnects within an hour that raise ``heishamon_reconnects``.
    board_free_heap_min_bytes
        Free heap below which ``heishamon_low_heap`` is raised, when three counter samples
        in a row are below it. The default suits an ESP8266 board (a healthy one reports
        roughly 10 to 25 kB free; an ESP32 reports hundreds of kB).
    board_wifi_min_pct
        Wi-Fi signal (percent) below which ``heishamon_weak_wifi`` is raised; not applied
        to a board without Wi-Fi.
    """

    heishamon_host: str | None = None
    board_alarms_enabled: bool = True
    board_read_error_pct_max: float = Field(default=5.0, gt=0.0, le=100.0)
    board_reconnects_per_hour_max: int = Field(default=6, ge=1, le=100)
    board_free_heap_min_bytes: int = Field(default=6_000, ge=1000, le=500_000)
    board_wifi_min_pct: int = Field(default=25, ge=1, le=100)

    @field_validator("heishamon_host", mode="before")
    @classmethod
    def _valid_host(cls, value: Any) -> Any:
        """Normalise the board address; an empty value is unset."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return normalise_host(str(value))

    def board_limits(self) -> BoardLimits:
        """Return the board alarm limits."""
        return BoardLimits(
            enabled=self.board_alarms_enabled,
            read_error_pct_max=self.board_read_error_pct_max,
            reconnects_per_hour_max=self.board_reconnects_per_hour_max,
            free_heap_min_bytes=self.board_free_heap_min_bytes,
            wifi_min_pct=self.board_wifi_min_pct,
        )
