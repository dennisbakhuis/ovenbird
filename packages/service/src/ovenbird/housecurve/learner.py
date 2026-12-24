"""The house-curve learner: heat loss with sun, the floor figure and the cycling calibration.

Steady state only, over the last :data:`WINDOW_DAYS` local days of ``history.db``; Shadow
days count (they describe the house, not the controller).

Heat loss (``P = H dT - G0 - a GHI``)
    The house basics' qualifying days (stove and its tail, away, data gaps and mild days
    left out; :func:`ovenbird.housecurve.days.exclusion_of` adds hot-water days), paired
    into the basics' 48 h windows. When most qualifying days have a stored irradiance,
    the windows' mean irradiance is a second regressor (least squares on ``dT``, 1 and
    GHI): ``a`` is kept when the irradiance varies (sd at least :data:`SUN_MIN_SD`) and
    its t value is at least :data:`SUN_MIN_T`, otherwise it is the prior
    :data:`PRIOR_SUN_W_PER_WM2`. ``H`` and ``G0`` then come from the basics' robust fit
    (:func:`ovenbird.insight.basics.fit_heat_loss`) of ``P + a GHI``. Without irradiance
    the fit is the basics' one on ``P`` and ``G`` holds the average sun. With the sun
    feed-forward off (the default) the free heat the curve uses is ``G = G0 + a x`` the
    mean irradiance of the last :data:`SUN_MEAN_DAYS` days; with it on the curve takes
    ``G0`` and the controller subtracts ``a x`` the forecast irradiance itself, so the sun
    is never counted twice. A candidate keeps both (``g0_w``, ``g_mean_sun_w``) and the
    approval writes the one that matches the sun switch at that time.

Floor figure ``K``
    The basics' emitter fit over the run hours of the window (wood-stove hours left out);
    ``K_s = K / (1 + K / 2W)`` at the mean flow of those hours, with the controller's
    :func:`~ovenbird_core.control.housecurve.effective_emitter` (one ``c_p`` convention).
    Without a mean flow no candidate is made (``emitter_no_flow``).

Every water temperature (backtest, curves, forecast) comes from the controller's
:func:`~ovenbird_core.control.housecurve.house_curve` through :meth:`CurveContext.evaluate`,
which adds the safety bounds the controller's safety stage applies after it.

Cycling calibration (``c(Q) = c_full + c_cycle x max(0, 1 - Q / Q_full)``)
    Per calibration day ``delta = mean setpoint - mean room - Q / K_s`` with ``Q`` the
    *modelled* heat need of that day (``H (room - outside) - G0 - a GHI``, the same ``Q``
    the controller computes; the measured heat would make the fit depend on the
    controller's own output), least squares of ``delta`` on the hinge. A calibration day
    qualifies for the loss fit, has a setpoint, held the room (mean within
    :data:`ROOM_HELD_K` of the comfort target, trend within :data:`ROOM_TREND_K` per day)
    and is not the first day under ovenbird (go-live). Once
    :data:`OVENBIRD_CALIBRATION_DAYS` such days were controlled by ovenbird only those
    are used. ``c_cycle`` is fitted only with :data:`MIN_LOW_LOAD_DAYS` days below
    ``Q_full``; otherwise ``c_cycle`` is the prior and ``c_full`` the mean of
    ``delta - c_cycle x hinge``. A parameter that cannot be fitted takes the WS1 prior and
    is listed in ``priors``; ``sources`` says per parameter ``prior``,
    ``fit_other_controller`` or ``fit_ovenbird``.

Candidate rules
    At least :data:`MIN_DAYS` days in the loss fit spanning :data:`MIN_SPAN_K` of ``dT``,
    a credible ``K`` (at least 100 run hours on 7 days) and :data:`MIN_CALIBRATION_DAYS`
    calibration days; any rule that fails is a reason and the candidate is not credible.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, Final, Literal

from ovenbird.housecurve.days import HouseDay, read_days
from ovenbird.insight.basics import (
    CREDIBLE_HOUR_DAYS,
    CREDIBLE_HOURS,
    EmitterFit,
    Exclusions,
    HeatLossFit,
    LineFit,
    LossPoint,
    _stove_hour,
    away_spans,
    fit_emitter,
    fit_heat_loss,
    fit_line,
    loss_points,
    stove_spans,
    t_critical,
)
from ovenbird.insight.daily import DayFigures, HeatingHour, day_figures, heating_hours, local_days
from ovenbird_core.control.config import HouseCurveConfig
from ovenbird_core.control.housecurve import (
    HouseCurveParams,
    HouseCurveResult,
    effective_emitter,
    house_curve,
    params_issue,
)

type ParamSource = Literal["prior", "fit_other_controller", "fit_ovenbird"]
type Band = tuple[float, float]
type Clamp = Literal["deviation_low", "deviation_high", "safety_low", "safety_high"]

DEFAULT_MAX_DEVIATION_K: Final = HouseCurveConfig().max_deviation_k
DEFAULT_Q_FULL_W: Final = HouseCurveConfig().q_full_w

WINDOW_DAYS: Final = 60
MIN_DAYS: Final = 20
MIN_SPAN_K: Final = 6.0
MIN_CALIBRATION_DAYS: Final = 14
MIN_LOW_LOAD_DAYS: Final = 3
OVENBIRD_CALIBRATION_DAYS: Final = 14
SUN_MIN_SD: Final = 20.0
SUN_MIN_T: Final = 3.0
SUN_MIN_WINDOWS: Final = 5
SUN_MEAN_DAYS: Final = 14
ROOM_HELD_K: Final = 0.5
ROOM_TREND_K: Final = 0.5
C_CYCLE_RANGE: Final = (0.0, 6.0)
BACKTEST_DAYS: Final = 7
DESIGN_OUTSIDE_C: Final = -10.0
PRIOR_C_CYCLE_K: Final = 2.5
PRIOR_C_FULL_K: Final = 0.5
PRIOR_SUN_W_PER_WM2: Final = 10.0
PRIOR_SUN_BAND: Final = (0.0, 20.0)
PRIOR_C_CYCLE_BAND: Final = (1.0, 4.0)
PRIOR_C_FULL_HALF_K: Final = 0.5
PARAMETERS: Final = ("h", "g", "sun", "k", "c_full", "c_cycle", "q_full")


@dataclass(frozen=True, slots=True)
class CurveContext:
    """What the curve is clamped to and whether the sun feeds forward.

    Parameters
    ----------
    configured
        The configured heating curve (water at an outside temperature).
    safety
        The safety bounds ``(low, high)`` at an outside temperature.
    max_deviation_k
        Largest distance from the configured curve.
    use_sun
        The sun feed-forward is on.
    """

    configured: Callable[[float], float]
    safety: Callable[[float], tuple[float, float]]
    max_deviation_k: float = DEFAULT_MAX_DEVIATION_K
    use_sun: bool = False

    def evaluate(
        self,
        params: HouseCurveParams,
        target_c: float,
        outside_c: float,
        sun_wm2: float | None,
        measured_c: float | None = None,
    ) -> CurveValue:
        """Return the controller's house curve at one point, within the safety bounds.

        Parameters
        ----------
        params
            Valid parameters at the flow to use (``use_sun`` is taken from the context).
        target_c, outside_c
            The room target and the effective outside temperature.
        sun_wm2
            Irradiance over the lead window (``None``: none).
        measured_c
            The filtered measured outside temperature (``None``: ``outside_c``): the
            deviation band is the intersection of the configured curve at both.

        Returns
        -------
        CurveValue
            The core result and the water temperature after the safety bounds.
        """
        given = params if params.use_sun == self.use_sun else replace(params, use_sun=self.use_sun)
        result = house_curve(
            given,
            target_c,
            outside_c,
            sun_wm2,
            self.configured(outside_c),
            max_deviation_k=self.max_deviation_k,
            measured_configured_c=None if measured_c is None else self.configured(measured_c),
        )
        low, high = self.safety(outside_c)
        water = result.value_c
        clamp: Clamp | None = None if result.clamp is None else result.clamp.value
        if water < low:
            water, clamp = low, "safety_low"
        elif water > high:
            water, clamp = high, "safety_high"
        return CurveValue(result, water, clamp)


@dataclass(frozen=True, slots=True)
class CurveValue:
    """The house curve at one point as the service shows it.

    Parameters
    ----------
    result
        The controller's result (the parts and the deviation clamp).
    water_c
        The water temperature after the deviation clamp and the safety bounds.
    clamp
        Which clamp set ``water_c`` (``None``: none).
    """

    result: HouseCurveResult
    water_c: float
    clamp: Clamp | None

    @property
    def q_w(self) -> float:
        """Heat the house needs, W."""
        return self.result.q_w

    @property
    def floor_k(self) -> float:
        """``Q / K_s``, K."""
        return self.result.floor_k

    @property
    def cycling_k(self) -> float:
        """The cycling calibration at ``Q``, K."""
        return self.result.cycling_k

    @property
    def k_s_w_per_k(self) -> float:
        """The emitter seen from the supply, W/K."""
        return self.result.k_s_w_per_k


@dataclass(frozen=True, slots=True)
class LossResult:
    """The heat-loss fit with the sun.

    Parameters
    ----------
    heat_loss
        The basics' fit of ``P + a GHI`` (of ``P`` without irradiance).
    window_sun
        Mean irradiance of each window of ``heat_loss.points`` (``None``: unknown).
    sun_used
        Irradiance entered the fit.
    sun_fitted
        ``a`` came from the data (else the prior).
    sun_w_per_wm2, sun_band
        ``a`` and its 95 % band.
    g0_w
        ``G0``, the free heat without sun (``None`` without a fit).
    g_w, g_half_w
        The free heat the curve uses and the half-width of its band.
    mean_sun_wm2
        Mean irradiance of the last :data:`SUN_MEAN_DAYS` days.
    """

    heat_loss: HeatLossFit
    window_sun: tuple[float | None, ...]
    sun_used: bool
    sun_fitted: bool
    sun_w_per_wm2: float
    sun_band: Band
    g0_w: float | None
    g_w: float | None
    g_half_w: float | None
    mean_sun_wm2: float | None

    @property
    def fit(self) -> LineFit | None:
        """The line ``P (+ a GHI) = intercept + H dT``."""
        return self.heat_loss.fit


@dataclass(frozen=True, slots=True)
class Calibration:
    """The cycling calibration.

    Parameters
    ----------
    c_full_k, c_cycle_k
        The two lifts.
    c_full_half_k
        Half-width of the 95 % band of ``c_full``.
    c_cycle_band
        95 % band of ``c_cycle``.
    days
        Calibration days used.
    low_load_days
        Of those, the days below ``Q_full``.
    c_full_source, c_cycle_source
        Where each lift comes from.
    dates
        The dates used.
    """

    c_full_k: float
    c_cycle_k: float
    c_full_half_k: float
    c_cycle_band: Band
    days: int
    low_load_days: int
    c_full_source: ParamSource
    c_cycle_source: ParamSource
    dates: tuple[date, ...] = ()


@dataclass(frozen=True, slots=True)
class Learned:
    """One learner run.

    Parameters
    ----------
    computed_at
        Unix seconds of the run.
    days
        Every day of the window, oldest first.
    loss
        The heat-loss fit.
    emitter
        The floor-figure fit.
    flow_lpm
        The run hours' mean water flow, l/min (``None`` without flow data).
    calibration
        The cycling calibration (``None`` without heat loss and floor figure).
    params
        The candidate's parameters at ``flow_lpm`` (``None``: not enough to make one); its
        ``g_w`` matches the context's sun switch.
    g0_w, g_mean_sun_w
        The free heat without sun and with the mean sun of the last :data:`SUN_MEAN_DAYS`
        days (the two choices of ``g_w``).
    priors
        Parameters that are priors (generic starting values, not fitted on this house).
    sources
        Per parameter ``prior``, ``fit_other_controller`` or ``fit_ovenbird``.
    bands
        ``{h, g, sun, c_cycle}``: 95 % bands.
    reasons
        Candidate rules that fail (empty: credible).
    band_at_minus10_k
        Half-width of the curve's band at -10 °C.
    measured_range
        Lowest and highest daily outside mean of the qualifying days.
    backtest
        ``[{date, asked_c, held_c, error_k}]`` of the last seven days.
    target_c
        The comfort target the curves are drawn at.
    """

    computed_at: float
    days: tuple[HouseDay, ...]
    loss: LossResult
    emitter: EmitterFit
    flow_lpm: float | None
    calibration: Calibration | None
    params: HouseCurveParams | None
    priors: tuple[str, ...]
    sources: dict[str, ParamSource]
    bands: dict[str, Band | None]
    reasons: tuple[str, ...]
    band_at_minus10_k: float | None
    measured_range: tuple[float, float] | None
    backtest: tuple[dict[str, Any], ...] = field(default=())
    target_c: float = 21.0
    g0_w: float | None = None
    g_mean_sun_w: float | None = None

    @property
    def credible(self) -> bool:
        """Whether the run makes an approvable candidate."""
        return self.params is not None and not self.reasons

    @property
    def days_used(self) -> int:
        """Days in the loss fit."""
        return self.loss.heat_loss.days_used

    @property
    def span_k(self) -> float | None:
        """``dT`` range of the loss fit."""
        return self.loss.heat_loss.span_k

    @property
    def k_w_per_k(self) -> float | None:
        """The floor figure ``K``."""
        return self.emitter.fit.slope if self.emitter.fit is not None else None

    @property
    def k_credible(self) -> bool:
        """Whether ``K`` rests on enough run hours and days."""
        return (
            self.emitter.fit is not None
            and self.emitter.hours >= CREDIBLE_HOURS
            and self.emitter.days >= CREDIBLE_HOUR_DAYS
        )


def _inverse(matrix: list[list[float]]) -> list[list[float]] | None:
    """Return the inverse of a small square matrix (``None`` when singular)."""
    size = len(matrix)
    work = [[*row, *(1.0 if i == j else 0.0 for j in range(size))] for i, row in enumerate(matrix)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda r: abs(work[r][col]))
        if abs(work[pivot][col]) < 1e-12:
            return None
        work[col], work[pivot] = work[pivot], work[col]
        lead = work[col][col]
        work[col] = [value / lead for value in work[col]]
        for row in range(size):
            if row != col:
                factor = work[row][col]
                work[row] = [a - factor * b for a, b in zip(work[row], work[col], strict=True)]
    return [row[size:] for row in work]


def sun_regression(
    deltas: Sequence[float], heats: Sequence[float], suns: Sequence[float]
) -> tuple[float, float] | None:
    """Least squares of ``P = H dT + b - a GHI``; return ``a`` and its standard error.

    Parameters
    ----------
    deltas, heats, suns
        ``dT``, ``P`` and GHI of each window.

    Returns
    -------
    tuple or None
        ``(a, se)``; ``None`` with fewer than four windows or a singular system.
    """
    n = len(deltas)
    if n < 4:
        return None
    rows = [(d, 1.0, -s) for d, s in zip(deltas, suns, strict=True)]
    xtx = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    xty = [sum(r[i] * y for r, y in zip(rows, heats, strict=True)) for i in range(3)]
    inverse = _inverse(xtx)
    if inverse is None:
        return None
    beta = [sum(inverse[i][j] * xty[j] for j in range(3)) for i in range(3)]
    rss = sum(
        (y - sum(b * x for b, x in zip(beta, r, strict=True))) ** 2
        for r, y in zip(rows, heats, strict=True)
    )
    variance = rss / (n - 3) * inverse[2][2]
    return beta[2], math.sqrt(max(variance, 0.0))


def _exclusions(days: Sequence[HouseDay]) -> Exclusions:
    """Count the days left out of the loss fit by the basics' reasons."""
    reasons = [day.excluded for day in days]
    return Exclusions(
        low_coverage=reasons.count("low_coverage"),
        stove=reasons.count("stove"),
        no_heating=reasons.count("no_heating") + reasons.count("hot_water"),
        away=reasons.count("away"),
    )


