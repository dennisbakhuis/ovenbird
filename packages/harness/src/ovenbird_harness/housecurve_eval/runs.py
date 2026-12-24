"""One closed-loop run of the house-curve evaluation: its spec, its controller and its KPIs.

A :class:`RunSpec` names everything a run depends on (hashable, so it is its own cache
key and travels to a worker process): the weather scenario and replica, the arm, the
house-curve parameters, the forecast and the go-live drill. :func:`run_one` simulates it
on the reference plant with the core :class:`~ovenbird_core.control.OvenbirdController`
through :func:`ovenbird_sim.evaluate.closedloop.simulate`, the stored forecast reaching
the controller's inputs through :class:`~ovenbird_harness.simforecast.SimForecast`.

**Arms** (:data:`ARMS`): ``A`` the configured curve and the room PI (the baseline);
``B`` the house curve ``on``; ``C`` B with the forecast lead; ``D`` C with the sun's
gain fed forward (``use_sun``, which the service keeps locked; only this evaluation
switches it on). Every other setting is the mixed preset's, as in the day shift
evaluation.

**Go-live drill.** :data:`GO_LIVE_SHADOW_DAYS` days in ``shadow`` while another
controller (a PI on the room against the target plus :data:`GO_LIVE_WARM_K`, on top of
the configured curve, as HeishaMoNR did) drives the pump, then ``auto``. The KPIs count
only the days after the go-live.

**KPIs** (:func:`kpis`): the model-plan gate's row
(:func:`ovenbird_sim.evaluate.plangate.run_result`: degree-hours below comfort and below
comfort - 0.5 K, above comfort + 0.5 K, starts, electricity, writes, per kept day) plus
the largest deviation of the room below and above comfort, the largest one below in the
first 24 h after the go-live, and house-curve diagnostics from the decision records: the
share of ticks the house curve drove the curve term, the share it was clamped, the share
in which it was more than ``max_deviation_k`` from the configured curve at the filtered
outside temperature (where the intersection clamp would act), the mean distance from
the configured curve and the share of ticks the forecast lead fell back.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Final

import numpy as np

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control import OvenbirdConfig, OvenbirdController
from ovenbird_core.control.config import ForecastLeadConfig, HouseCurveConfig
from ovenbird_core.control.housecurve import HouseCurveMode
from ovenbird_core.control.protocol import Controller, StepResult
from ovenbird_core.control.state import OvenbirdState
from ovenbird_core.control.types import CommandIntent, ControlInputs, IntentKind, Mode, ReasonCode
from ovenbird_harness.housecurve_eval import weather as wx
from ovenbird_harness.simforecast import ForecastErrorModel, SimForecast
from ovenbird_sim.evaluate import plangate
from ovenbird_sim.evaluate.closedloop import LoopOptions, Trace, simulate
from ovenbird_sim.evaluate.dayshift import Replica, derived_seed
from ovenbird_sim.evaluate.sensors import SensorModel, example_profile, example_room_sensor
from ovenbird_sim.heishamon.reference import REFERENCE_PARAMS
from ovenbird_sim.model.plant import initial_state

COMFORT_C: Final = 21.0
EMITTER: Final = "mixed"
INITIAL_SETPOINT: Final = 30
INITIAL_WATER_C: Final = 28.0
OUTSIDE_NOISE_K: Final = 0.3
MASS_RANGE_C: Final = (23.0, 26.0)
DAYS: Final = 8
GO_LIVE_SHADOW_DAYS: Final = 7
GO_LIVE_DAYS: Final = 3
GO_LIVE_WARM_K: Final = 0.5
GO_LIVE_KP: Final = 2.0
GO_LIVE_TI_S: Final = 4 * 3600.0
GO_LIVE_EVERY_S: Final = 600.0
GO_LIVE: Final = "go_live"
SALT_FORECAST: Final = 30
SALT_SENSOR: Final = 8

A: Final = "A"
B: Final = "B"
C: Final = "C"
D: Final = "D"
NOISE: Final = "noise"
ARMS: Final[Mapping[str, str]] = {
    A: "configured curve + room PI (baseline)",
    B: "house curve on + room PI",
    C: "B + forecast lead",
    D: "C + sun feed-forward",
    NOISE: "baseline with another sensor-noise seed (gate calibration)",
}

type Params = tuple[tuple[str, float], ...]

PERFECT: Final = "perfect"
REALISTIC: Final = "realistic"
MISSING: Final = "missing"
OUTAGE: Final = "outage"
BIASED: Final = "biased_ahead_+3K"
FORECASTS: Final = (PERFECT, REALISTIC, MISSING, OUTAGE, BIASED)


@dataclass(frozen=True, slots=True)
class RunSpec:
    """One simulation.

    Parameters
    ----------
    scenario
        Weather scenario name (:data:`GO_LIVE` runs the drill on the ``mild`` weather).
    replica
        Replica number.
    arm
        :data:`A`, :data:`B`, :data:`C`, :data:`D` or :data:`NOISE`.
    params
        House-curve parameters ``(name, value)`` of :class:`HouseCurveConfig` (empty for
        the baseline).
    forecast
        Forecast variant (:data:`FORECASTS`).
    seed
        Base seed.
    integral_limit_k
        The house curve's integral limit (``None``: the default).
    """

    scenario: str
    replica: int
    arm: str = A
    params: Params = ()
    forecast: str = REALISTIC
    seed: int = 0
    integral_limit_k: float | None = None

    @property
    def baseline(self) -> RunSpec:
        """The paired baseline run."""
        return RunSpec(self.scenario, self.replica, A, (), REALISTIC, self.seed)

    @property
    def go_live(self) -> bool:
        """Whether the run is the go-live drill."""
        return self.scenario == GO_LIVE

    @property
    def weather_name(self) -> str:
        """The weather scenario the run uses."""
        return "mild" if self.go_live else self.scenario

    @property
    def days(self) -> int:
        """Simulated days."""
        return GO_LIVE_SHADOW_DAYS + GO_LIVE_DAYS if self.go_live else DAYS


def base_config() -> OvenbirdConfig:
    """Return the configuration of every run (mixed preset, example room sensor)."""
    return OvenbirdConfig.preset(EMITTER, comfort_room_c=COMFORT_C, room=example_profile())


def arm_config(spec: RunSpec) -> OvenbirdConfig:
    """Return the controller configuration of a spec's arm.

    Parameters
    ----------
    spec
        The run.

    Returns
    -------
    OvenbirdConfig
        The preset; with the house curve ``on`` and the spec's parameters for B, C and D,
        the forecast lead for C and D and ``use_sun`` for D.
    """
    config = base_config()
    if spec.arm in (A, NOISE):
        return config
    values: dict[str, Any] = dict(spec.params)
    values["mode"] = HouseCurveMode.ON
    values["use_sun"] = spec.arm == D
    if spec.integral_limit_k is not None:
        values["integral_limit_k"] = spec.integral_limit_k
    config = replace(config, house_curve=HouseCurveConfig(**values))
    if spec.arm in (C, D):
        config = replace(config, forecast_lead=ForecastLeadConfig(enabled=True))
    return config


def error_model(spec: RunSpec) -> ForecastErrorModel:
    """Return the forecast error model of a spec (seeded by its replica)."""
    seed = derived_seed(spec.seed, spec.replica, SALT_FORECAST)
    realistic = ForecastErrorModel.realistic(seed)
    days = spec.days * wx.DAY_S
    match spec.forecast:
        case "perfect":
            return ForecastErrorModel.perfect()
        case "missing":
            return replace(realistic, missing=True)
        case "outage":
            return replace(realistic, outage_from_s=0.35 * days, outage_to_s=0.7 * days)
        case "biased_ahead_+3K":
            return replace(realistic, ahead_bias_k=3.0)
    return realistic


@dataclass(slots=True)
class GoLive:
    """Shadow with a warmer foreign controller, then the go-live (module docstring).

    Parameters
    ----------
    inner
        ovenbird.
    config
        ovenbird's configuration (its configured curve and target).
    live_at
        Unix time of the go-live.
    """

    inner: OvenbirdController
    config: OvenbirdConfig
    live_at: float
    integral: float = 0.0
    last_write: float | None = None
    value: int = INITIAL_SETPOINT

    @property
    def name(self) -> str:
        """Ovenbird's name."""
        return self.inner.name

    def initial_state(self) -> OvenbirdState:
        """Ovenbird's initial state."""
        return self.inner.initial_state()

    def step(self, state: OvenbirdState, inputs: ControlInputs) -> StepResult[OvenbirdState]:
        """Step ovenbird in ``shadow`` with the foreign setpoint before the go-live."""
        now = inputs.now.wall.timestamp()
        if now >= self.live_at:
            return self.inner.step(state, inputs)
        result = self.inner.step(state, replace(inputs, mode=Mode.SHADOW))
        if self.last_write is None or now - self.last_write >= GO_LIVE_EVERY_S:
            self.last_write = now
            self.value = self._foreign(inputs)
        intent = CommandIntent(IntentKind.WATER_SETPOINT, self.value, ReasonCode.OVERRIDE)
        return StepResult(result.state, (intent,), result.decision)

    def _foreign(self, inputs: ControlInputs) -> int:
        """Return the foreign controller's setpoint: curve plus a PI on the warm target."""
        view = inputs.snapshot.signals.get(HeishaSignal.OUTSIDE_TEMP.value)
        outside = float(view.value) if view is not None and _number(view.value) else 5.0
        curve = self.config.base_water(outside)
        if inputs.room is None:
            return self.value
        error = COMFORT_C + GO_LIVE_WARM_K - inputs.room.value
        self.integral += GO_LIVE_KP / GO_LIVE_TI_S * error * GO_LIVE_EVERY_S
        self.integral = min(max(self.integral, -5.0), 5.0)
        return round(min(max(curve + GO_LIVE_KP * error + self.integral, 20.0), 50.0))


