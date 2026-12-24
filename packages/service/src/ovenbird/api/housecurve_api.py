"""House-curve endpoints: the learned curve, its forecast, approval, rollback and refit.

``GET insight/house-curve`` and ``GET insight/house-curve/forecast?hours=48`` (1 to 72) are
open to every role. ``POST control/house-curve/approve {candidate_id}``, ``rollback {}``
and ``refit {}`` need ``admin`` and follow the request rules of :mod:`ovenbird.api.deps`.
Approve and rollback write the parameters through the configuration apply (a version,
audited); a refit starts a learner run (``202``), at most once per 10 min (``429``).
A read never runs the learner; before its first run the body says ``collecting`` with
``learner_not_run`` (or why the last attempt failed). While the candidate table cannot be
opened every route answers ``503`` with the reason.
See :mod:`ovenbird.housecurve.service`.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from ovenbird.api.auth import Role
from ovenbird.api.deps import RefusalAudit, bound, read_json, require_role
from ovenbird.api.models.base import returns
from ovenbird.api.models.housecurve import (
    HouseCurve as HouseCurveBody,
)
from ovenbird.api.models.housecurve import (
    HouseCurveActive,
    HouseCurveForecast,
    HouseCurveRefit,
)
from ovenbird.clock import iso_from_unix
from ovenbird.config import Settings
from ovenbird.control.loop import ControlLoop
from ovenbird.housecurve.forecast import MAX_HOURS, ForecastInputs, forecast_payload
from ovenbird.housecurve.payload import (
    candidate_json,
    curves_json,
    floor_json,
    loss_json,
    now_inputs,
    now_json,
    params_json,
    params_of,
)
from ovenbird.housecurve.service import (
    HouseCurve,
    HouseCurveRefusedError,
    HouseCurveUnavailableError,
    setting,
    sun_on,
)
from ovenbird.payloads import Json
from ovenbird.runtime import Runtime
from ovenbird_core import HeishaSignal
from ovenbird_core.control.housecurve import HouseCurveParams
from ovenbird_core.control.observe import as_number

MAX_CANDIDATE_ID = 64
MODES = ("off", "advise", "on")


@dataclass(frozen=True, slots=True)
class HouseCurveDeps:
    """What the house-curve handlers need.

    Parameters
    ----------
    runtime
        State store (the flow now) and clock.
    settings
        Settings (roles and request rules).
    house_curve
        The learner and its candidates.
    control
        The control loop (latest decision); ``None`` without one.
    audit
        Records refused state-changing requests.
    """

    runtime: Runtime
    settings: Settings
    house_curve: HouseCurve
    control: ControlLoop | None
    audit: RefusalAudit


def _flow(deps: HouseCurveDeps) -> float | None:
    """Return the flow the house curve is drawn at, l/min (``None``: the calibration flow).

    The flow the controller's latest decision used (``house_curve_flow_lpm``: filtered and
    clamped to the calibrated range); without one the fresh ``Pump_Flow`` clamped the same
    way (:meth:`~ovenbird_core.control.config.HouseCurveConfig.flow_in_use`), else the
    learner's mean flow clamped the same way.
    """
    record = _record(deps)
    state = record.get("controller_state") if record is not None else None
    recorded = as_number(state.get("house_curve_flow_lpm")) if isinstance(state, dict) else None
    if recorded is not None and recorded > 0.0:
        return recorded
    now = deps.runtime.clock()
    view = deps.runtime.store.view(HeishaSignal.PUMP_FLOW.value, now)
    flow = as_number(view.value) if view is not None and view.fresh else None
    config = deps.house_curve.settings.house_curve_config()
    if flow is not None and flow > 0.0:
        return config.flow_in_use(flow)[0]
    learned = deps.house_curve.latest
    if learned is None or learned.flow_lpm is None:
        return None
    return config.flow_in_use(learned.flow_lpm)[0]


def _record(deps: HouseCurveDeps) -> dict[str, Any] | None:
    """Return the latest decision's record, ``None`` before the first one."""
    latest = deps.control.latest if deps.control is not None else None
    record = latest.get("record") if latest is not None else None
    return record if isinstance(record, dict) else None


def _shown(deps: HouseCurveDeps) -> tuple[HouseCurveParams | None, str | None, list[str]]:
    """Return the parameters shown (approved, else the pending candidate) and their priors."""
    hc = deps.house_curve
    active, body = hc.active()
    if active is not None and body is not None:
        return active, "active", list(body.get("priors", []))
    pending = hc.store.pending()
    if pending is not None:
        params = params_of(pending.params, use_sun=sun_on(hc.settings))
        return params, "candidate", list(pending.params.get("priors", []))
    return None, None, []


