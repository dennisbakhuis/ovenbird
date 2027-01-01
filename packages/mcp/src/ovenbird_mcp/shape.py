"""Trimming of API replies into compact, model-friendly dictionaries."""

from collections.abc import Iterable, Mapping
from typing import Any, Final

MAX_DECISIONS: Final = 200
MAX_NOTE_CHARS: Final = 600
MAX_LIST_NOTE_CHARS: Final = 200
MAX_POINTS: Final = 200
MAX_SCHEDULE_CHANGES: Final = 40
MAX_PERIODS: Final = 40
MAX_ALARM_EVENTS: Final = 100
CONFIG_HINT: Final = (
    "only the fields whose value differs from the default; pass group (e.g. control) or "
    "prefix (e.g. control_cycling_) for every field they match"
)
STATUS_TEMPERATURES: Final = {
    "outside": "main/Outside_Temp",
    "water_outlet": "main/Main_Outlet_Temp",
    "water_inlet": "main/Main_Inlet_Temp",
}
STATUS_SIGNALS: Final = (
    *STATUS_TEMPERATURES.values(),
    "main/Z1_Water_Target_Temp",
    "main/Compressor_Freq",
    "main/Heatpump_State",
    "main/Heating_Mode",
    "main/Error",
)
ALARM_KEYS: Final = ("code", "severity", "message", "since")
ALARM_EVENT_KEYS: Final = ("at", "code", "severity", "event", "message")
DAY_KEYS: Final = (
    "date",
    "partial",
    "coverage",
    "electric_kwh",
    "heat_kwh",
    "cop",
    "compressor_starts",
    "thermostatic_starts",
    "defrosts",
    "outside_mean_c",
    "room_mean_c",
    "setpoint_mean_c",
)
PERIOD_KEYS: Final = (
    "id",
    "label",
    "days",
    "data_days",
    "partial",
    "coverage",
    "heat_kwh",
    "electric_kwh",
    "cop",
    "scop",
    "outside_mean_c",
    "hdd",
    "kwh_per_hdd",
    "starts",
    "defrosts",
    "grid_import_kwh",
    "grid_export_kwh",
    "pv_kwh",
    "hp_pv_share",
)
MAX_COMMANDS: Final = 200
MAX_EPISODES: Final = 20
MAX_DETAIL_CHARS: Final = 200
COMMAND_KEYS: Final = ("at", "kind", "value", "status", "attempt")
RUN_KEYS: Final = (
    "runs",
    "censored",
    "short_runs",
    "short_share",
    "median_min",
    "mean_min",
    "longest_min",
    "min_off_min",
)
DIVERGENCE_KEYS: Final = (
    "minutes",
    "compared_minutes",
    "coverage",
    "mean_abs_k",
    "max_abs_k",
    "bias_k",
    "hours_over",
    "episodes",
    "longest_episode_min",
)
EPISODE_KEYS: Final = (
    "start",
    "end",
    "minutes",
    "max_abs_k",
    "max_diff_k",
    "ovenbird_c",
    "pump_c",
    "reason",
    "mode",
    "writer",
    "ended_by",
)
WEATHER_SERIES: Final = ("measured", "filtered", "forecast", "curve_outlook")
CHANGE_KEYS: Final = ("at", "local", "slot", "action", "target_c", "value", "conditional")


def pick(source: Mapping[str, Any] | None, keys: Iterable[str]) -> dict[str, Any]:
    """Return ``source`` reduced to ``keys``, missing keys as ``None``."""
    data = source or {}
    return {key: data.get(key) for key in keys}


def cap_text(text: object, limit: int) -> str | None:
    """Return ``text`` cut to ``limit`` characters with an ellipsis, ``None`` stays ``None``."""
    if text is None:
        return None
    value = str(text)
    return value if len(value) <= limit else value[: limit - 1] + "…"


def signal_value(signals: Mapping[str, Any], name: str) -> Any:
    """Return the value of a snapshot signal, ``None`` when it is absent."""
    return (signals.get(name) or {}).get("value")


