"""Bodies of the house-curve routes (:mod:`ovenbird.api.housecurve_api`)."""

from __future__ import annotations

from typing import Literal

from ovenbird.api.models.base import ApiModel, Number

HouseCurveStatusName = Literal["collecting", "candidate", "approved", "fallback"]
HouseCurveModeName = Literal["off", "advise", "on"]
CandidateStatusName = Literal["pending", "approved", "superseded", "rejected"]
ParamSourceName = Literal["prior", "fit_other_controller", "fit_ovenbird"]
DaySourceName = Literal["shadow", "ovenbird", "other"]
DayExclusionName = Literal[
    "low_coverage", "stove", "away", "no_heating", "hot_water", "no_data", "today"
]
ClampName = Literal["deviation_low", "deviation_high", "safety_low", "safety_high"]
ClampBasisName = Literal["effective", "measured"]
ForecastSourceName = Literal["forecast", "stale", "missing"]
ParamsOriginName = Literal["active", "candidate"]


class HouseCurveBands(ApiModel):
    """95 % bands ``[low, high]`` of the uncertain parameters (``null``: unknown)."""

    h: list[Number] | None
    g: list[Number] | None
    sun: list[Number] | None
    c_cycle: list[Number] | None


class HouseCurveParams(ApiModel):
    """The parameters of a house curve, where each comes from and their bands."""

    h_w_per_k: Number | None
    g_w: Number | None
    sun_w_per_wm2: Number | None
    k_w_per_k: Number | None
    c_full_k: Number | None
    c_cycle_k: Number | None
    q_full_w: Number | None
    flow_lpm: Number | None
    priors: list[str]
    sources: dict[str, ParamSourceName]
    bands: HouseCurveBands
    candidate_id: str | None
    approved_at: str | None
    approved_by: str | None
    edited: bool


class HouseCurveCandidate(HouseCurveParams):
    """A learned candidate: its parameters plus the learner's summary."""

    id: str
    created_at: str
    status: CandidateStatusName
    days_used: int | None
    span_k: Number | None
    band_at_minus10_k: Number | None
    credible: bool
    reasons: list[str]


class HouseCurveCurves(ApiModel):
    """Water temperature over outside temperature: configured, active and candidate."""

    outside_c: list[Number]
    configured: list[Number | None]
    active: list[Number | None] | None
    candidate: list[Number | None] | None
    candidate_low: list[Number | None] | None
    candidate_high: list[Number | None] | None
    measured_range: list[Number] | None


class HouseCurveLossPoint(ApiModel):
    """One local day of the heat-loss fit."""

    date: str
    outside_c: Number | None
    room_c: Number | None
    heat_w: Number | None
    sun_wm2: Number | None
    source: DaySourceName
    excluded: DayExclusionName | None


class HouseCurveLossLine(ApiModel):
    """The fitted heat loss over outside temperature with its band."""

    outside_c: list[Number]
    loss_w: list[Number | None]
    low_w: list[Number | None]
    high_w: list[Number | None]


class HouseCurveLossToday(ApiModel):
    """The loss at today's outside temperature."""

    outside_c: Number | None
    loss_w: Number | None


class HouseCurveLoss(ApiModel):
    """The heat loss: the daily points, the line and today."""

    points: list[HouseCurveLossPoint]
    line: HouseCurveLossLine | None
    today: HouseCurveLossToday | None


class HouseCurveFloorRow(ApiModel):
    """Supply over room at one heat, with the cycling lift in it."""

    heat_w: Number | None
    water_minus_room_k: Number | None
    cycling_k: Number | None


class HouseCurveFloor(ApiModel):
    """The floor figure and the cycling calibration."""

    k_w_per_k: Number | None
    k_s_w_per_k: Number | None
    c_full_k: Number | None
    c_cycle_k: Number | None
    q_full_w: Number | None
    priors: list[str]
    table: list[HouseCurveFloorRow]


class HouseCurveNow(ApiModel):
    """The house curve's parts at the latest decision."""

    target_c: Number | None
    outside_measured_c: Number | None
    outside_effective_c: Number | None
    outside_source: str
    sun_wm2: Number | None
    q_w: Number | None
    floor_k: Number | None
    cycling_k: Number | None
    house_curve_c: Number | None
    configured_curve_c: Number | None
    clamp: ClampName | None
    clamp_basis: ClampBasisName | None
    room_pi_k: Number | None
    setpoint_c: Number | None


class HouseCurveBacktestDay(ApiModel):
    """What the curve would have asked on one day against the mean setpoint that held."""

    date: str
    asked_c: Number
    held_c: Number
    error_k: Number


class HouseCurve(ApiModel):
    """``GET insight/house-curve``: the learned house curve and its parts."""

    mode: HouseCurveModeName
    status: HouseCurveStatusName
    why_not: list[str]
    computed_at: str | None
    attempted_at: str | None
    learner_error: str | None
    active: HouseCurveParams | None
    candidate: HouseCurveCandidate | None
    previous: HouseCurveParams | None
    curves: HouseCurveCurves
    loss: HouseCurveLoss
    floor: HouseCurveFloor
    now: HouseCurveNow
    backtest: list[HouseCurveBacktestDay]


class HouseCurveForecastHour(ApiModel):
    """One hour of the forecast house curve."""

    at: str
    outside_forecast_c: Number | None
    outside_measured_c: Number | None
    outside_effective_c: Number | None
    sun_wm2: Number | None
    q_w: Number | None
    house_curve_c: Number | None
    configured_curve_c: Number | None
    correction_k: Number | None
    expected_setpoint_c: Number | None
    actual_setpoint_c: Number | None


class HouseCurveForecast(ApiModel):
    """``GET insight/house-curve/forecast``: the house curve hour by hour."""

    source: ForecastSourceName
    bias_k: Number | None
    parameters: ParamsOriginName | None
    hours: list[HouseCurveForecastHour]


class HouseCurveActive(ApiModel):
    """``POST control/house-curve/approve`` and ``rollback``: the parameters now approved."""

    active: HouseCurveParams | None


class HouseCurveRefit(ApiModel):
    """``POST control/house-curve/refit``: the run started."""

    accepted: bool
    next_allowed_at: str
