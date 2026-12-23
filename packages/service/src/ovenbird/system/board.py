"""HeishaMon board health: read-error rates, reconnect bursts, LWT cycles and the alarms.

The board publishes a ``stats`` message every few seconds and an ``LWT`` notice when its
MQTT session ends or starts. :class:`BoardWatch` keeps one counter sample per minute for
two hours, so the rates of the last hour come from counter differences; a board restart
(uptime going back other than by the 32-bit ``millis()`` wrap after 49.7 days, a counter
going down) empties the samples, because the counters start
from zero again. A counter above :data:`~ovenbird_core.heishamon.MAX_COUNTER` is left
out. A non-retained ``Offline`` notice is counted per local day, at most one per
:data:`SAMPLE_GAP_S`; the counts are kept in memory and written to the fact
``heishamon_lwt_days`` (kept 60 days) at most once per :data:`LWT_PERSIST_S`, so they
survive restarts of the service.

The board alarms are in :mod:`ovenbird.system.boardalarms`.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ovenbird_core import Heartbeat, Instant, LwtNotice
from ovenbird_core.heishamon import MAX_COUNTER, uptime_went_back

if TYPE_CHECKING:
    from ovenbird.system.facts import Facts

LOGGER = logging.getLogger("ovenbird.board")
READ_KINDS: Final = (
    "bad_crc_reads",
    "bad_header_reads",
    "too_short_reads",
    "too_long_reads",
    "timeout_reads",
)
COUNTERS: Final = ("total_reads", "good_reads", *READ_KINDS)
WINDOW_S: Final = 3600.0
KEEP_S: Final = 7200.0
SAMPLE_GAP_S: Final = 55.0
MIN_READS: Final = 50
LWT_FACT: Final = "heishamon_lwt_days"
LWT_KEEP_DAYS: Final = 60
LWT_PERSIST_S: Final = 60.0
HEAP_SAMPLES: Final = 3


@dataclass(frozen=True, slots=True)
class BoardLimits:
    """The thresholds of the board alarms.

    Parameters
    ----------
    enabled
        Whether the board alarms run at all.
    read_error_pct_max
        Failed pump reads in percent of all reads in the last hour.
    reconnects_per_hour_max
        MQTT reconnects within the last hour.
    free_heap_min_bytes
        Lowest free heap the board may report; it must stay below the free heap of a healthy
        ESP8266 board, which reports far less than an ESP32.
    wifi_min_pct
        Weakest Wi-Fi signal in percent (not applied without Wi-Fi).
    """

    enabled: bool = True
    read_error_pct_max: float = 5.0
    reconnects_per_hour_max: int = 6
    free_heap_min_bytes: int = 6_000
    wifi_min_pct: int = 25


@dataclass(frozen=True, slots=True)
class ReadRates:
    """Failed pump reads over a window, from counter differences.

    Parameters
    ----------
    window_s
        Seconds between the first and the last counter sample used.
    reads
        Reads in the window.
    error_pct
        Failed reads in percent of ``reads``.
    kinds
        Failed reads per kind in percent of ``reads``.
    """

    window_s: float
    reads: int
    error_pct: float
    kinds: dict[str, float]

    def to_json(self) -> dict[str, Any]:
        """Return the API form."""
        return {
            "window_s": round(self.window_s),
            "reads": self.reads,
            "error_pct": round(self.error_pct, 3),
            "kinds": {name: round(value, 3) for name, value in self.kinds.items()},
        }


@dataclass(frozen=True, slots=True)
class _Point:
    """One counter sample."""

    ts: float
    reconnects: int | None
    counters: dict[str, int]


@dataclass
class BoardWatch:
    """The latest ``stats`` of the board, its recent counters and its LWT cycles.

    Attributes
    ----------
    latest
        The last live heartbeat.
    restarts
        Board restarts seen by this service instance (counter resets).
    """

    latest: Heartbeat | None = None
    restarts: int = 0
    facts: Facts | None = None
    timezone: Callable[[], str] = lambda: "UTC"
    _points: deque[_Point] = field(default_factory=deque)
    _memory: dict[str, int] = field(default_factory=dict)
    _heaps: deque[int | None] = field(default_factory=lambda: deque(maxlen=HEAP_SAMPLES))
    _days: dict[str, int] | None = None
    _counted_at: float | None = None
    _persisted_at: float | None = None
    _unsaved: bool = False

    def attach(self, facts: Facts, timezone: Callable[[], str]) -> None:
        """Keep the LWT days in ``facts`` and read the local time zone from ``timezone``."""
        self.facts = facts
        self.timezone = timezone
        self._days = None
        self._persisted_at = None
        self._unsaved = False

    def observe(self, item: object) -> bool:
        """Take a live heartbeat or LWT notice; ``True`` when a new counter sample was kept.

        Parameters
        ----------
        item
            A parse result; anything but a live heartbeat or ``Offline`` notice is ignored.
        """
        if isinstance(item, LwtNotice):
            if not item.retained and not item.online:
                self._count_offline(item.observed)
            self._persist(item.observed.wall.timestamp())
            return False
        if not isinstance(item, Heartbeat) or item.retained:
            return False
        previous = self.latest
        self.latest = item
        ts = item.observed.wall.timestamp()
        self._persist(ts)
        counters = {
            name: value
            for name in COUNTERS
            if isinstance(value := getattr(item, name, None), int) and 0 <= value <= MAX_COUNTER
        }
        if self._restarted(previous, item, counters):
            self._points.clear()
            self._heaps.clear()
            self.restarts += 1
        elif self._points and ts - self._points[-1].ts < SAMPLE_GAP_S:
            return False
        self._points.append(_Point(ts, item.mqtt_reconnects, counters))
        self._heaps.append(item.free_heap_bytes)
        while self._points and ts - self._points[0].ts > KEEP_S:
            self._points.popleft()
        return True

    def _restarted(
        self, previous: Heartbeat | None, item: Heartbeat, counters: dict[str, int]
    ) -> bool:
        """Whether the board's uptime or a counter went back since the last sample."""
        if previous is None or not self._points:
            return False
        if (
            item.uptime_s is not None
            and previous.uptime_s is not None
            and uptime_went_back(previous.uptime_s, item.uptime_s)
        ):
            return True
        last = self._points[-1]
        if any(counters.get(name, 0) < value for name, value in last.counters.items()):
            return True
        return (
            item.mqtt_reconnects is not None
            and last.reconnects is not None
            and item.mqtt_reconnects < last.reconnects
        )

    def recent_heaps(self) -> list[int | None]:
        """Return the free heap of the last :data:`HEAP_SAMPLES` counter samples, oldest first."""
        return list(self._heaps)

    def _window(self, window_s: float) -> tuple[_Point, _Point] | None:
        """Return the oldest sample within ``window_s`` of the newest and the newest."""
        if len(self._points) < 2:
            return None
        newest = self._points[-1]
        oldest = next((point for point in self._points if newest.ts - point.ts <= window_s), None)
        if oldest is None or oldest is newest:
            return None
        return oldest, newest

    def read_rates(self, window_s: float = WINDOW_S) -> ReadRates | None:
        """Return the failed reads of the last ``window_s``; ``None`` without enough reads."""
        pair = self._window(window_s)
        if pair is None:
            return None
        first, last = pair
        reads = last.counters.get("total_reads", 0) - first.counters.get("total_reads", 0)
        if reads < MIN_READS:
            return None
        kinds = {
            name: 100.0 * max(0, last.counters.get(name, 0) - first.counters.get(name, 0)) / reads
            for name in READ_KINDS
            if name in last.counters
        }
        if "good_reads" in last.counters and "good_reads" in first.counters:
            good = last.counters["good_reads"] - first.counters["good_reads"]
            error = 100.0 * max(0, reads - good) / reads
        else:
            error = sum(kinds.values())
        return ReadRates(last.ts - first.ts, reads, error, kinds)

    def reconnects(self, window_s: float = WINDOW_S) -> int | None:
        """Return the MQTT reconnects in the last ``window_s``; ``None`` when unknown."""
        pair = self._window(window_s)
        if pair is None:
            return None
        first, last = pair
        if first.reconnects is None or last.reconnects is None:
            return None
        return last.reconnects - first.reconnects

    def _zone(self) -> ZoneInfo:
        """Return the local time zone, UTC when it is not valid."""
        try:
            return ZoneInfo(self.timezone())
        except ZoneInfoNotFoundError, ValueError:
            return ZoneInfo("UTC")

    def _stored(self) -> dict[str, int]:
        """Return the Offline counts by local day, read from the facts once."""
        if self.facts is None:
            return self._memory
        if self._days is None:
            value = self.facts.get(LWT_FACT)
            self._days = (
                {str(day): count for day, count in value.items() if isinstance(count, int)}
                if isinstance(value, dict)
                else {}
            )
        return self._days

    def _count_offline(self, at: Instant) -> None:
        """Count a live Offline notice on its local day and drop days older than 60.

        A notice within :data:`SAMPLE_GAP_S` of the last counted one is not counted.
        """
        ts = at.wall.timestamp()
        if self._counted_at is not None and 0.0 <= ts - self._counted_at < SAMPLE_GAP_S:
            return
        self._counted_at = ts
        day = at.wall.astimezone(self._zone()).date()
        days = self._stored()
        days[day.isoformat()] = days.get(day.isoformat(), 0) + 1
        oldest = (day - timedelta(days=LWT_KEEP_DAYS)).isoformat()
        kept = {key: value for key, value in days.items() if key > oldest}
        if self.facts is None:
            self._memory = kept
            return
        self._days = kept
        self._unsaved = True

    def _persist(self, ts: float) -> None:
        """Write unsaved Offline counts to the facts unless they were written within a minute."""
        if self._persisted_at is not None and 0.0 <= ts - self._persisted_at < LWT_PERSIST_S:
            return
        if self.flush():
            self._persisted_at = ts

    def flush(self) -> bool:
        """Write unsaved Offline counts to the facts now; return whether anything was written."""
        if self.facts is None or not self._unsaved or self._days is None:
            return False
        self.facts.set(LWT_FACT, dict(self._days))
        self._unsaved = False
        return True

    def offline_days(self, today: date, days: int = 30) -> list[dict[str, Any]]:
        """Return the Offline counts of the last ``days`` local days, oldest first.

        Parameters
        ----------
        today
            The local date of now.
        days
            How many days to list, ending with ``today``.
        """
        stored = self._stored()
        span = [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
        return [{"date": day.isoformat(), "count": stored.get(day.isoformat(), 0)} for day in span]

    def local_today(self, now: Instant) -> date:
        """Return the local date of ``now``."""
        return now.wall.astimezone(self._zone()).date()

    def uptime_age(self, now: Instant) -> float | None:
        """Return the seconds since the last live heartbeat; ``None`` before the first."""
        if self.latest is None:
            return None
        return max(0.0, now.since(self.latest.observed))


def board_body(watch: BoardWatch, limits: BoardLimits, now: Instant) -> dict[str, Any]:
    """Return the board half of ``GET api/v1/system/heishamon``.

    Parameters
    ----------
    watch
        The board's recent numbers.
    limits
        The alarm limits, shown beside the numbers.
    now
        Current instant.
    """
    beat = watch.latest
    rates = watch.read_rates()
    wifi = beat.wifi_pct if beat is not None else None
    lwt_days = watch.offline_days(watch.local_today(now))
    return {
        "known": beat is not None,
        "age_s": None if beat is None else round(watch.uptime_age(now) or 0.0, 1),
        "firmware": beat.version if beat is not None else None,
        "board": beat.board if beat is not None else None,
        "uptime_s": beat.uptime_s if beat is not None else None,
        "wired": wifi is not None and wifi < 0,
        "wifi_pct": wifi if wifi is not None and wifi >= 0 else None,
        "voltage_v": beat.voltage_v if beat is not None else None,
        "free_memory_pct": beat.free_memory_pct if beat is not None else None,
        "free_heap_bytes": beat.free_heap_bytes if beat is not None else None,
        "mqtt_reconnects": beat.mqtt_reconnects if beat is not None else None,
        "rules_active": beat.rules_active if beat is not None else None,
        "restarts_seen": watch.restarts,
        "reads": None if rates is None else rates.to_json(),
        "reconnects_hour": watch.reconnects(),
        "lwt_offline_days": lwt_days,
        "limits": {
            "enabled": limits.enabled,
            "read_error_pct_max": limits.read_error_pct_max,
            "reconnects_per_hour_max": limits.reconnects_per_hour_max,
            "free_heap_min_bytes": limits.free_heap_min_bytes,
            "wifi_min_pct": limits.wifi_min_pct,
        },
    }