def status(snapshot: Mapping[str, Any], latest: Mapping[str, Any]) -> dict[str, Any]:
    """Build the status answer from ``snapshot`` and ``decisions/latest``.

    Parameters
    ----------
    snapshot
        The ``snapshot`` reply.
    latest
        The ``decisions/latest`` reply.

    Returns
    -------
    dict
        Mode, temperatures, setpoints, compressor, power state, holds, stove and alarms.
    """
    signals = snapshot.get("signals") or {}
    derived = snapshot.get("derived") or {}
    control = latest.get("control") or {}
    decision = latest.get("decision") or {}
    adapter = control.get("adapter") or {}
    stove = control.get("stove") or {}
    power = signals.get("main/Heatpump_State") or {}
    heating = signals.get("main/Heating_Mode") or {}
    return {
        "at": snapshot.get("at"),
        "mode": control.get("mode"),
        "configured_mode": control.get("configured_mode"),
        "paused": control.get("paused"),
        "pump_power": power.get("label") or power.get("value"),
        "heating_mode": heating.get("label") or heating.get("value"),
        "temperatures_c": {
            "room": (control.get("room") or {}).get("value"),
            **{name: signal_value(signals, signal) for name, signal in STATUS_TEMPERATURES.items()},
        },
        "setpoint_c": {
            "ovenbird": decision.get("setpoint"),
            "pump": signal_value(signals, "main/Z1_Water_Target_Temp"),
        },
        "compressor": {
            "running": (derived.get("compressor_running") or {}).get("value"),
            "frequency_hz": signal_value(signals, "main/Compressor_Freq"),
        },
        "defrost_active": (derived.get("defrost_active") or {}).get("value"),
        "holds": {"reason": adapter.get("hold"), "until": adapter.get("hold_until")}
        if adapter.get("hold")
        else None,
        "stove": {"active": stove.get("active"), "source": stove.get("source")}
        if stove.get("enabled")
        else None,
        "alarms": [pick(alarm, ALARM_KEYS) for alarm in control.get("alarms") or []],
        "heishamon_alive": (snapshot.get("heishamon") or {}).get("alive"),
        "links": snapshot.get("links"),
        "stale_signals": sorted(
            name
            for name in STATUS_SIGNALS
            if name in signals and not (signals[name] or {}).get("fresh", True)
        ),
    }


def latest_decision(latest: Mapping[str, Any]) -> dict[str, Any]:
    """Build the latest-decision answer: the why, the intents and the commands."""
    decision = latest.get("decision")
    if not decision:
        return {"decision": None}
    control = latest.get("control") or {}
    return {
        "at": decision.get("at"),
        "mode": decision.get("mode"),
        "control_mode": control.get("mode"),
        "ladder": decision.get("ladder"),
        "reason": decision.get("reason"),
        "setpoint": decision.get("setpoint"),
        "note": cap_text(decision.get("note"), MAX_NOTE_CHARS),
        "intents": [
            pick(item, ("kind", "intent", "actual", "action", "reason"))
            for item in decision.get("arbiter") or []
        ],
        "commands": [
            pick(item, ("at", "kind", "value", "status")) for item in decision.get("commands") or []
        ],
        "config_version": decision.get("config_version"),
        "refusals": control.get("refusals") or [],
    }