def _number(value: object) -> bool:
    """Whether ``value`` is a finite number (not a bool)."""
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


@dataclass(slots=True)
class Diagnostics:
    """House-curve and forecast-lead counts from the decision records of a run.

    Parameters
    ----------
    curve
        The configured curve (water at an outside temperature).
    max_deviation_k
        The house curve's deviation limit.
    kept_from
        Ticks before this unix time are not counted.
    """

    curve: Callable[[float], float]
    max_deviation_k: float
    kept_from: float
    ticks: int = 0
    applied: int = 0
    clamped: int = 0
    beyond_measured: int = 0
    fallback: int = 0
    lead_ticks: int = 0
    distance: list[float] = field(default_factory=list)

    def __call__(self, k: int, result: StepResult[Any]) -> None:
        """Count one decision.

        Parameters
        ----------
        k
            Tick index (unused).
        result
            The tick's step result.
        """
        del k
        if result.decision.at.wall.timestamp() < self.kept_from:
            return
        state = result.decision.controller_state
        self.ticks += 1
        source = state.get("outside_effective_source")
        if source is not None:
            self.lead_ticks += 1
            if source != "forecast":
                self.fallback += 1
        if not state.get("house_curve_applied"):
            return
        self.applied += 1
        value = state.get("house_curve_c")
        configured = state.get("house_curve_configured_c")
        if state.get("house_curve_clamp") is not None:
            self.clamped += 1
        if _number(value) and _number(configured):
            self.distance.append(float(value) - float(configured))  # type: ignore[arg-type]
        filtered = state.get("outside_filtered_c")
        if _number(value) and _number(filtered):
            near = self.curve(float(filtered))  # type: ignore[arg-type]
            if abs(float(value) - near) > self.max_deviation_k + 1e-9:  # type: ignore[arg-type]
                self.beyond_measured += 1

    def row(self) -> dict[str, float]:
        """Return the diagnostics as shares of the counted ticks."""
        ticks = max(self.ticks, 1)
        return {
            "hc_applied_share": self.applied / ticks,
            "hc_clamped_share": self.clamped / ticks,
            "hc_beyond_measured_share": self.beyond_measured / ticks,
            "hc_distance_mean_k": float(np.mean(self.distance)) if self.distance else 0.0,
            "hc_distance_max_abs_k": float(np.max(np.abs(self.distance))) if self.distance else 0.0,
            "lead_fallback_share": self.fallback / max(self.lead_ticks, 1),
        }


