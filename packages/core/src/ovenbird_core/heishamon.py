"""Parse HeishaMon MQTT messages into readings, heartbeats or typed errors.

HeishaMon publishes every value as a decimal string: ``main/*`` on change plus a
full dump every 300 s, ``stats`` (JSON) every 5 s query cycle and ``LWT``. Next to
the catalogued pump topics (:mod:`ovenbird_core.catalogue`) the board's own sensors
become readings named after their topic below the base: 1-wire temperatures
(``1wire/<id>`` in °C, ``1wire/<id>/alias`` as text), S0 meters
(``s0/Watt/<n>`` in W, ``s0/Watthour/<n>`` and ``s0/WatthourTotal/<n>`` in Wh) and
OpenTherm values (``opentherm/read/<name>``, ``opentherm/write/<name>``: a number or
a flag). The parser never raises on a payload; anything it cannot use becomes a
:class:`~ovenbird_core.readings.ParseError` or an
:class:`~ovenbird_core.readings.Ignored`.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from ovenbird_core.catalogue import CATALOGUE, CELSIUS, MAIN_PREFIX, TopicSpec, ValueKind
from ovenbird_core.instant import Instant
from ovenbird_core.readings import (
    Ignored,
    ParseError,
    ParseErrorKind,
    Reading,
    SignalId,
    SourceKind,
    Value,
    echo,
)

DEFAULT_BASE: Final = "panasonic_heat_pump"
STATS_SIGNAL: Final[SignalId] = "stats"
LWT_SIGNAL: Final[SignalId] = "LWT"
COMMANDS_PREFIX: Final = "commands/"
RESERVED_SUBTREES: Final = (MAIN_PREFIX, COMMANDS_PREFIX)
BOARD_PREFIXES: Final = ("1wire/", "s0/", "opentherm/")
MAX_SCALAR_LENGTH: Final = 32
MAX_STATS_LENGTH: Final = 4096
MAX_TEXT_LENGTH: Final = 64
MAX_COUNTER: Final = 2**53
UPTIME_WRAP_S: Final = 2**32 / 1000.0
UPTIME_WRAP_MARGIN_S: Final = 3600.0
_INT_RE: Final = re.compile(r"[+-]?[0-9]+", re.ASCII)
_FLOAT_RE: Final = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?", re.ASCII)
ONEWIRE_RE: Final = re.compile(r"1wire/([0-9A-Za-z_-]{1,32})(/alias)?", re.ASCII)
S0_RE: Final = re.compile(r"s0/(Watt|Watthour|WatthourTotal)/([0-9]{1,2})", re.ASCII)
OPENTHERM_RE: Final = re.compile(r"opentherm/(?:read|write)/[A-Za-z][A-Za-z0-9_]{0,40}", re.ASCII)
ONEWIRE_MIN_C: Final = -55.0
ONEWIRE_MAX_C: Final = 125.0
S0_UNITS: Final = {"Watt": "W", "Watthour": "Wh", "WatthourTotal": "Wh"}
OPENTHERM_FLAGS: Final = {"true": True, "false": False}
HEARTBEAT_METRICS: Final[dict[str, str | None]] = {
    "uptime_s": "s",
    "voltage_v": "V",
    "free_memory_pct": "%",
    "free_heap_bytes": "B",
    "wifi_pct": "%",
    "mqtt_reconnects": None,
    "total_reads": None,
    "good_reads": None,
    "bad_crc_reads": None,
    "bad_header_reads": None,
    "too_short_reads": None,
    "too_long_reads": None,
    "timeout_reads": None,
    "rules_active": None,
}


@dataclass(frozen=True, slots=True)
class MqttMessage:
    """One MQTT delivery, the parser's input.

    Parameters
    ----------
    topic
        Full topic.
    payload
        Payload as received; bytes are decoded as UTF-8.
    retained
        Whether the broker delivered it from its retained store.
    instant
        When it was received.
    """

    topic: str
    payload: str | bytes
    retained: bool
    instant: Instant


@dataclass(frozen=True, slots=True)
class Heartbeat:
    """A parsed ``stats`` message; live ones prove HeishaMon is polling the pump.

    Parameters
    ----------
    observed
        When it was received.
    retained
        Retained deliveries are replays and never prove liveness.
    uptime_s
        Board uptime in seconds, when reported.
    version
        Firmware version, when reported.
    total_reads, good_reads
        Pump read counters, when reported.
    voltage_v
        Supply voltage the board reports.
    free_memory_pct
        Free memory in percent.
    free_heap_bytes
        Free heap in bytes.
    wifi_pct
        Wi-Fi signal quality in percent (``-1`` without Wi-Fi).
    mqtt_reconnects
        MQTT reconnects since boot.
    bad_crc_reads, bad_header_reads, too_short_reads, too_long_reads, timeout_reads
        Failed pump reads by cause.
    board
        Board type (``ESP8266``, ``ESP32``).
    rules_active
        Number of active rules.
    """

    observed: Instant
    retained: bool
    uptime_s: float | None = None
    version: str | None = None
    total_reads: int | None = None
    good_reads: int | None = None
    voltage_v: float | None = None
    free_memory_pct: float | None = None
    free_heap_bytes: int | None = None
    wifi_pct: int | None = None
    mqtt_reconnects: int | None = None
    bad_crc_reads: int | None = None
    bad_header_reads: int | None = None
    too_short_reads: int | None = None
    too_long_reads: int | None = None
    timeout_reads: int | None = None
    board: str | None = None
    rules_active: int | None = None

    def metrics(self) -> dict[str, tuple[float, str | None]]:
        """Return the reported numeric fields as ``{name: (value, unit)}``.

        The names are the keys of :data:`HEARTBEAT_METRICS`; history stores them as
        ``heishamon/<name>``. A value that is no finite float is left out.
        """
        found: dict[str, tuple[float, str | None]] = {}
        for name, unit in HEARTBEAT_METRICS.items():
            value = _number(getattr(self, name))
            if value is not None:
                found[name] = (value, unit)
        return found


@dataclass(frozen=True, slots=True)
class LwtNotice:
    """A parsed ``LWT`` message; informational only, never used for liveness.

    Parameters
    ----------
    online
        ``True`` for ``Online``, ``False`` for ``Offline``.
    observed
        When it was received.
    retained
        Whether it came from the retained store (the will ``Offline`` usually does).
    """

    online: bool
    observed: Instant
    retained: bool


type ParseResult = Reading | Heartbeat | LwtNotice | ParseError | Ignored


def recorded_only(signal: SignalId) -> bool:
    """Whether ``signal`` is a HeishaMon signal that is only recorded, never a control input.

    These are the catalogued topics with ``recorded_only`` set (every ``main/*``
    topic outside :data:`~ovenbird_core.catalogue.CONTROL_SIGNALS`, all ``extra/*``
    and ``optional/*``) and the board's own sensors (``1wire/*``, ``s0/*``,
    ``opentherm/*``). The ``heishamon/*`` stats are not signals of the parser.

    Parameters
    ----------
    signal
        Any signal id.
    """
    spec = CATALOGUE.get(signal)
    if spec is not None:
        return spec.recorded_only
    return signal.startswith(BOARD_PREFIXES)


def decode_payload(payload: str | bytes) -> str | None:
    """Return the payload as text, or ``None`` when it is not valid UTF-8."""
    if isinstance(payload, str):
        return payload
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError:
        return None


def parse_value(
    spec: TopicSpec,
    text: str,
    *,
    retained: bool,
    instant: Instant,
) -> Reading | ParseError:
    """Decode one ``main/*`` payload according to its catalogue entry.

    Parameters
    ----------
    spec
        Catalogue entry of the topic.
    text
        Payload text.
    retained
        Whether the delivery came from the retained store.
    instant
        Receipt time.

    Returns
    -------
    Reading or ParseError
        The reading, or why the payload was rejected.
    """

    def fail(kind: ParseErrorKind, detail: str) -> ParseError:
        """Return the ``ParseError`` of ``kind`` for this payload."""
        return ParseError(spec.signal, kind, echo(text), detail, instant, retained)

    stripped = text.strip()
    value: Value
    if spec.kind is ValueKind.TEXT:
        if not spec.matches(stripped):
            return fail(ParseErrorKind.MALFORMED, f"does not match {spec.pattern!r}")
        value = stripped
    elif len(stripped) > MAX_SCALAR_LENGTH:
        return fail(ParseErrorKind.MALFORMED, "payload too long for a number")
    elif spec.kind is ValueKind.FLOAT:
        if _FLOAT_RE.fullmatch(stripped) is None:
            return fail(ParseErrorKind.MALFORMED, "not a decimal number")
        value = float(stripped)
        if not _in_range(spec, value):
            return fail(ParseErrorKind.OUT_OF_RANGE, f"outside [{spec.minimum}, {spec.maximum}]")
    else:
        if _INT_RE.fullmatch(stripped) is None:
            return fail(ParseErrorKind.MALFORMED, "not an integer")
        code = int(stripped)
        if spec.kind is ValueKind.ENUM and spec.meaning(code) is None:
            detail = "firmware reports -1 (unknown)" if code == -1 else "code has no meaning"
            return fail(ParseErrorKind.UNKNOWN_ENUM, detail)
        if not _in_range(spec, code):
            return fail(ParseErrorKind.OUT_OF_RANGE, f"outside [{spec.minimum}, {spec.maximum}]")
        value = code
    return Reading(spec.signal, value, spec.unit, instant, SourceKind.HEISHAMON, retained)


def _in_range(spec: TopicSpec, value: float) -> bool:
    """Return whether ``value`` lies within the catalogue range of ``spec``."""
    if spec.minimum is not None and value < spec.minimum:
        return False
    return spec.maximum is None or value <= spec.maximum


def parse_stats(text: str, *, retained: bool, instant: Instant) -> Heartbeat | ParseError:
    """Parse a ``stats`` JSON object into a :class:`Heartbeat`.

    Parameters
    ----------
    text
        Payload text.
    retained
        Whether the delivery came from the retained store.
    instant
        Receipt time.

    Returns
    -------
    Heartbeat or ParseError
        A heartbeat for any JSON object (unknown or missing fields are tolerated),
        otherwise an error.
    """
    if len(text) > MAX_STATS_LENGTH:
        return ParseError(
            STATS_SIGNAL, ParseErrorKind.MALFORMED, echo(text), "too long", instant, retained
        )
    try:
        obj = json.loads(text)
    except ValueError, RecursionError:
        obj = None
    if not isinstance(obj, dict):
        return ParseError(
            STATS_SIGNAL,
            ParseErrorKind.MALFORMED,
            echo(text),
            "not a JSON object",
            instant,
            retained,
        )
    uptime_ms = _number(obj.get("uptime"))
    return Heartbeat(
        observed=instant,
        retained=retained,
        uptime_s=uptime_ms / 1000.0 if uptime_ms is not None else None,
        version=_text(obj.get("version")),
        total_reads=_count(obj.get("total reads")),
        good_reads=_count(obj.get("good reads")),
        voltage_v=_number(obj.get("voltage")),
        free_memory_pct=_number(obj.get("free memory")),
        free_heap_bytes=_count(obj.get("free heap")),
        wifi_pct=_signed(obj.get("wifi")),
        mqtt_reconnects=_count(obj.get("mqtt reconnects")),
        bad_crc_reads=_count(obj.get("bad crc reads")),
        bad_header_reads=_count(obj.get("bad header reads")),
        too_short_reads=_count(obj.get("too short reads")),
        too_long_reads=_count(obj.get("too long reads")),
        timeout_reads=_count(obj.get("timeout reads")),
        board=_text(obj.get("board")),
        rules_active=_count(obj.get("rules active")),
    )


def uptime_went_back(previous_s: float, current_s: float, tolerance_s: float = 0.0) -> bool:
    """Return whether a board uptime dropped for a reason other than the 32-bit wrap.

    The board reports ``millis()``, which wraps to zero after 2**32 ms (49.7 days). A drop
    from within an hour of that limit to within an hour of zero is that wrap, not a
    restart.

    Parameters
    ----------
    previous_s
        Uptime of the earlier ``stats``, in seconds.
    current_s
        Uptime of the later ``stats``, in seconds.
    tolerance_s
        Smallest drop that counts.
    """
    if current_s + tolerance_s >= previous_s:
        return False
    wrapped = (
        previous_s >= UPTIME_WRAP_S - UPTIME_WRAP_MARGIN_S and current_s <= UPTIME_WRAP_MARGIN_S
    )
    return not wrapped


def _number(raw: Any) -> float | None:
    """Return ``raw`` as a finite float, ``None`` for booleans and non-numbers."""
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    try:
        number = float(raw)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _count(raw: Any) -> int | None:
    """Return ``raw`` when it is an integer in ``[0, MAX_COUNTER]``, else ``None``."""
    value = _signed(raw)
    return value if value is not None and value >= 0 else None


def _signed(raw: Any) -> int | None:
    """Return ``raw`` when it is an integer within ``±MAX_COUNTER``, else ``None``."""
    if isinstance(raw, bool) or not isinstance(raw, int):
        return None
    return raw if -MAX_COUNTER <= raw <= MAX_COUNTER else None


def _text(raw: Any) -> str | None:
    """Return ``raw`` when it is a string, else ``None``."""
    return raw if isinstance(raw, str) else None


def parse_board_value(
    suffix: str, text: str, *, retained: bool, instant: Instant
) -> Reading | ParseError | None:
    """Parse a 1-wire, S0 or OpenTherm topic of the board into a reading.

    Parameters
    ----------
    suffix
        Topic below the base, e.g. ``1wire/28ff641e93acb036`` or ``s0/Watt/1``.
    text
        Payload text.
    retained
        Whether the delivery came from the retained store.
    instant
        Receipt time.

    Returns
    -------
    Reading, ParseError or None
        The reading (signal id ``suffix``), why its payload is unusable, or ``None``
        when ``suffix`` is none of these topics.
    """

    def fail(detail: str) -> ParseError:
        """Return the malformed-payload error of this topic."""
        return ParseError(suffix, ParseErrorKind.MALFORMED, echo(text), detail, instant, retained)

    def reading(value: Value, unit: str | None) -> Reading:
        """Return the reading of this topic."""
        return Reading(suffix, value, unit, instant, SourceKind.HEISHAMON, retained)

    stripped = text.strip()
    onewire = ONEWIRE_RE.fullmatch(suffix)
    if onewire is not None and onewire.group(2):
        if len(stripped) > MAX_TEXT_LENGTH or not stripped.isprintable():
            return fail(f"alias longer than {MAX_TEXT_LENGTH} characters or not printable")
        return reading(stripped, None)
    if onewire is not None or S0_RE.fullmatch(suffix) is not None:
        number = _decimal(stripped)
        if number is None:
            return fail("not a decimal number")
        if onewire is not None:
            if not ONEWIRE_MIN_C <= number <= ONEWIRE_MAX_C:
                return ParseError(
                    suffix,
                    ParseErrorKind.OUT_OF_RANGE,
                    echo(text),
                    f"outside [{ONEWIRE_MIN_C}, {ONEWIRE_MAX_C}]",
                    instant,
                    retained,
                )
            return reading(number, CELSIUS)
        if number < 0:
            return ParseError(
                suffix, ParseErrorKind.OUT_OF_RANGE, echo(text), "negative", instant, retained
            )
        return reading(number, S0_UNITS[suffix.split("/")[1]])
    if OPENTHERM_RE.fullmatch(suffix) is not None:
        flag = OPENTHERM_FLAGS.get(stripped.lower())
        if flag is not None:
            return reading(flag, None)
        number = _decimal(stripped)
        if number is None:
            return fail("not a number or true/false")
        return reading(number, None)
    return None


def _decimal(text: str) -> float | None:
    """Return ``text`` as a float when it is a plain decimal number, else ``None``."""
    if len(text) > MAX_SCALAR_LENGTH or _FLOAT_RE.fullmatch(text) is None:
        return None
    return float(text)


@dataclass(frozen=True, slots=True)
class HeishaMonParser:
    """Turn messages below one HeishaMon topic base into parse results.

    Parameters
    ----------
    base
        Topic base configured in HeishaMon (``mqtt_topic_base``).
    catalogue
        Catalogued ``main/*`` topics by signal id.
    """

    base: str = DEFAULT_BASE
    catalogue: Mapping[SignalId, TopicSpec] = field(default_factory=lambda: CATALOGUE)

    def owns(self, topic: str) -> bool:
        """Whether ``topic`` lies below this parser's base."""
        return topic.startswith(self.base + "/")

    def reserves(self, topic: str) -> bool:
        """Whether ``topic`` belongs to the board itself and no plain input may read it.

        The board's own topics are ``<base>/stats``, ``<base>/LWT`` and everything at
        or below ``<base>/main`` and ``<base>/commands``; other subtrees of the base
        (``1wire``, ``s0``, ...) stay readable as plain inputs.
        """
        if not self.owns(topic):
            return False
        suffix = topic[len(self.base) + 1 :]
        if suffix in (STATS_SIGNAL, LWT_SIGNAL):
            return True
        return any(
            suffix == subtree.rstrip("/") or suffix.startswith(subtree)
            for subtree in RESERVED_SUBTREES
        )

    def parse(
        self,
        topic: str,
        payload: str | bytes,
        *,
        retained: bool,
        instant: Instant,
    ) -> ParseResult:
        """Parse one delivery.

        Parameters
        ----------
        topic
            Full MQTT topic.
        payload
            Payload as delivered.
        retained
            Whether the broker delivered it from its retained store.
        instant
            Receipt time.

        Returns
        -------
        ParseResult
            A reading for catalogued ``main/*`` topics, a heartbeat for ``stats``,
            a notice for ``LWT``, an error for unusable payloads and
            :class:`~ovenbird_core.readings.Ignored` for everything else.
        """
        if not self.owns(topic):
            return Ignored(topic, "outside_base")
        suffix = topic[len(self.base) + 1 :]
        if suffix in (STATS_SIGNAL, LWT_SIGNAL) or suffix in self.catalogue:
            text = decode_payload(payload)
            if text is None:
                return ParseError(
                    suffix,
                    ParseErrorKind.MALFORMED,
                    echo(repr(payload)),
                    "not UTF-8",
                    instant,
                    retained,
                )
            if suffix == STATS_SIGNAL:
                return parse_stats(text, retained=retained, instant=instant)
            if suffix == LWT_SIGNAL:
                return _parse_lwt(text, retained=retained, instant=instant)
            return parse_value(self.catalogue[suffix], text, retained=retained, instant=instant)
        if suffix.startswith(MAIN_PREFIX):
            return Ignored(topic, "uncatalogued")
        if suffix.startswith(COMMANDS_PREFIX):
            return Ignored(topic, "command")
        if suffix.startswith(BOARD_PREFIXES):
            text = decode_payload(payload)
            parsed = (
                None
                if text is None
                else parse_board_value(suffix, text, retained=retained, instant=instant)
            )
            if parsed is not None:
                return parsed
        return Ignored(topic, "not_used")

    def parse_message(self, message: MqttMessage) -> ParseResult:
        """Parse an :class:`MqttMessage`; see :meth:`parse`."""
        return self.parse(
            message.topic, message.payload, retained=message.retained, instant=message.instant
        )


def _parse_lwt(text: str, *, retained: bool, instant: Instant) -> LwtNotice | ParseError:
    """Parse a last-will payload (``online`` or ``offline``) into a notice or a parse error."""
    match text.strip().lower():
        case "online":
            return LwtNotice(True, instant, retained)
        case "offline":
            return LwtNotice(False, instant, retained)
        case _:
            return ParseError(
                LWT_SIGNAL,
                ParseErrorKind.MALFORMED,
                echo(text),
                "expected Online or Offline",
                instant,
                retained,
            )