def decisions(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the decisions answer: compact entries, oldest first."""
    entries = [
        {
            **pick(item, ("at", "mode", "ladder", "reason", "setpoint")),
            "note": cap_text(item.get("note"), MAX_LIST_NOTE_CHARS),
        }
        for item in (reply.get("decisions") or [])[-MAX_DECISIONS:]
    ]
    return {
        "from": reply.get("from"),
        "to": reply.get("to"),
        "count": len(entries),
        "decisions": entries,
    }


def thin(points: list[Any], limit: int) -> list[Any]:
    """Return at most ``limit`` evenly spaced points, always keeping the first and last."""
    if len(points) <= limit:
        return points
    stride = (len(points) - 1) / (limit - 1)
    return [points[round(index * stride)] for index in range(limit)]


def history(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the history answer: series thinned to the point budget."""
    series: dict[str, Any] = {}
    for name, item in (reply.get("series") or {}).items():
        points = item.get("points") or []
        entry: dict[str, Any] = {"unit": item.get("unit"), "points": thin(points, MAX_POINTS)}
        if len(points) > MAX_POINTS:
            entry["downsampled_from"] = len(points)
        series[name] = entry
    return {
        "from": reply.get("from"),
        "to": reply.get("to"),
        "step_s": reply.get("step"),
        "series": series,
    }


def alarms(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the alarms answer: active alarms and events without their detail."""
    events = [pick(item, ALARM_EVENT_KEYS) for item in reply.get("events") or []]
    return {
        "from": reply.get("from"),
        "to": reply.get("to"),
        "active": [pick(item, ALARM_KEYS) for item in reply.get("active") or []],
        "events": events[-MAX_ALARM_EVENTS:],
    }


def energy_daily(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the daily energy answer with totals over the completed days."""
    days = [pick(item, DAY_KEYS) for item in reply.get("days") or []]
    done = [
        day
        for day in days
        if not day["partial"] and day["electric_kwh"] is not None and day["heat_kwh"] is not None
    ]
    electric = sum(day["electric_kwh"] for day in done)
    heat = sum(day["heat_kwh"] for day in done)
    return {
        "timezone": reply.get("timezone"),
        "days": days,
        "totals": {
            "days": len(done),
            "electric_kwh": round(electric, 2),
            "heat_kwh": round(heat, 2),
            "cop": round(heat / electric, 2) if electric else None,
        },
    }


def energy_periods(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the period energy answer without the scatter, curves and archive."""
    periods = [pick(item, PERIOD_KEYS) for item in reply.get("periods") or []]
    return {
        "by": reply.get("by"),
        "timezone": reply.get("timezone"),
        "hdd_base_c": reply.get("hdd_base_c"),
        "periods": periods[-MAX_PERIODS:],
    }


def schedule(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the schedule preview answer, cut to the first changes."""
    changes = reply.get("changes") or []
    return {
        "from": reply.get("from"),
        "to": reply.get("to"),
        "timezone": reply.get("timezone"),
        "total_changes": len(changes),
        "changes": [pick(item, CHANGE_KEYS) for item in changes[:MAX_SCHEDULE_CHANGES]],
    }


def boost_away_features(
    boost: Mapping[str, Any], away: Mapping[str, Any], features: Mapping[str, Any]
) -> dict[str, Any]:
    """Build the boost, away and feature-state answer."""
    request = boost.get("request") or {}
    return {
        "mode": features.get("mode"),
        "boost": {
            **pick(boost, ("enabled", "active", "paused", "shift_k", "target_c", "remaining_s")),
            "until": request.get("until"),
        },
        "away": pick(
            away, ("enabled", "active", "phase", "paused", "target_c", "until", "comfort_from")
        ),
        "features": {item["id"]: item["state"] for item in features.get("features") or []},
    }


HOUSE_PARAM_KEYS: Final = (
    "h_w_per_k",
    "g_w",
    "sun_w_per_wm2",
    "k_w_per_k",
    "c_full_k",
    "c_cycle_k",
    "q_full_w",
    "priors",
    "sources",
    "candidate_id",
    "approved_at",
    "approved_by",
)
HOUSE_CANDIDATE_KEYS: Final = (
    "id",
    "created_at",
    "credible",
    "reasons",
    "days_used",
    "span_k",
    "band_at_minus10_k",
)
HOUSE_CURVE_OUTSIDE: Final = (-10.0, -5.0, 0.0, 5.0, 10.0, 15.0)


def _house_params(item: Mapping[str, Any] | None, extra: Iterable[str] = ()) -> Any:
    """Return the numbers, priors and approval of a house-curve parameter set."""
    if not item:
        return None
    return pick(item, (*HOUSE_PARAM_KEYS, *extra))


def house_curve(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the house-curve answer: status, parameters, a few curve points, now, backtest.

    The daily loss points, the full curves and the floor table are left out.
    """
    curves = reply.get("curves") or {}
    grid = list(curves.get("outside_c") or [])
    points = []
    for outside in HOUSE_CURVE_OUTSIDE:
        if outside not in grid:
            continue
        index = grid.index(outside)
        row: dict[str, Any] = {"outside_c": outside}
        for key in ("configured", "active", "candidate"):
            values = curves.get(key)
            row[key] = values[index] if isinstance(values, list) else None
        points.append(row)
    return {
        "mode": reply.get("mode"),
        "status": reply.get("status"),
        "why_not": reply.get("why_not") or [],
        "computed_at": reply.get("computed_at"),
        "active": _house_params(reply.get("active")),
        "candidate": _house_params(reply.get("candidate"), HOUSE_CANDIDATE_KEYS),
        "measured_outside_range_c": curves.get("measured_range"),
        "curve_c": points,
        "now": reply.get("now"),
        "backtest": reply.get("backtest") or [],
    }


def action_result(reply: Mapping[str, Any], state: Mapping[str, Any] | None) -> dict[str, Any]:
    """Build the answer of an action: the stored request and the resulting state."""
    return {"ok": True, "request": reply.get("request"), "state": state}


def config(
    reply: Mapping[str, Any],
    groups: Mapping[str, str] | None = None,
    *,
    group: str | None = None,
    prefix: str | None = None,
) -> dict[str, Any]:
    """Build the configuration answer: effective value, source and default per field.

    Without ``group`` and ``prefix`` only the fields whose value differs from the default
    are kept (the full list is large), with ``changed_only``, the ``total`` field count
    and a ``hint`` that a filter gives every field.

    Parameters
    ----------
    reply
        The ``config`` reply.
    groups
        Group of each field name, from ``config/schema``; needed for ``group``.
    group
        Keep only the fields of this group.
    prefix
        Keep only the fields whose name starts with this text.

    Returns
    -------
    dict
        Versions, mode and the chosen fields; ``default`` only where it differs from ``value``.
    """
    changed_only = not group and not prefix
    items = reply.get("fields") or {}
    fields: dict[str, Any] = {}
    for name, item in sorted(items.items()):
        if prefix and not name.startswith(prefix):
            continue
        if group and (groups or {}).get(name) != group:
            continue
        changed = item.get("default") != item.get("value")
        if changed_only and not changed:
            continue
        entry: dict[str, Any] = {"value": item.get("value"), "source": item.get("source")}
        if changed:
            entry["default"] = item.get("default")
        fields[name] = entry
    body: dict[str, Any] = {
        "version": reply.get("version"),
        "applied_version": reply.get("applied_version"),
        "updated_at": reply.get("updated_at"),
        "mode": reply.get("mode"),
        "count": len(fields),
        "fields": fields,
    }
    if changed_only:
        body |= {"changed_only": True, "total": len(items), "hint": CONFIG_HINT}
    if group and not fields:
        body["groups"] = sorted(set((groups or {}).values()))
    return body


def commands(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the command journal answer: compact entries without topic and payload."""
    entries = [
        {**pick(item, COMMAND_KEYS), "detail": cap_text(item.get("detail"), MAX_DETAIL_CHARS)}
        for item in (reply.get("commands") or [])[-MAX_COMMANDS:]
    ]
    return {
        "from": reply.get("from"),
        "to": reply.get("to"),
        "count": len(entries),
        "commands": entries,
    }


def runs(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the run statistics answer: the total and each day without histograms."""
    return {
        "timezone": reply.get("timezone"),
        "short_run_min": reply.get("short_run_min"),
        "total": pick(reply.get("total"), RUN_KEYS),
        "days": [
            {**pick(item, ("date", "partial")), **pick(item, RUN_KEYS)}
            for item in reply.get("days") or []
        ],
    }


def weather(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the weather answer: now, error statistics and thinned series.

    The past forecast is left out; a disabled forecast gives the service's short answer.
    """
    if not reply.get("enabled"):
        return pick(reply, ("enabled", "provider", "reason", "location"))
    body = pick(
        reply, ("enabled", "provider", "issued", "age", "stale", "location", "now", "error")
    )
    for name in WEATHER_SERIES:
        series = reply.get(name) or {}
        points = series.get("points") or []
        entry: dict[str, Any] = {"step": series.get("step"), "points": thin(points, MAX_POINTS)}
        if len(points) > MAX_POINTS:
            entry["downsampled_from"] = len(points)
        body[name] = entry
    return body


def shadow_divergence(reply: Mapping[str, Any]) -> dict[str, Any]:
    """Build the divergence answer: summary, per-day figures and the newest episodes.

    The per-minute series is left out.
    """
    episodes = reply.get("episodes") or []
    return {
        "from": reply.get("from"),
        "to": reply.get("to"),
        "step_s": reply.get("step"),
        "threshold_k": reply.get("threshold_k"),
        "summary": pick(reply.get("summary"), DIVERGENCE_KEYS),
        "days": [
            {"date": item.get("date"), **pick(item, DIVERGENCE_KEYS)}
            for item in reply.get("days") or []
        ],
        "episodes_total": reply.get("episodes_total"),
        "episodes": [
            {**pick(item, EPISODE_KEYS), "explained": bool(item.get("explained"))}
            for item in episodes[-MAX_EPISODES:]
        ],
    }