def kpis(trace: Trace, spec: RunSpec, diagnostics: Diagnostics) -> dict[str, float]:
    """Return the KPIs of a run over its kept days (module docstring).

    Parameters
    ----------
    trace
        The run.
    spec
        Its spec (the go-live drill keeps only the live days).
    diagnostics
        The counts of its decision records.

    Returns
    -------
    dict
        The gate's row plus the deviations and the diagnostics.
    """
    t0 = float(trace.t[0])
    dropped = GO_LIVE_SHADOW_DAYS - 1 if spec.go_live else 0
    first = t0 + dropped * wx.DAY_S
    keep = trace.t >= first
    sub = Trace(
        t=trace.t[keep],
        setpoint=trace.setpoint[keep],
        room_c=trace.room_c[keep],
        outlet_c=trace.outlet_c[keep],
        heat_w=trace.heat_w[keep],
        elec_w=trace.elec_w[keep],
        running=trace.running[keep],
        defrost=trace.defrost[keep],
        start=trace.start[keep],
        write=trace.write[keep],
        run_start=trace.run_start[trace.run_start >= first],
        run_length_s=trace.run_length_s[trace.run_start >= first],
        reasons=(),
        duty_writes=trace.duty_writes,
        final=trace.final,
    )
    result = plangate.run_result(sub, np.zeros(sub.t.size), trace.t[1] - trace.t[0], first)
    kept = sub.t >= first + wx.DAY_S
    room = sub.room_c[kept]
    row = dict(result.row)
    row["max_below_k"] = float(np.max(np.clip(COMFORT_C - room, 0.0, None)))
    row["max_above_k"] = float(np.max(np.clip(room - COMFORT_C, 0.0, None)))
    first_day = sub.t[kept] < first + 2 * wx.DAY_S
    row["max_below_first_day_k"] = float(np.max(np.clip(COMFORT_C - room[first_day], 0.0, None)))
    row["setpoint_mean_c"] = float(sub.setpoint[kept].mean())
    row.update(diagnostics.row())
    return row