def _window_sun(point: LossPoint, by_date: dict[date, HouseDay]) -> float | None:
    """Return the hour-weighted irradiance of a window (``None`` when a day lacks one)."""
    pair = [by_date[point.first], by_date[point.last]]
    if any(day.ghi_wm2 is None for day in pair):
        return None
    hours = [day.figures.day.hours for day in pair]
    return sum((day.ghi_wm2 or 0.0) * h for day, h in zip(pair, hours, strict=True)) / sum(hours)


def _intercept_half(fit: LineFit) -> float:
    """Return the half-width of the 95 % band of the line's intercept."""
    return fit.t * fit.residual_sd * math.sqrt(1.0 / fit.n + fit.x_mean**2 / fit.sxx)


def fit_loss(days: Sequence[HouseDay], *, room_known: bool = True) -> LossResult:
    """Fit the heat loss with the sun over the qualifying days (see the module docstring).

    Parameters
    ----------
    days
        Consecutive local days, oldest first.
    room_known
        A room signal is configured.

    Returns
    -------
    LossResult
        The fit, ``a`` and the free heat.
    """
    qualifying = [day for day in days if day.excluded is None]
    with_sun = [day for day in qualifying if day.ghi_wm2 is not None]
    sun_used = bool(qualifying) and len(with_sun) * 2 >= len(qualifying)
    qualified: list[DayFigures | None] = [
        day.figures if day.excluded is None and (not sun_used or day.ghi_wm2 is not None) else None
        for day in days
    ]
    by_date = {day.date: day for day in days}
    raw = loss_points(qualified)
    suns = tuple(_window_sun(point, by_date) for point in raw)
    sun = PRIOR_SUN_W_PER_WM2
    band: Band = PRIOR_SUN_BAND
    fitted = False
    if sun_used:
        known = [(p, s) for p, s in zip(raw, suns, strict=True) if s is not None]
        values = [s for _, s in known]
        spread = statistics.pstdev(values) if len(values) >= 2 else 0.0
        found = sun_regression([p.delta_k for p, _ in known], [p.heat_w for p, _ in known], values)
        if len(known) >= SUN_MIN_WINDOWS and spread >= SUN_MIN_SD and found is not None:
            value, se = found
            if value > 0.0 and se > 0.0 and value / se >= SUN_MIN_T:
                half = t_critical(len(known) - 3) * se
                sun, band, fitted = value, (value - half, value + half), True
    points = [
        replace(point, heat_w=point.heat_w + sun * (ghi or 0.0)) if sun_used else point
        for point, ghi in zip(raw, suns, strict=True)
    ]
    heat_loss = fit_heat_loss(points, _exclusions(days), room_known=room_known)
    recent = [day.ghi_wm2 for day in days[-SUN_MEAN_DAYS:] if day.ghi_wm2 is not None]
    mean_sun = sum(recent) / len(recent) if recent else None
    fit = heat_loss.fit
    g0 = -fit.intercept if fit is not None else None
    g = g0
    if g0 is not None and sun_used:
        g = g0 + sun * (mean_sun or 0.0)
    half_g = _intercept_half(fit) if fit is not None else None
    return LossResult(heat_loss, suns, sun_used, fitted, sun, band, g0, g, half_g, mean_sun)