def _mode(settings: Settings) -> str:
    """Return the house-curve mode (``off`` while the setting does not exist)."""
    mode = setting(settings, "mode", "off")
    return mode if mode in MODES else "off"


def unavailable(exc: HouseCurveUnavailableError) -> JSONResponse:
    """Return the ``503`` of a house curve whose candidate table cannot be opened."""
    return JSONResponse(
        {
            "detail": "the house curve is unavailable: its table in config.db cannot be opened",
            "code": "house_curve_unavailable",
            "reason": exc.reason,
        },
        status_code=503,
        headers={"Retry-After": "600"},
    )


def learner_why(hc: HouseCurve) -> str | None:
    """Return why there is no learner run yet (``None``: there is one).

    ``learner_not_run`` before the first attempt, ``learner_timeout`` after one that
    took too long, else ``learner_failed`` (the error is in ``learner_error``).
    """
    if hc.latest is not None:
        return None
    if hc.last_error is None:
        return "learner_not_run"
    return "learner_timeout" if hc.last_error == "timeout" else "learner_failed"


async def house_curve_get(deps: HouseCurveDeps) -> Json | JSONResponse:
    """``GET insight/house-curve``: the learned house curve, its parts and the candidates.

    Never runs the learner (the component and a refit do).

    Parameters
    ----------
    deps
        House-curve dependencies.
    """
    try:
        return _house_curve_body(deps)
    except HouseCurveUnavailableError as exc:
        return unavailable(exc)


def _house_curve_body(deps: HouseCurveDeps) -> Json:
    """Return the body of ``GET insight/house-curve`` (see :func:`house_curve_get`).

    Parameters
    ----------
    deps
        House-curve dependencies.

    Raises
    ------
    HouseCurveUnavailableError
        While the candidate table cannot be opened.
    """
    hc = deps.house_curve
    settings = hc.settings
    learned = hc.latest
    context = hc.context()
    inputs = now_inputs(_record(deps), settings.control_comfort_c)
    flow = _flow(deps)
    active, active_body = hc.active()
    pending = hc.store.pending()
    previous = hc.previous()
    shown, _, priors = _shown(deps)
    mode = _mode(settings)
    why: list[str] = []
    learner = learner_why(hc)
    if learner is not None:
        why.append(learner)
    use_sun = sun_on(settings)
    if pending is not None and params_of(pending.params, use_sun=use_sun, flow_lpm=flow) is None:
        why.append("candidate_params_invalid")
    if pending is not None and pending.credible:
        status = "candidate"
    elif active is not None:
        status = "approved"
    else:
        status = "collecting"
    if pending is not None and not pending.credible:
        why.extend(pending.summary.get("reasons", []))
    elif pending is None and learned is not None and learned.params is None:
        why.extend(learned.reasons)
    if mode == "on" and (active is None or inputs.fallback is not None):
        status = "fallback"
        why.append(inputs.fallback or "no_approved_parameters")
    newest = hc.store.latest()
    measured = learned.measured_range if learned is not None else None
    return {
        "mode": mode,
        "status": status,
        "why_not": list(dict.fromkeys(why)),
        "computed_at": None if learned is None else iso_from_unix(learned.computed_at),
        "attempted_at": None if hc.last_attempt_at is None else iso_from_unix(hc.last_attempt_at),
        "learner_error": None if learned is not None else hc.last_error,
        "active": active_body,
        "candidate": None if pending is None else candidate_json(pending),
        "previous": None
        if previous is None
        else params_json(previous.params, previous, previous.id),
        "curves": curves_json(
            active,
            pending,
            context,
            inputs.target_c,
            flow,
            None if measured is None else [round(value, 1) for value in measured],
        ),
        "loss": loss_json(learned, inputs.target_c, inputs.outside_effective_c),
        "floor": floor_json(shown, priors, flow),
        "now": now_json(shown, inputs, context, flow),
        "backtest": [] if newest is None else newest.backtest,
    }