def simulate_spec(spec: RunSpec) -> tuple[Trace, Diagnostics]:
    """Simulate one spec and return its trace and the counts of its decisions.

    Parameters
    ----------
    spec
        The run.

    Returns
    -------
    tuple
        The trace and the diagnostics.
    """
    scenario = wx.SCENARIOS[spec.weather_name]
    rep = Replica(spec.seed, spec.replica)
    case = wx.build_case(scenario, rep, spec.days)
    config = arm_config(spec)
    salt = 1 if spec.arm == NOISE else 0
    sensors = SensorModel(
        outside_noise_k=OUTSIDE_NOISE_K,
        seed=derived_seed(spec.seed, spec.replica, SALT_SENSOR, salt),
        room=example_room_sensor(config.room),
    )
    feed = None
    if config.forecast_lead.enabled:
        feed = SimForecast.of(
            case.weather,
            error_model(spec),
            case.told,
            lead_h=config.forecast_lead.lead_h,
            bias_window_h=config.forecast_lead.bias_window_h,
        )
    options = LoopOptions(initial_setpoint=INITIAL_SETPOINT, sensors=sensors, forecast_feed=feed)
    t0 = case.weather.t0
    t_mass = MASS_RANGE_C[0] + rep.u(7) * (MASS_RANGE_C[1] - MASS_RANGE_C[0])
    start = initial_state(REFERENCE_PARAMS, COMFORT_C, t_mass=t_mass, t_water=INITIAL_WATER_C)
    controller: Controller[Any] = OvenbirdController(config)
    kept_from = t0 + (GO_LIVE_SHADOW_DAYS if spec.go_live else 1) * wx.DAY_S
    if spec.go_live:
        controller = GoLive(OvenbirdController(config), config, t0 + GO_LIVE_SHADOW_DAYS * wx.DAY_S)
    diagnostics = Diagnostics(config.base_water, config.house_curve.max_deviation_k, kept_from)
    trace = simulate(controller, REFERENCE_PARAMS, case.weather, start, options, diagnostics)
    return trace, diagnostics


def run_one(spec: RunSpec) -> dict[str, float]:
    """Simulate one run and return its KPIs (top level, for a process pool)."""
    trace, diagnostics = simulate_spec(spec)
    return kpis(trace, spec, diagnostics)