def modelled_heat(loss: LossResult, day: HouseDay) -> float | None:
    """Return the heat the day needed by the loss fit, at its own room temperature.

    Parameters
    ----------
    loss
        The heat-loss fit.
    day
        The day (``None`` without its room or outside mean).
    """
    fit = loss.fit
    room, outside = day.figures.room_c, day.figures.outside_c
    if fit is None or room is None or outside is None or loss.g0_w is None:
        return None
    if loss.sun_used and day.ghi_wm2 is not None:
        free = loss.g0_w + loss.sun_w_per_wm2 * day.ghi_wm2
    else:
        free = loss.g_w if loss.g_w is not None else loss.g0_w
    return max(0.0, fit.slope * (room - outside) - free)


def calibration_days(days: Sequence[HouseDay], comfort_c: float) -> list[HouseDay]:
    """Return the days that may calibrate the cycling lift (see the module docstring).

    Parameters
    ----------
    days
        Consecutive local days, oldest first.
    comfort_c
        The comfort target the room had to hold.
    """
    found = []
    for idx, day in enumerate(days):
        room = day.figures.room_c
        if day.excluded is not None or day.setpoint_c is None or room is None:
            continue
        if abs(room - comfort_c) > ROOM_HELD_K:
            continue
        trend = day.trend_k_per_day
        if trend is not None and abs(trend) > ROOM_TREND_K:
            continue
        went_live = day.source == "ovenbird" and (idx == 0 or days[idx - 1].source != "ovenbird")
        if went_live:
            continue
        found.append(day)
    return found