async def forecast_get(
    deps: HouseCurveDeps, hours: Annotated[int, Query(ge=1, le=MAX_HOURS)] = 48
) -> Json | JSONResponse:
    """``GET insight/house-curve/forecast``: the house curve hour by hour (24 h back, then ahead).

    Parameters
    ----------
    deps
        House-curve dependencies.
    hours
        Hours ahead (1 to 72).
    """
    hc = deps.house_curve
    settings = hc.settings
    config = settings.controller_config()
    inputs = now_inputs(_record(deps), settings.control_comfort_c)
    try:
        shown, origin, _ = _shown(deps)
    except HouseCurveUnavailableError as exc:
        return unavailable(exc)
    outside = config.outside
    signal = HeishaSignal.OUTSIDE_TEMP.value if outside is None else str(outside.signal)
    body = ForecastInputs(
        params=shown,
        params_source=origin,
        context=hc.context(),
        lead=config.forecast_lead,
        outside_signal=signal,
        target_c=inputs.target_c,
        room_pi_k=inputs.room_pi_k or 0.0,
        outside_now_c=inputs.outside_measured_c,
        flow_lpm=_flow(deps),
    )
    return await asyncio.to_thread(
        forecast_payload, settings.history_path, deps.runtime.clock().wall, hours, body
    )


def _refused(exc: HouseCurveRefusedError) -> JSONResponse:
    """Return the refusal as a response (with ``Retry-After`` on ``429``)."""
    headers = None
    if exc.status == 429 and "retry_after" in exc.body:
        headers = {"Retry-After": str(int(exc.body["retry_after"]))}
    return JSONResponse(exc.body, status_code=exc.status, headers=headers)


async def approve(deps: HouseCurveDeps, request: Request) -> Json | JSONResponse:
    """``POST control/house-curve/approve``: approve the pending candidate (compare-and-set)."""
    who = require_role(request, deps.settings, Role.ADMIN, deps.audit)
    body = await read_json(request)
    candidate_id = body.get("candidate_id")
    if not isinstance(candidate_id, str) or not 0 < len(candidate_id) <= MAX_CANDIDATE_ID:
        return JSONResponse(
            {"detail": f"candidate_id must be a string of 1 to {MAX_CANDIDATE_ID} characters"},
            status_code=422,
        )
    try:
        return deps.house_curve.approve(candidate_id, who.actor)
    except HouseCurveRefusedError as exc:
        return _refused(exc)
    except HouseCurveUnavailableError as exc:
        return unavailable(exc)


async def rollback(deps: HouseCurveDeps, request: Request) -> Json | JSONResponse:
    """``POST control/house-curve/rollback``: back to the previously approved parameters."""
    who = require_role(request, deps.settings, Role.ADMIN, deps.audit)
    await read_json(request)
    try:
        return deps.house_curve.roll_back(who.actor)
    except HouseCurveRefusedError as exc:
        return _refused(exc)
    except HouseCurveUnavailableError as exc:
        return unavailable(exc)


async def refit(deps: HouseCurveDeps, request: Request) -> JSONResponse:
    """``POST control/house-curve/refit``: start a learner run that stores a candidate."""
    who = require_role(request, deps.settings, Role.ADMIN, deps.audit)
    await read_json(request)
    hc = deps.house_curve
    if hc.unavailable is not None:
        return unavailable(HouseCurveUnavailableError(hc.unavailable))
    try:
        return JSONResponse(hc.request_refit(who.actor), status_code=202)
    except HouseCurveRefusedError as exc:
        return _refused(exc)


def build_house_curve_router(
    runtime: Runtime,
    settings: Settings,
    house_curve: HouseCurve,
    control: ControlLoop | None,
    audit: RefusalAudit,
) -> APIRouter:
    """Return the house-curve routes.

    Parameters
    ----------
    runtime
        State store and clock.
    settings
        Settings (roles and request rules).
    house_curve
        The learner and its candidates.
    control
        The control loop (latest decision); ``None`` without one.
    audit
        Records refused state-changing requests.

    Returns
    -------
    APIRouter
        Routes without prefix (the caller adds ``/api/v1``).
    """
    deps = HouseCurveDeps(runtime, settings, house_curve, control, audit)
    router = APIRouter()
    router.get("/insight/house-curve", **returns(HouseCurveBody))(bound(house_curve_get, deps))
    router.get("/insight/house-curve/forecast", **returns(HouseCurveForecast))(
        bound(forecast_get, deps)
    )
    router.post("/control/house-curve/approve", **returns(HouseCurveActive))(bound(approve, deps))
    router.post("/control/house-curve/rollback", **returns(HouseCurveActive))(bound(rollback, deps))
    router.post("/control/house-curve/refit", status_code=202, **returns(HouseCurveRefit))(
        bound(refit, deps)
    )
    return router
