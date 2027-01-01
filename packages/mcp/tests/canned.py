"""Canned ovenbird API replies, shaped like docs/api-v1.md."""

from typing import Any

SNAPSHOT: dict[str, Any] = {
    "at": "2026-01-14T18:00:00Z",
    "heishamon": {"alive": True, "last_heartbeat_age": 3.2, "lwt": "Online"},
    "links": {"ha": True, "mqtt": True},
    "signals": {
        "main/Outside_Temp": {"value": 3, "unit": "°C", "label": None, "fresh": True},
        "main/Main_Outlet_Temp": {"value": 33.5, "unit": "°C", "label": None, "fresh": True},
        "main/Main_Inlet_Temp": {"value": 29.0, "unit": "°C", "label": None, "fresh": True},
        "main/Z1_Water_Target_Temp": {"value": 31, "unit": "°C", "label": None, "fresh": True},
        "main/Compressor_Freq": {"value": 41, "unit": "Hz", "label": None, "fresh": True},
        "main/Heatpump_State": {"value": 1, "unit": None, "label": "on", "fresh": True},
        "main/Heating_Mode": {"value": 1, "unit": None, "label": "heat", "fresh": False},
        "main/Error": {"value": 0, "unit": None, "label": None, "fresh": True},
        "main/Pump_Flow": {"value": 12.0, "unit": "l/min", "label": None, "fresh": True},
        "ha/sensor.big": {"value": 1, "unit": None, "label": None, "fresh": True},
    },
    "derived": {
        "compressor_running": {"value": True, "reason": None},
        "defrost_active": {"value": False, "reason": None},
        "dhw_active": {"value": False, "reason": None},
        "heat_delivered_w": {"value": 8400.0, "reason": None},
    },
    "defrost": {"active": False, "mode": None},
}

CONTROL: dict[str, Any] = {
    "mode": "auto",
    "configured_mode": "auto",
    "paused": False,
    "releasing": False,
    "refusals": [],
    "alarms": [
        {
            "code": "foreign_writer",
            "severity": "warning",
            "message": "someone else changed the setpoint",
            "since": "2026-01-14T17:00:00Z",
            "detail": {"x": "y" * 500},
        }
    ],
    "adapter": {
        "hold": "foreign writer",
        "hold_until": "2026-01-14T19:00:00Z",
        "hold_latched": False,
        "counters": {"sent": 12},
    },
    "room": {"signal": "ha/sensor.living_room_temperature", "value": 21.9, "fresh": True},
    "stove": {"enabled": True, "active": True, "source": "auto", "trigger": "level"},
}

DECISION: dict[str, Any] = {
    "at": "2026-01-14T18:00:00Z",
    "controller": "ovenbird",
    "mode": "auto",
    "ladder": "schedule_curve_feedback",
    "reason": "room_feedback",
    "setpoint": 31,
    "note": "Room 0.4 K below target. " + "n" * 900,
    "arbiter": [
        {
            "kind": "water_setpoint",
            "intent": 31,
            "actual": 30,
            "action": "send",
            "reason": "pump reports 30",
        }
    ],
    "commands": [
        {
            "at": "2026-01-14T18:00:01Z",
            "kind": "water_setpoint",
            "value": 31,
            "status": "queued",
            "topic": "panasonic_heat_pump/commands/SetCurves",
            "payload": "{}",
        }
    ],
    "config_version": 12,
    "record": {"schema": 1, "inputs_used": {"big": "x" * 5000}},
}

LATEST: dict[str, Any] = {"decision": DECISION, "control": CONTROL}


def decisions(count: int) -> dict[str, Any]:
    """Return a decisions reply with ``count`` entries."""
    return {
        "from": "2026-01-14T00:00:00Z",
        "to": "2026-01-15T00:00:00Z",
        "limit": count,
        "decisions": [{**DECISION, "at": f"2026-01-14T10:{i % 60:02d}:00Z"} for i in range(count)],
    }


def history(points: int) -> dict[str, Any]:
    """Return a history reply with ``points`` points in one series."""
    return {
        "from": "2026-01-01T00:00:00Z",
        "to": "2026-01-10T00:00:00Z",
        "step": 60,
        "series": {
            "main/Outside_Temp": {
                "unit": "°C",
                "points": [[f"t{i}", float(i)] for i in range(points)],
            },
            "main/Nope": {"unit": None, "points": []},
        },
    }


ALARMS: dict[str, Any] = {
    "from": "a",
    "to": "b",
    "limit": 500,
    "active": [{"code": "low_flow", "severity": "critical", "message": "m", "since": "s"}],
    "events": [
        {
            "at": "2026-01-14T10:00:00Z",
            "code": "low_flow",
            "severity": "critical",
            "event": "raised",
            "message": "Pump_Flow 3.0",
            "detail": {"big": "z" * 500},
        }
    ],
}