def calibrate(
    loss: LossResult,
    days: Sequence[HouseDay],
    k_s_w_per_k: float,
    q_full_w: float,
    comfort_c: float,
) -> Calibration:
    """Fit ``c_full`` and ``c_cycle`` on the calibration days (see the module docstring).

    Parameters
    ----------
    loss
        The heat-loss fit (gives the modelled heat of each day).
    days
        Consecutive local days, oldest first.
    k_s_w_per_k
        The floor figure against the supply.
    q_full_w
        Load from which the pump stops cycling.
    comfort_c
        The comfort target the room had to hold.

    Returns
    -------
    Calibration
        The lifts, their bands and where they come from.
    """
    chosen = calibration_days(days, comfort_c)
    ovenbird = [day for day in chosen if day.source == "ovenbird"]
    source: ParamSource = "fit_other_controller"
    if len(ovenbird) >= OVENBIRD_CALIBRATION_DAYS:
        chosen, source = ovenbird, "fit_ovenbird"
    pairs: list[tuple[float, float]] = []
    used: list[date] = []
    for day in chosen:
        need = modelled_heat(loss, day)
        if need is None or day.setpoint_c is None or day.figures.room_c is None:
            continue
        delta = day.setpoint_c - day.figures.room_c - need / k_s_w_per_k
        pairs.append((max(0.0, 1.0 - need / q_full_w), delta))
        used.append(day.date)
    n = len(pairs)
    low = sum(1 for hinge, _ in pairs if hinge > 0.0)
    if n >= 3 and low >= MIN_LOW_LOAD_DAYS:
        fit = fit_line([h for h, _ in pairs], [d for _, d in pairs])
        if fit is not None and C_CYCLE_RANGE[0] <= fit.slope <= C_CYCLE_RANGE[1]:
            half = fit.t * fit.slope_se
            return Calibration(
                fit.intercept,
                fit.slope,
                _intercept_half(fit),
                (fit.slope - half, fit.slope + half),
                n,
                low,
                source,
                source,
                tuple(used),
            )
    if n >= 3:
        rest = [d - PRIOR_C_CYCLE_K * h for h, d in pairs]
        mean = sum(rest) / n
        half = t_critical(n - 1) * statistics.stdev(rest) / math.sqrt(n)
        return Calibration(
            mean, PRIOR_C_CYCLE_K, half, PRIOR_C_CYCLE_BAND, n, low, source, "prior", tuple(used)
        )
    return Calibration(
        PRIOR_C_FULL_K,
        PRIOR_C_CYCLE_K,
        PRIOR_C_FULL_HALF_K,
        PRIOR_C_CYCLE_BAND,
        n,
        low,
        "prior",
        "prior",
        tuple(used),
    )


