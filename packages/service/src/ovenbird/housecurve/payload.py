"""Bodies of ``GET api/v1/insight/house-curve``: parameters, curves, loss, floor, now.

Every water temperature is computed with :func:`ovenbird.housecurve.formula.house_curve`
(the controller's formula); the curves are drawn at the room target of the latest decision
(the comfort target before the first one).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from ovenbird.clock import iso_from_unix
from ovenbird.housecurve.formula import CurveParams, house_curve, supply_figure
from ovenbird.housecurve.learner import CurveContext, Learned, band_at
from ovenbird.housecurve.store import CandidateRow
from ovenbird_core import heat_power_w

type Json = dict[str, Any]

OUTSIDE_GRID: Final = tuple(float(value) for value in range(-10, 21))
FLOOR_HEAT_STEP_W: Final = 500.0
FLOOR_HEAT_MAX_W: Final = 8000.0
SETTING_PREFIX: Final = "control_house_curve_"
PARAM_FIELDS: Final = (
    ("h_w_per_k", 1),
    ("g_w", 0),
    ("sun_w_per_wm2", 2),
    ("k_w_per_k", 1),
    ("c_full_k", 2),
    ("c_cycle_k", 2),
    ("q_full_w", 0),
)
"""Parameter names (the setting names without :data:`SETTING_PREFIX`) and their digits."""
FLOW_FIELD: Final = "flow_lpm"
"""The calibration's water flow (l/min), stored and approved with the parameters."""


def num(value: float | None, digits: int = 1) -> float | None:
    """Round for a body (``None`` and non-finite values are ``None``)."""
    if value is None or not math.isfinite(value):
        return None
    return round(value, digits)


def params_values(params: CurveParams) -> dict[str, float]:
    """Return the parameters by contract name, rounded as stored."""
    return {name: round(float(getattr(params, name)), digits) for name, digits in PARAM_FIELDS}


def flow_lpm_of(flow_w_per_k: float | None) -> float | None:
    """Return the water flow (l/min) of a heat per K of spread, ``None`` when unknown."""
    if flow_w_per_k is None or not math.isfinite(flow_w_per_k) or flow_w_per_k <= 0.0:
        return None
    return round(flow_w_per_k / heat_power_w(1.0, 0.0, 1.0), 1)


def params_of(values: Mapping[str, Any]) -> CurveParams | None:
    """Return the parameters of a stored or settings mapping (``None`` when one is missing)."""
    found: dict[str, float] = {}
    for name, _ in PARAM_FIELDS:
        value = values.get(name)
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        found[name] = float(value)
    params = CurveParams(**found)
    return params if params.valid() else None


def settings_values(settings: object) -> dict[str, Any]:
    """Return the approved parameters from the settings (``None`` where unset)."""
    values = {name: getattr(settings, SETTING_PREFIX + name, None) for name, _ in PARAM_FIELDS}
    values[FLOW_FIELD] = getattr(settings, SETTING_PREFIX + FLOW_FIELD, None)
    values["candidate_id"] = getattr(settings, SETTING_PREFIX + "candidate_id", None)
    return values


def band_list(band: Any) -> list[float] | None:
    """Return a stored ``[low, high]`` band rounded, ``None`` when missing."""
    if not isinstance(band, list | tuple) or len(band) != 2:
        return None
    return [round(float(band[0]), 2), round(float(band[1]), 2)]


def params_json(
    values: Mapping[str, Any], row: CandidateRow | None, candidate_id: str | None
) -> Json:
    """Return a ``Params`` object.

    Parameters
    ----------
    values
        The seven numbers by contract name.
    row
        The candidate they come from (priors, sources, bands, approval); ``None``: unknown.
    candidate_id
        The candidate id to report.
    """
    stored = row.params if row is not None else {}
    bands = row.bands if row is not None else {}
    return {
        **{name: values.get(name) for name, _ in PARAM_FIELDS},
        FLOW_FIELD: values.get(FLOW_FIELD),
        "priors": list(stored.get("priors", [])),
        "sources": dict(stored.get("sources", {})),
        "bands": {key: band_list(bands.get(key)) for key in ("h", "g", "sun", "c_cycle")},
        "candidate_id": candidate_id,
        "approved_at": None
        if row is None or row.approved_at is None
        else iso_from_unix(row.approved_at),
        "approved_by": None if row is None else row.approved_by,
    }


