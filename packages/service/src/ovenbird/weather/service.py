"""The weather component: fetch a forecast every hour and store it as issued.

Off unless ``weather_enabled`` is set **and** a location is known: the manual
coordinates (``weather_latitude``/``weather_longitude``, source ``manual`` or
``browser``), else Home Assistant's ``zone.home`` (source ``ha_zone_home``). The
coordinates leave the house rounded to 0.01°. Each issue is written to ``history.db``
(table ``forecast``) through the history writer; it is shown only (a plan rule can
read it back through :mod:`ovenbird.control.forecastread`). Its health check ``weather`` is
``disabled``, ``starting`` (enabled, no issue yet), ``ok`` or ``stale`` (newest issue older than
3 h); it never affects readiness.

With the same switch and location the component also backfills the **archive**: the
daily mean temperatures of Open-Meteo's archive API from 1991 on (the 30-year climate
normals, and the history before ovenbird's first day) into ``history.db`` (table
``weather_day``). It runs in at most :data:`ARCHIVE_CHUNKS_PER_POLL` requests per
minute (a request covers up to five years), oldest first, and then once a day for the
days since; a failure backs off like the forecast. Without the switch, a location, a
history file or in simulation mode it never touches the network.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

from ovenbird.backoff import Backoff
from ovenbird.clock import Clock, Sleep
from ovenbird.history.forecast import ForecastRow, latest_issue
from ovenbird.history.weatherdays import (
    WeatherDayRow,
    archive_bounds,
    archive_location,
    same_place,
)
from ovenbird.insight.degreedays import NORMAL_FIRST_YEAR
from ovenbird.weather.providers import (
    ARCHIVE_LAG_DAYS,
    Forecast,
    HourlySeries,
    OpenMeteoArchive,
    OpenMeteoProvider,
    SimulatedProvider,
    WeatherError,
    WeatherProvider,
    archive_chunks,
    rounded,
    synthetic_series,
)
from ovenbird_core import Instant

if TYPE_CHECKING:
    from ovenbird.config import Settings

LOGGER = logging.getLogger("ovenbird.weather")
FETCH_INTERVAL_S: Final = 3600.0
POLL_S: Final = 60.0
STALE_AFTER_S: Final = 3 * 3600.0
RETRY_INITIAL_S: Final = 60.0
RETRY_CAP_S: Final = 3600.0
HA_ZONE_HOME: Final = "ha_zone_home"
STATUSES: Final = ("disabled", "starting", "ok", "stale")
ARCHIVE_CHUNKS_PER_POLL: Final = 2
ARCHIVE_REFRESH_S: Final = 86_400.0


class ArchiveProvider(Protocol):
    """Where archive days come from (Open-Meteo's archive API)."""

    def fetch_daily(
        self, latitude: float, longitude: float, start: date, end: date
    ) -> dict[date, float]:
        """Return the daily mean temperatures from ``start`` to ``end``.

        Parameters
        ----------
        latitude, longitude
            Location in decimal degrees.
        start, end
            First and last day.
        """
        ...


class WeatherDaySink(Protocol):
    """Where archive days go (the history writer)."""

    def offer_weather_days(self, rows: list[WeatherDayRow]) -> None:
        """Queue archive days."""
        ...


def build_archive(settings: Settings) -> ArchiveProvider | None:
    """Return the archive provider, ``None`` in simulation mode (it never goes online)."""
    return None if settings.simulation else OpenMeteoArchive()


class ForecastSink(Protocol):
    """Where forecast rows go (the history writer)."""

    def offer_forecast(self, rows: list[ForecastRow]) -> None:
        """Queue the rows of one issue."""
        ...


@dataclass(frozen=True, slots=True)
class Location:
    """Where the forecast is for.

    Parameters
    ----------
    latitude, longitude
        Decimal degrees, rounded to 0.01°.
    source
        ``ha_zone_home``, ``manual`` or ``browser``.
    """

    latitude: float
    longitude: float
    source: str

    def to_json(self) -> dict[str, float | str]:
        """Return the API form."""
        return {"latitude": self.latitude, "longitude": self.longitude, "source": self.source}


def build_provider(settings: Settings) -> WeatherProvider:
    """Return the provider for the installation: simulated in simulation mode, else Open-Meteo.

    In simulation mode the series is the simulator's weather cache
    (``OVENBIRD_WEATHER_SIM_FILE``) when it can be read, else a synthetic winter.
    """
    if not settings.simulation:
        return OpenMeteoProvider()
    path = settings.weather_sim_file
    if path is not None:
        try:
            return SimulatedProvider(HourlySeries.load(path))
        except (OSError, ValueError) as exc:
            LOGGER.warning("cannot read the simulated weather %s (%s); synthetic", path, exc)
    start = settings.clock_start.timestamp() if settings.clock_start is not None else 0.0
    return SimulatedProvider(synthetic_series(start))


def forecast_rows(forecast: Forecast) -> list[ForecastRow]:
    """Return the stored rows of one issue."""
    return [
        ForecastRow(
            forecast.issued_ts,
            hour.target_ts,
            hour.temp_c,
            hour.radiation_wm2,
            hour.cloud_pct,
            hour.wind_ms,
        )
        for hour in forecast.hours
    ]


class WeatherService:
    """Fetch, store and report the forecast (see the module docstring).

    Parameters
    ----------
    settings
        Effective settings (updated by :meth:`reconfigure`).
    clock
        Service clock.
    provider
        Forecast provider.
    sink
        Receives the rows of every issue; ``None`` keeps them in memory only.
    home
        Returns Home Assistant's ``zone.home`` coordinates, when known.
    sleep
        Sleeps on the service clock.
    history_path
        ``history.db`` (the newest stored issue after a restart, the stored archive days).
    archive
        Archive provider; ``None`` keeps the archive backfill off.
    day_sink
        Receives the archive days; ``None`` keeps the archive backfill off.
    """

    def __init__(
        self,
        settings: Settings,
        clock: Clock,
        provider: WeatherProvider,
        *,
        sink: ForecastSink | None = None,
        home: Callable[[], tuple[float, float] | None] | None = None,
        sleep: Sleep | None = None,
        history_path: Path | None = None,
        archive: ArchiveProvider | None = None,
        day_sink: WeatherDaySink | None = None,
    ) -> None:
        self.settings = settings
        self.clock = clock
        self.provider = provider
        self.sink = sink
        self.home = home
        self._sleep = sleep
        self.history_path = history_path
        self.archive = archive
        self.day_sink = day_sink
        self.archive_error: str | None = None
        self.archive_days = 0
        self._archive_due = 0.0
        self._archive_through: date | None = None
        self._archive_for: tuple[float, float] | None = None
        self._archive_backoff = Backoff(initial=RETRY_INITIAL_S, cap=RETRY_CAP_S)
        self.latest: Forecast | None = None
        self.issued_ts: float | None = None
        self.last_error: str | None = None
        self.fetches = 0
        self._due = 0.0
        self._location: Location | None = None
        self._backoff = Backoff(initial=RETRY_INITIAL_S, cap=RETRY_CAP_S)
        if history_path is not None:
            try:
                self.issued_ts = latest_issue(history_path, clock().wall.timestamp())
            except Exception:
                LOGGER.exception("cannot read the stored forecasts")
            if self.issued_ts is not None:
                self._due = self.issued_ts + FETCH_INTERVAL_S

    def location(self) -> Location | None:
        """Return the forecast location, or ``None`` when none is known."""
        settings = self.settings
        lat, lon = settings.weather_latitude, settings.weather_longitude
        if lat is not None and lon is not None:
            return Location(rounded(lat), rounded(lon), settings.weather_location_source)
        home = self.home() if self.home is not None else None
        if home is None:
            return None
        return Location(rounded(home[0]), rounded(home[1]), HA_ZONE_HOME)

    @property
    def enabled(self) -> bool:
        """Whether forecasts are fetched (opted in and a location known)."""
        return self.settings.weather_enabled and self.location() is not None

    def disabled_reason(self) -> str | None:
        """Why no forecast is fetched, if it is not."""
        if not self.settings.weather_enabled:
            return "weather_enabled is off"
        if self.location() is None:
            return "no location: set one, or connect Home Assistant (zone.home)"
        return None

    def reconfigure(self, settings: Settings) -> None:
        """Follow a new configuration; a changed location is fetched at once."""
        before = self.location() if self.settings.weather_enabled else None
        self.settings = settings
        after = self.location() if settings.weather_enabled else None
        if after != before:
            self._due = 0.0
            self._backoff.reset()

    def age(self, now: Instant | None = None) -> float | None:
        """Seconds since the newest issue, if any."""
        if self.issued_ts is None:
            return None
        moment = now or self.clock()
        return max(0.0, moment.wall.timestamp() - self.issued_ts)

    def status(self, now: Instant | None = None) -> str:
        """Return the ``weather`` health check (``disabled``/``starting``/``ok``/``stale``)."""
        if not self.enabled:
            return "disabled"
        age = self.age(now)
        if age is None:
            return "starting"
        return "ok" if age <= STALE_AFTER_S else "stale"

    async def poll_once(self) -> bool:
        """Fetch when due; returns whether a new issue was stored."""
        if not self.enabled:
            return False
        location = self.location()
        now = self.clock().wall.timestamp()
        if location is None or now < self._due:
            return False
        try:
            forecast = await asyncio.to_thread(
                self.provider.fetch, location.latitude, location.longitude, now
            )
        except WeatherError as exc:
            delay = self._backoff.next_delay()
            self._due = now + delay
            self.last_error = str(exc)
            LOGGER.warning("weather fetch failed (%s); retrying in %.0f s", exc, delay)
            return False
        self._backoff.reset()
        self.latest = forecast
        self.issued_ts = forecast.issued_ts
        self._location = location
        self.last_error = None
        self.fetches += 1
        self._due = now + FETCH_INTERVAL_S
        if self.sink is not None:
            self.sink.offer_forecast(forecast_rows(forecast))
        LOGGER.info(
            "%s forecast stored: %d hours for %.2f, %.2f",
            self.provider.name,
            len(forecast.hours),
            location.latitude,
            location.longitude,
        )
        return True

    def archive_gap(
        self, now_ts: float, location: Location | None = None
    ) -> tuple[date, date] | None:
        """Return the first and last archive day still to fetch, ``None`` when it is caught up.

        Parameters
        ----------
        now_ts
            Current unix time.
        location
            The location the archive is for; stored days fetched for another place
            (further than :data:`~ovenbird.history.weatherdays.SAME_PLACE_KM`) do not count.
        """
        if self.history_path is None:
            return None
        last = datetime.fromtimestamp(now_ts, UTC).date() - timedelta(days=ARCHIVE_LAG_DAYS)
        stored = archive_bounds(self.history_path)
        if stored is not None and location is not None:
            fetched_for = archive_location(self.history_path)
            if fetched_for is not None and not same_place(
                fetched_for, (location.latitude, location.longitude)
            ):
                stored = None
        through = stored[1] if stored is not None else None
        if self._archive_through is not None and (
            through is None or self._archive_through > through
        ):
            through = self._archive_through
        if through is not None:
            through = min(through, last)
        first = date(NORMAL_FIRST_YEAR, 1, 1) if through is None else through + timedelta(days=1)
        return (first, last) if first <= last else None

    async def poll_archive(self) -> bool:
        """Fetch the next archive days when due; returns whether days were handed over."""
        if (
            self.archive is None
            or self.day_sink is None
            or self.history_path is None
            or not self.enabled
        ):
            return False
        location = self.location()
        now = self.clock().wall.timestamp()
        if location is None or now < self._archive_due:
            return False
        point = (location.latitude, location.longitude)
        if self._archive_for is not None and not same_place(self._archive_for, point):
            self._archive_through = None
        self._archive_for = point
        gap = self.archive_gap(now, location)
        if gap is None:
            self._archive_due = now + ARCHIVE_REFRESH_S
            return False
        handed = 0
        for start, end in archive_chunks(*gap)[:ARCHIVE_CHUNKS_PER_POLL]:
            try:
                days = await asyncio.to_thread(
                    self.archive.fetch_daily, location.latitude, location.longitude, start, end
                )
            except WeatherError as exc:
                delay = self._archive_backoff.next_delay()
                self._archive_due = now + delay
                self.archive_error = str(exc)
                LOGGER.warning("weather archive fetch failed (%s); retrying in %.0f s", exc, delay)
                return handed > 0
            self._archive_backoff.reset()
            self.archive_error = None
            self.day_sink.offer_weather_days(
                [
                    WeatherDayRow(
                        day, mean, now, latitude=location.latitude, longitude=location.longitude
                    )
                    for day, mean in sorted(days.items())
                ]
            )
            self._archive_through = end
            self.archive_days += len(days)
            handed += len(days)
            LOGGER.info("weather archive: %d day(s) from %s to %s stored", len(days), start, end)
        self._archive_due = (
            now if self.archive_gap(now, location) is not None else now + ARCHIVE_REFRESH_S
        )
        return handed > 0

    async def run(self) -> None:
        """Poll forever on the service clock (the supervisor restarts it after a failure)."""
        if self._sleep is None:
            raise RuntimeError("WeatherService.run needs a sleep function")
        while True:
            await self.poll_once()
            await self.poll_archive()
            await self._sleep(POLL_S)