def band_at(
    learned_fit: LineFit,
    target_c: float,
    outside_c: float,
    k_s_w_per_k: float,
    c_full_half_k: float,
) -> float:
    """Return the half-width of the curve's band at one outside temperature.

    Parameters
    ----------
    learned_fit
        The heat-loss line.
    target_c, outside_c
        The room target and the outside temperature.
    k_s_w_per_k
        The floor figure against the supply.
    c_full_half_k
        Half-width of the band of ``c_full``.
    """
    half_q = learned_fit.at(target_c - outside_c)[1]
    return math.hypot(half_q / k_s_w_per_k, c_full_half_k)


def backtest(
    days: Sequence[HouseDay],
    params: HouseCurveParams,
    context: CurveContext,
    now: float,
) -> list[dict[str, Any]]:
    """Return what the curve would have asked against the mean setpoint of the last days.

    Parameters
    ----------
    days
        Consecutive local days, oldest first.
    params
        The curve's parameters (at the run hours' flow).
    context
        The clamps.
    now
        Unix seconds; days not yet ended are left out.

    Returns
    -------
    list of dict
        ``{date, asked_c, held_c, error_k}`` for up to :data:`BACKTEST_DAYS` ended days
        with a setpoint, room and outside mean, and no stove or away.
    """
    rows: list[dict[str, Any]] = []
    for day in days:
        figures = day.figures
        if day.figures.day.end > now or day.excluded in ("stove", "away"):
            continue
        if day.setpoint_c is None or figures.room_c is None or figures.outside_c is None:
            continue
        asked = context.evaluate(params, figures.room_c, figures.outside_c, day.ghi_wm2).water_c
        rows.append(
            {
                "date": day.date.isoformat(),
                "asked_c": round(asked, 1),
                "held_c": round(day.setpoint_c, 1),
                "error_k": round(asked - day.setpoint_c, 2),
            }
        )
    return rows[-BACKTEST_DAYS:]