def candidate_json(row: CandidateRow) -> Json:
    """Return a ``Candidate`` object: ``Params`` plus the learner's summary."""
    summary = row.summary
    return {
        **params_json(row.params, row, row.id),
        "id": row.id,
        "created_at": iso_from_unix(row.created_at),
        "status": row.status,
        "days_used": summary.get("days_used"),
        "span_k": summary.get("span_k"),
        "band_at_minus10_k": summary.get("band_at_minus10_k"),
        "credible": row.credible,
        "reasons": list(summary.get("reasons", [])),
    }


def candidate_row(learned: Learned, candidate_id: str) -> CandidateRow | None:
    """Return the stored form of a learner run (``None`` without parameters).

    Parameters
    ----------
    learned
        The run.
    candidate_id
        The new candidate's id.
    """
    params = learned.params
    if params is None:
        return None
    fit = learned.loss.fit
    calibration = learned.calibration
    k_s = supply_figure(params.k_w_per_k, learned.flow_w_per_k)
    half = calibration.c_full_half_k if calibration is not None else 0.0
    bands = (
        [round(band_at(fit, learned.target_c, outside, k_s, half), 2) for outside in OUTSIDE_GRID]
        if fit is not None
        else []
    )
    return CandidateRow(
        id=candidate_id,
        created_at=learned.computed_at,
        params={
            **params_values(params),
            FLOW_FIELD: flow_lpm_of(learned.flow_w_per_k),
            "priors": list(learned.priors),
            "sources": dict(learned.sources),
        },
        bands={key: band_list(value) for key, value in learned.bands.items()},
        backtest=list(learned.backtest),
        summary={
            "days_used": learned.days_used,
            "span_k": num(learned.span_k, 1),
            "band_at_minus10_k": num(learned.band_at_minus10_k, 2),
            "reasons": list(learned.reasons),
            "target_c": learned.target_c,
            "flow_w_per_k": num(learned.flow_w_per_k, 1),
            "band_k": bands,
            "measured_range": None
            if learned.measured_range is None
            else [round(value, 1) for value in learned.measured_range],
            "calibration_days": calibration.days if calibration is not None else 0,
        },
        credible=learned.credible,
    )


@dataclass(frozen=True, slots=True)
class NowInputs:
    """What the latest decision says about now.

    Parameters
    ----------
    target_c
        The room target.
    outside_measured_c
        The controller's filtered outside temperature.
    outside_effective_c, outside_source
        The forecast-effective outside temperature and its source.
    sun_wm2
        Irradiance over the lead window.
    room_pi_k
        The room PI's correction.
    setpoint_c
        The setpoint decided.
    fallback
        The controller's house-curve fallback reason, when it records one.
    """

    target_c: float
    outside_measured_c: float | None
    outside_effective_c: float | None
    outside_source: str
    sun_wm2: float | None
    room_pi_k: float | None
    setpoint_c: float | None
    fallback: str | None = None