DAILY: dict[str, Any] = {
    "timezone": "Europe/Amsterdam",
    "band_below_k": 0.5,
    "room_signal": "ha/sensor.living_room_temperature",
    "days": [
        {
            "date": "2026-01-14",
            "from": "x",
            "to": "y",
            "hours": 24.0,
            "partial": False,
            "coverage": 0.98,
            "electric_kwh": 9.6,
            "heat_kwh": 39.2,
            "cop": 4.08,
            "compressor_starts": 4,
            "thermostatic_starts": 2,
            "run_s": 51000,
            "defrosts": 3,
            "outside_mean_c": 3.1,
            "room_mean_c": 21.4,
            "setpoint_mean_c": 31.7,
            "writes": 21,
        },
        {
            "date": "2026-01-15",
            "partial": True,
            "coverage": 0.5,
            "electric_kwh": 4.0,
            "heat_kwh": 16.0,
            "cop": 4.0,
            "compressor_starts": 2,
            "defrosts": 1,
            "outside_mean_c": 2.0,
            "room_mean_c": 21.0,
            "setpoint_mean_c": 31.0,
        },
    ],
}

PERIODS: dict[str, Any] = {
    "by": "month",
    "timezone": "Europe/Amsterdam",
    "hdd_base_c": 18.0,
    "periods": [
        {
            "id": f"2026-{m:02d}",
            "label": f"m{m}",
            "days": 30,
            "data_days": 30,
            "partial": False,
            "heat_kwh": 500.0,
            "electric_kwh": 125.0,
            "cop": 4.0,
            "scop": None,
            "outside_mean_c": 5.0,
            "hdd": 300.0,
            "kwh_per_hdd": 1.6,
            "starts": 100,
            "defrosts": 10,
            "grid_import_kwh": None,
            "pv_kwh": None,
            "coverage": 1.0,
        }
        for m in range(1, 13)
    ],
    "points": [{"date": "d", "hdd": 1.0}] * 400,
    "curves": [{"id": "c", "points": [[0, 0.0, 0.0]] * 400}],
    "archive": {"enabled": True},
}

SCHEDULE: dict[str, Any] = {
    "from": "a",
    "to": "b",
    "timezone": "Europe/Amsterdam",
    "changes": [
        {
            "slot": "room",
            "entry_id": i,
            "action": "room_setback",
            "value": None,
            "target_c": 19.0,
            "conditional": False,
            "at": f"2026-12-14T22:{i % 60:02d}:00Z",
            "local": "23:00",
        }
        for i in range(80)
    ],
}

BOOST: dict[str, Any] = {
    "enabled": True,
    "active": True,
    "paused": None,
    "shift_k": 1.0,
    "target_c": 22.0,
    "remaining_s": 5400.0,
    "default_s": 7200.0,
    "default_k": 1.0,
    "request": {"offset_k": 1.0, "until": "2026-01-14T19:00:00Z", "actor": "operator"},
}

AWAY: dict[str, Any] = {
    "enabled": True,
    "active": False,
    "phase": None,
    "paused": None,
    "target_c": None,
    "until": None,
    "default_target_c": 16.0,
    "request": None,
}

FEATURES: dict[str, Any] = {
    "mode": "auto",
    "features": [
        {
            "id": "boost",
            "state": "active_now",
            "enabled": True,
            "active": True,
            "experimental": False,
            "on_available": True,
        },
        {
            "id": "dayshift",
            "state": "shadow",
            "enabled": True,
            "active": False,
            "experimental": True,
            "on_available": False,
        },
    ],
}

ME: dict[str, Any] = {"role": "read", "via": "token", "admin_configured": True, "auth": "on"}


HOUSE_CURVE: dict[str, Any] = {
    "mode": "advise",
    "status": "candidate",
    "why_not": [],
    "computed_at": "2026-01-14T02:30:00Z",
    "active": None,
    "candidate": {
        "h_w_per_k": 350.0,
        "g_w": 600.0,
        "sun_w_per_wm2": 10.0,
        "k_w_per_k": 700.0,
        "c_full_k": 0.5,
        "c_cycle_k": 2.5,
        "q_full_w": 4000.0,
        "priors": ["c_cycle", "q_full"],
        "sources": {"h": "fit_other_controller", "c_cycle": "prior"},
        "bands": {"h": [300.0, 400.0], "g": None, "sun": None, "c_cycle": None},
        "candidate_id": "hc-1",
        "approved_at": None,
        "approved_by": None,
        "id": "hc-1",
        "created_at": "2026-01-14T02:30:00Z",
        "status": "pending",
        "days_used": 40,
        "span_k": 9.1,
        "band_at_minus10_k": 1.2,
        "credible": True,
        "reasons": [],
    },
    "previous": None,
    "curves": {
        "outside_c": [float(t) for t in range(-10, 21)],
        "configured": [40.0 - 0.6 * (t + 10) for t in range(-10, 21)],
        "active": None,
        "candidate": [40.5 - 0.5 * (t + 10) for t in range(-10, 21)],
        "candidate_low": None,
        "candidate_high": None,
        "measured_range": [1.0, 16.0],
    },
    "loss": {"points": [{"date": "2026-01-13"}] * 60, "line": None, "today": None},
    "floor": {"table": [{"heat_w": 0}] * 17},
    "now": {"target_c": 21.5, "house_curve_c": 30.0},
    "backtest": [{"date": "2026-01-13", "asked_c": 30.1, "held_c": 30.0, "error_k": 0.1}],
}