def _rules(learned_loss: LossResult, k_credible: bool, calibration_count: int) -> list[str]:
    """Return the candidate rules that fail."""
    reasons: list[str] = []
    if learned_loss.heat_loss.days_used < MIN_DAYS:
        reasons.append("few_days")
    span = learned_loss.heat_loss.span_k
    if span is None or span < MIN_SPAN_K:
        reasons.append("narrow_span")
    if not k_credible:
        reasons.append("emitter_not_credible")
    if calibration_count < MIN_CALIBRATION_DAYS:
        reasons.append("few_calibration_days")
    return reasons


def learn(
    days: Sequence[HouseDay],
    hours: Sequence[HeatingHour],
    *,
    timezone: str,
    comfort_c: float,
    context: CurveContext,
    now: float,
    q_full_w: float = DEFAULT_Q_FULL_W,
    room_known: bool = True,
) -> Learned:
    """Run the learner on read days and run hours.

    Parameters
    ----------
    days
        Consecutive local days of the window, oldest first.
    hours
        The run hours of the window (wood-stove hours already left out).
    timezone
        IANA zone of the day clusters of the emitter fit.
    comfort_c
        The comfort target (calibration and the curves' target).
    context
        The clamps of the backtest.
    now
        Unix seconds of the run.
    q_full_w
        Load from which the pump stops cycling.
    room_known
        A room signal is configured.

    Returns
    -------
    Learned
        The fits, the candidate's parameters (when they can be made) and the rules.
    """
    loss = fit_loss(days, room_known=room_known)
    emitter = fit_emitter(hours, timezone, room_known=room_known)
    flow = emitter.flow_l_min
    k = emitter.fit.slope if emitter.fit is not None else None
    fit = loss.fit
    qualifying = [day.figures.outside_c for day in days if day.excluded is None]
    outsides = [value for value in qualifying if value is not None]
    measured = (min(outsides), max(outsides)) if outsides else None
    sources: dict[str, ParamSource] = dict.fromkeys(PARAMETERS, "prior")
    reasons: list[str] = []
    if fit is None or loss.g_w is None:
        reasons.extend(f"heat_loss_{reason}" for reason in loss.heat_loss.reasons)
    if k is None:
        reasons.extend(f"emitter_{reason}" for reason in emitter.reasons)
    elif flow is None or flow <= 0.0:
        reasons.append("emitter_no_flow")
    if fit is None or loss.g_w is None or k is None or flow is None or flow <= 0.0:
        return Learned(
            now,
            tuple(days),
            loss,
            emitter,
            flow,
            None,
            None,
            ("c_full", "c_cycle", "q_full", "sun"),
            sources,
            {"h": None, "g": None, "sun": loss.sun_band, "c_cycle": PRIOR_C_CYCLE_BAND},
            tuple(reasons or ["collecting"]),
            None,
            measured,
            target_c=comfort_c,
        )
    k_s = effective_emitter(k, flow)
    calibration = calibrate(loss, days, k_s, q_full_w, comfort_c)
    g0 = loss.g0_w if loss.g0_w is not None else loss.g_w
    g = g0 if context.use_sun else loss.g_w
    params = HouseCurveParams(
        h_w_per_k=fit.slope,
        g_w=g,
        k_w_per_k=k,
        flow_lpm=flow,
        c_full_k=calibration.c_full_k,
        c_cycle_k=calibration.c_cycle_k,
        q_full_w=q_full_w,
        sun_w_per_wm2=loss.sun_w_per_wm2,
        use_sun=context.use_sun,
    )
    issue = params_issue(params)
    if issue is not None:
        reasons.append("params_out_of_range")
    controllers = {day.source for day in days if day.excluded is None}
    data: ParamSource = "fit_ovenbird" if controllers == {"ovenbird"} else "fit_other_controller"
    sources |= {
        "h": data,
        "g": data,
        "k": data,
        "sun": data if loss.sun_fitted else "prior",
        "c_full": calibration.c_full_source,
        "c_cycle": calibration.c_cycle_source,
    }
    priors = tuple(name for name in PARAMETERS if sources[name] == "prior")
    half_h = fit.t * fit.slope_se
    half_g = loss.g_half_w or 0.0
    bands: dict[str, Band | None] = {
        "h": (fit.slope - half_h, fit.slope + half_h),
        "g": (g - half_g, g + half_g),
        "sun": loss.sun_band,
        "c_cycle": calibration.c_cycle_band,
    }
    k_credible = emitter.fit is not None and (
        emitter.hours >= CREDIBLE_HOURS and emitter.days >= CREDIBLE_HOUR_DAYS
    )
    reasons.extend(_rules(loss, k_credible, calibration.days))
    return Learned(
        now,
        tuple(days),
        loss,
        emitter,
        flow,
        calibration,
        params,
        priors,
        sources,
        bands,
        tuple(reasons),
        band_at(fit, comfort_c, DESIGN_OUTSIDE_C, k_s, calibration.c_full_half_k),
        measured,
        () if issue is not None else tuple(backtest(days, params, context, now)),
        comfort_c,
        g0,
        loss.g_w,
    )


