"""Closed loop with a forecast feed: the stored forecast reaches the controller's inputs."""

from dataclasses import dataclass, field, replace

import numpy as np

from ovenbird_core.control import OvenbirdConfig, OvenbirdController
from ovenbird_core.control.config import ForecastLeadConfig
from ovenbird_core.control.forecast import ForecastHour, StoredForecast
from ovenbird_core.control.protocol import StepResult
from ovenbird_core.instant import Instant
from ovenbird_sim.evaluate.closedloop import LoopOptions, Weather, simulate
from ovenbird_sim.model.building import BuildingParams
from ovenbird_sim.model.heatpump import HeatPumpParams
from ovenbird_sim.model.plant import PlantParams, initial_state

PARAMS = PlantParams(HeatPumpParams(), BuildingParams(c_air=3.0e7, h_air_out=250.0))
T0 = 1_793_232_000.0
OUTSIDE_C = 3.0
AHEAD_C = 1.0


@dataclass
class Feed:
    """A forecast feed that is 2 K colder ahead and records what it was given."""

    readings: list[float | None] = field(default_factory=list)

    def stored(self, now: Instant, outside_reading: float | None) -> StoredForecast:
        """Return a forecast issued this hour, with every future hour at :data:`AHEAD_C`."""
        self.readings.append(outside_reading)
        ts = now.wall.timestamp()
        hour = ts - ts % 3600.0
        rows = tuple(
            ForecastHour(hour + k * 3600.0, OUTSIDE_C if k <= 0 else AHEAD_C, 0.0)
            for k in range(-24, 9)
        )
        return StoredForecast(rows, hour, ())


def test_the_feed_reaches_the_inputs_and_sees_the_outside_reading() -> None:
    """With the lead on, the record carries the forecast-effective value the feed implies."""
    n = 6 * 60
    weather = Weather(T0, 60.0, np.full(n, OUTSIDE_C), np.zeros(n), ((np.arange(n) / 60.0) % 24.0))
    config = OvenbirdConfig.preset("mixed", comfort_room_c=21.0)
    config = replace(config, forecast_lead=ForecastLeadConfig(enabled=True, bias_window_h=0.0))
    feed = Feed()
    states: list[dict[str, object]] = []

    def keep(k: int, result: StepResult[object]) -> None:
        """Keep the decision's controller state."""
        del k
        states.append(dict(result.decision.controller_state))

    simulate(
        OvenbirdController(config),
        PARAMS,
        weather,
        initial_state(PARAMS, 21.0, t_mass=23.0, t_water=26.0),
        LoopOptions(initial_setpoint=30, forecast_feed=feed),
        keep,
    )
    assert len(feed.readings) == n
    assert all(r == OUTSIDE_C for r in feed.readings[5:])
    late = states[-1]
    assert late["outside_effective_source"] == "forecast"
    effective = late["outside_effective_c"]
    assert isinstance(effective, float)
    assert effective < OUTSIDE_C - 0.5


def test_without_a_feed_no_forecast_is_given() -> None:
    """The lead on without a feed falls back for want of a forecast."""
    n = 30
    weather = Weather(T0, 60.0, np.full(n, OUTSIDE_C), np.zeros(n), np.zeros(n))
    config = replace(
        OvenbirdConfig.preset("mixed", comfort_room_c=21.0),
        forecast_lead=ForecastLeadConfig(enabled=True),
    )
    states: list[dict[str, object]] = []
    simulate(
        OvenbirdController(config),
        PARAMS,
        weather,
        initial_state(PARAMS, 21.0),
        LoopOptions(initial_setpoint=30),
        lambda k, r: states.append(dict(r.decision.controller_state)),
    )
    assert states[-1]["outside_effective_reason"] == "no_forecast"