def _number(value: Any) -> float | None:
    """Return ``value`` as a finite float, else ``None``."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def now_inputs(record: Mapping[str, Any] | None, comfort_c: float) -> NowInputs:
    """Read the inputs of ``now`` from the latest decision record (``None``: none yet).

    Parameters
    ----------
    record
        The latest decision's ``record``.
    comfort_c
        The comfort target, the target before the first decision.
    """
    if record is None:
        return NowInputs(comfort_c, None, None, "measured", None, None, None)
    state = record.get("controller_state") or {}
    terms = {term.get("name"): term for term in record.get("terms") or [] if isinstance(term, dict)}
    measured = _number(state.get("outside_filtered_c"))
    effective = _number(state.get("outside_effective_c"))
    source = state.get("outside_effective_source")
    fallback = state.get("house_curve_fallback")
    return NowInputs(
        target_c=_number(state.get("room_target_c")) or comfort_c,
        outside_measured_c=measured,
        outside_effective_c=effective if effective is not None else measured,
        outside_source=str(source) if isinstance(source, str) else "measured",
        sun_wm2=_number(state.get("outside_effective_sun_wm2")),
        room_pi_k=_number((terms.get("room_feedback") or {}).get("value")),
        setpoint_c=_number(record.get("setpoint")),
        fallback=str(fallback) if isinstance(fallback, str) else None,
    )


def _water(
    params: CurveParams | None,
    target: float,
    outside: float,
    context: CurveContext,
    flow: float | None,
) -> float | None:
    """Return the house curve's water at one outside temperature (``None`` without params).

    Parameters
    ----------
    params
        The parameters.
    target, outside
        The room target and the outside temperature.
    context
        Configured curve and clamps.
    flow
        The loop's heat per K of spread.
    """
    if params is None:
        return None
    return house_curve(
        params, target, outside, None, context.limits(outside), flow_w_per_k=flow
    ).water_c


def curves_json(
    active: CurveParams | None,
    candidate: CandidateRow | None,
    context: CurveContext,
    target_c: float,
    flow: float | None,
    measured_range: Sequence[float] | None,
) -> Json:
    """Return the ``curves`` object over :data:`OUTSIDE_GRID`.

    Parameters
    ----------
    active
        The approved parameters.
    candidate
        The pending candidate.
    context
        Configured curve and clamps.
    target_c
        The room target.
    flow
        The loop's heat per K of spread now.
    measured_range
        Lowest and highest qualifying daily outside mean.
    """
    grid = list(OUTSIDE_GRID)
    chosen = params_of(candidate.params) if candidate is not None else None
    body: Json = {
        "outside_c": grid,
        "configured": [num(context.configured(t), 2) for t in grid],
        "active": None,
        "candidate": None,
        "candidate_low": None,
        "candidate_high": None,
        "measured_range": None if measured_range is None else list(measured_range),
    }
    if active is not None:
        body["active"] = [num(_water(active, target_c, t, context, flow), 2) for t in grid]
    if chosen is not None and candidate is not None:
        water = [_water(chosen, target_c, t, context, flow) or 0.0 for t in grid]
        band = candidate.summary.get("band_k") or [0.0] * len(grid)
        body["candidate"] = [num(value, 2) for value in water]
        body["candidate_low"] = [num(w - b, 2) for w, b in zip(water, band, strict=False)]
        body["candidate_high"] = [num(w + b, 2) for w, b in zip(water, band, strict=False)]
    return body


def loss_json(learned: Learned | None, target_c: float, outside_now: float | None) -> Json:
    """Return the ``loss`` object: the daily points, the fitted line and today.

    Parameters
    ----------
    learned
        The latest learner run (``None``: none yet).
    target_c
        The room target the line is drawn at.
    outside_now
        The outside temperature now (``today``).
    """
    if learned is None:
        return {"points": [], "line": None, "today": None}
    points = [
        {
            "date": day.date.isoformat(),
            "outside_c": num(day.figures.outside_c, 2),
            "room_c": num(day.figures.room_c, 2),
            "heat_w": num(day.figures.loop_heat_w, 0),
            "sun_wm2": num(day.ghi_wm2, 1),
            "source": day.source,
            "excluded": day.excluded,
        }
        for day in learned.days
        if day.excluded != "today"
        and day.figures.loop_heat_w is not None
        and day.figures.outside_c is not None
        and day.figures.room_c is not None
    ]
    fit = learned.loss.fit
    g = learned.loss.g_w
    if fit is None or g is None:
        return {"points": points, "line": None, "today": None}
    grid = list(OUTSIDE_GRID)
    centre = [fit.slope * (target_c - t) - g for t in grid]
    halves = [fit.at(target_c - t)[1] for t in grid]
    today = None
    if outside_now is not None:
        today = {
            "outside_c": num(outside_now, 2),
            "loss_w": num(max(0.0, fit.slope * (target_c - outside_now) - g), 0),
        }
    return {
        "points": points,
        "line": {
            "outside_c": grid,
            "loss_w": [num(max(0.0, c), 0) for c in centre],
            "low_w": [num(max(0.0, c - h), 0) for c, h in zip(centre, halves, strict=True)],
            "high_w": [num(max(0.0, c + h), 0) for c, h in zip(centre, halves, strict=True)],
        },
        "today": today,
    }


def floor_json(params: CurveParams | None, priors: Sequence[str], flow: float | None) -> Json:
    """Return the ``floor`` object: ``K``, ``K_s`` at the flow now and the cycling lift.

    Parameters
    ----------
    params
        The parameters shown (approved, else the candidate).
    priors
        Their priors.
    flow
        The loop's heat per K of spread now.
    """
    if params is None:
        return {
            "k_w_per_k": None,
            "k_s_w_per_k": None,
            "c_full_k": None,
            "c_cycle_k": None,
            "q_full_w": None,
            "priors": list(priors),
            "table": [],
        }
    k_s = supply_figure(params.k_w_per_k, flow)
    rows = []
    heat = 0.0
    while heat <= FLOOR_HEAT_MAX_W:
        cycling = params.c_full_k + params.c_cycle_k * max(0.0, 1.0 - heat / params.q_full_w)
        rows.append(
            {
                "heat_w": num(heat, 0),
                "water_minus_room_k": num(heat / k_s + cycling, 2),
                "cycling_k": num(cycling, 2),
            }
        )
        heat += FLOOR_HEAT_STEP_W
    return {
        "k_w_per_k": num(params.k_w_per_k, 1),
        "k_s_w_per_k": num(k_s, 1),
        "c_full_k": num(params.c_full_k, 2),
        "c_cycle_k": num(params.c_cycle_k, 2),
        "q_full_w": num(params.q_full_w, 0),
        "priors": list(priors),
        "table": rows,
    }


def now_json(
    params: CurveParams | None,
    inputs: NowInputs,
    context: CurveContext,
    flow: float | None,
) -> Json:
    """Return the ``now`` object: the parts of the house curve at the latest decision.

    Parameters
    ----------
    params
        The parameters shown (approved, else the candidate).
    inputs
        What the latest decision says.
    context
        Configured curve and clamps.
    flow
        The loop's heat per K of spread now.
    """
    outside = inputs.outside_effective_c
    body: Json = {
        "target_c": num(inputs.target_c, 2),
        "outside_measured_c": num(inputs.outside_measured_c, 2),
        "outside_effective_c": num(outside, 2),
        "outside_source": inputs.outside_source,
        "sun_wm2": num(inputs.sun_wm2, 1),
        "q_w": None,
        "floor_k": None,
        "cycling_k": None,
        "house_curve_c": None,
        "configured_curve_c": None if outside is None else num(context.configured(outside), 2),
        "clamp": None,
        "room_pi_k": num(inputs.room_pi_k, 2),
        "setpoint_c": num(inputs.setpoint_c, 1),
    }
    if params is None or outside is None:
        return body
    value = house_curve(
        params,
        inputs.target_c,
        outside,
        inputs.sun_wm2,
        context.limits(outside),
        flow_w_per_k=flow,
        use_sun=context.use_sun,
    )
    body |= {
        "q_w": num(value.q_w, 0),
        "floor_k": num(value.floor_k, 2),
        "cycling_k": num(value.cycling_k, 2),
        "house_curve_c": num(value.water_c, 2),
        "clamp": value.clamp,
    }
    return body