CONFIG: dict[str, Any] = {
    "version": 12,
    "applied_version": 11,
    "updated_at": "2026-01-14T10:00:00Z",
    "updated_by": "admin",
    "mode": {"configured": "auto", "effective": "auto", "paused": False},
    "fields": {
        "control_comfort_c": {
            "value": 21.5,
            "source": "store",
            "locked": False,
            "stored": 21.5,
            "default": 21.0,
        },
        "control_dwell_s": {
            "value": 300,
            "source": "default",
            "locked": False,
            "stored": None,
            "default": 300,
        },
        "history_1m_days": {
            "value": 90,
            "source": "env",
            "locked": True,
            "stored": None,
            "default": 90,
        },
        "mqtt_password": {
            "value": "set",
            "source": "env",
            "locked": True,
            "stored": None,
            "default": None,
        },
    },
}

CONFIG_SCHEMA: dict[str, Any] = {
    "fields": {
        "control_comfort_c": {"group": "control"},
        "control_dwell_s": {"group": "control"},
        "history_1m_days": {"group": "history"},
        "mqtt_password": {"group": "mqtt"},
    }
}

COMMANDS: dict[str, Any] = {
    "from": "2026-01-14T00:00:00Z",
    "to": "2026-01-15T00:00:00Z",
    "limit": 500,
    "commands": [
        {
            "at": f"2026-01-14T10:{i % 60:02d}:00Z",
            "kind": "water_setpoint",
            "value": 31,
            "status": "verified",
            "attempt": 1,
            "topic": "panasonic_heat_pump/commands/SetCurves",
            "payload": "x" * 400,
            "detail": "d" * 500,
        }
        for i in range(250)
    ],
}

RUN_TOTAL: dict[str, Any] = {
    "runs": 41,
    "censored": 1,
    "short_runs": 6,
    "short_share": 0.146,
    "median_min": 48.0,
    "mean_min": 61.3,
    "longest_min": 240.0,
    "min_off_min": 12.0,
    "histogram": [{"from_min": 0, "to_min": 10, "runs": 2}],
}

RUNS: dict[str, Any] = {
    "timezone": "Europe/Amsterdam",
    "short_run_min": 20.0,
    "signal": "main/Compressor_Freq",
    "total": RUN_TOTAL,
    "days": [{"date": "2026-01-14", "from": "a", "to": "b", "partial": False, **RUN_TOTAL}],
}

WEATHER: dict[str, Any] = {
    "enabled": True,
    "provider": "open-meteo",
    "issued": "2026-01-14T09:00:00Z",
    "age": 1200.0,
    "stale": False,
    "location": {"latitude": 52.0, "longitude": 5.0, "source": "manual"},
    "now": {"measured_c": 2, "filtered_c": -0.3, "forecast_c": 1.4, "curve_c": 34.1},
    "measured": {"step": 900, "points": [[f"t{i}", 2.0] for i in range(500)]},
    "filtered": {"step": 900, "points": [["t", -0.3]]},
    "forecast": {"step": 3600, "points": [["t", 1.4, 0.0, 100.0, 3.2]]},
    "forecast_past": {"lead_h": 24, "points": [["t", 2.1]]},
    "error": {"lead_h": [6, 24], "bias_k": [0.3, 0.8], "mae_k": [0.9, 1.4], "n": [160, 140]},
    "curve_outlook": {"points": [["t", 33.2]]},
}

DIVERGENCE_SUMMARY: dict[str, Any] = {
    "minutes": 1440,
    "compared_minutes": 1402,
    "gap_minutes": 38,
    "coverage": 0.974,
    "mean_abs_k": 0.41,
    "max_abs_k": 3.0,
    "bias_k": -0.12,
    "hours_over": 1.5,
    "episodes": 2,
    "longest_episode_min": 55,
}

DIVERGENCE: dict[str, Any] = {
    "from": "2026-01-13T00:00:00Z",
    "to": "2026-01-14T00:00:00Z",
    "step": 60,
    "threshold_k": 1.0,
    "summary": DIVERGENCE_SUMMARY,
    "days": [{"date": "2026-01-13", "from": "a", "to": "b", **DIVERGENCE_SUMMARY}],
    "episodes_total": 30,
    "episodes": [
        {
            "start": f"2026-01-13T{i % 24:02d}:00:00Z",
            "end": "e",
            "minutes": 55,
            "max_abs_k": 3.0,
            "max_diff_k": -3.0,
            "ovenbird_c": 31,
            "pump_c": 34.0,
            "reason": "curve",
            "reason_at_max": "room_trim",
            "mode": "shadow",
            "writer": "other",
            "ended_by": "converged",
            "explained": None if i % 2 else {"note": "n", "by": "a", "at": "t", "start": "s"},
        }
        for i in range(30)
    ],
    "series": {"at": ["t"] * 1500, "ovenbird": [31] * 1500},
}