def compute(
    path: Path,
    *,
    now: datetime,
    timezone: str,
    room_signal: str | None,
    comfort_c: float,
    context: CurveContext,
    q_full_w: float = DEFAULT_Q_FULL_W,
) -> Learned:
    """Read the last :data:`WINDOW_DAYS` days of ``history.db`` and run the learner.

    Parameters
    ----------
    path
        History database.
    now
        Service-clock time (timezone-aware).
    timezone
        IANA zone of the local days.
    room_signal
        Room temperature signal id.
    comfort_c
        The comfort target.
    context
        The clamps of the backtest.
    q_full_w
        Load from which the pump stops cycling.

    Returns
    -------
    Learned
        The run.
    """
    stamp = now.timestamp()
    windows = local_days(now, WINDOW_DAYS + 1, timezone)
    start = windows[0].start
    figures = day_figures(path, windows, room_signal, now=stamp)
    stove = stove_spans(path, start, stamp)
    away = away_spans(path, start, stamp)
    days = read_days(path, figures, room_signal, stove, away, stamp)
    hours = [
        hour
        for hour in heating_hours(path, start, stamp, room_signal)
        if not _stove_hour(hour, stove)
    ]
    return learn(
        days,
        hours,
        timezone=timezone,
        comfort_c=comfort_c,
        context=context,
        now=stamp,
        q_full_w=q_full_w,
        room_known=room_signal is not None,
    )
