"""The fitted private plant against the live house (local only: needs the private captures).

The calibration extract (``calibration/live-december.npz`` next to the captures) holds the
live 1 min history of the calibration window on one grid: the true outside temperature,
the room, the compressor state, the heat and the applied setpoint, plus the window's
times (``sim_from``, ``eval_from``, ``eval_to``). ``calibration/config.json`` is the live
``GET /api/v1/config`` document of that window. The live controller runs on the fitted
plant with the recorded days' residual heat replayed, and the comparison window must
match the live figures: daily heat within 10 %, starts within 20 % and the time outside
+/-0.3 K within a factor 1.5.
"""

import json
import math
import os
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from ovenbird_core.control import OvenbirdConfig, OvenbirdController
from ovenbird_sim.evaluate.closedloop import LoopOptions, Weather, simulate
from ovenbird_sim.evaluate.sensors import HumidityModel, RoomSensorModel, SensorModel
from ovenbird_sim.identify.calibrate import residual_heat
from ovenbird_sim.model.io import load
from ovenbird_sim.model.plant import PlantParams, initial_state

CAPTURES = Path(
    os.environ.get("CAPTURES_DIR") or Path(__file__).resolve().parents[3] / "capture" / "captures"
)
EXTRACT = CAPTURES / "calibration" / "live-december.npz"
CONFIG = CAPTURES / "calibration" / "config.json"
PLANT = CAPTURES / "models" / "plant_params.json"
SEEDS = (7, 11, 23)
BAND_K = 0.3
DAY_TICKS = 1440

pytestmark = pytest.mark.skipif(
    not (EXTRACT.is_file() and CONFIG.is_file() and PLANT.is_file()),
    reason="private calibration extract, live configuration or fitted plant not present",
)


def _controller_config(doc: dict[str, Any]) -> OvenbirdConfig:
    """Return the controller configuration of a stored ``GET config`` document."""
    settings = pytest.importorskip("ovenbird.config")
    values = {
        name: field["value"]
        for name, field in doc["fields"].items()
        if name.startswith("control_")
        and field["source"] in ("store", "env")
        and name != "control_mode"
    }
    built = settings.Settings(
        _env_file=None, ha_url="http://localhost:8123", ha_token="placeholder", **values
    )
    config: OvenbirdConfig = built.controller_config()
    return config


def _figures(
    t: np.ndarray, room: np.ndarray, running: np.ndarray, heat: np.ndarray, comfort: float
) -> dict[str, float]:
    """Return daily heat (kWh), starts per day and the share outside the band (%)."""
    days = t.size / DAY_TICKS
    on = running > 0
    starts = int((on[1:] & ~on[:-1]).sum())
    return {
        "heat_kwh_d": float(heat.sum()) / 60e3 / days,
        "starts_d": starts / days,
        "outside_pct": 100.0 * float(np.mean(np.abs(room - comfort) > BAND_K)),
    }


def _sim(
    seed: int, ex: dict[str, np.ndarray], plant: PlantParams, doc: dict[str, Any]
) -> dict[str, float]:
    """Return the figures of one closed-loop run over the comparison window."""
    cfg = _controller_config(doc)
    signal = doc["fields"]["control_room_signal"]["value"]
    t = ex["t"]
    i0 = int(np.searchsorted(t, float(ex["sim_from"])))
    residual = residual_heat(
        plant, ex["room_c"], ex["heat_w"], ex["outside_c"], ex["ghi_w_m2"], ex["local_hour"]
    )
    window = slice(i0, t.size)
    weather = Weather(
        float(t[i0]),
        60.0,
        ex["outside_c"][window],
        ex["ghi_w_m2"][window],
        ex["local_hour"][window],
        ex["rh_pct"][window],
    )
    profile = replace(cfg.room, liveness=cfg.room.liveness[:1])
    room_model = RoomSensorModel(
        step_k=0.05,
        grid_offset_k=0.01,
        noise_k=0.01,
        confirm_s=math.inf,
        hysteresis_k=0.02,
        profile=profile,
        humidity=HumidityModel(),
    )
    options = LoopOptions(
        initial_setpoint=int(ex["setpoint"][i0]),
        room_signal=signal,
        sensors=SensorModel(outside_noise_k=0.3, seed=seed, room=room_model),
        residual_heat_w=residual[window],
    )
    b = plant.building
    room0 = float(ex["room_c"][i0])
    load_w = b.h_air_out * (room0 - float(ex["outside_c"][i0])) - b.q_int_w
    t_mass = room0 + load_w / b.h_mass_air
    start = initial_state(plant, room0, t_mass=t_mass, t_water=t_mass + load_w / b.h_water_mass)
    trace = simulate(OvenbirdController(cfg), plant, weather, start, options)
    k = (trace.t >= float(ex["eval_from"])) & (trace.t < float(ex["eval_to"]))
    return _figures(
        trace.t[k], trace.room_c[k], trace.running[k], trace.heat_w[k], cfg.comfort_room_c
    )


def test_fitted_plant_matches_the_live_house() -> None:
    """Heat, starts and comfort of the fitted plant under the live controller match live."""
    ex = dict(np.load(EXTRACT))
    doc = json.loads(CONFIG.read_text())
    plant = load(PLANT)
    comfort = _controller_config(doc).comfort_room_c
    k = (ex["t"] >= float(ex["eval_from"])) & (ex["t"] < float(ex["eval_to"]))
    live = _figures(ex["t"][k], ex["room_c"][k], ex["running"][k], ex["heat_w"][k], comfort)
    runs = [_sim(seed, ex, plant, doc) for seed in SEEDS]
    sim = {name: float(np.mean([r[name] for r in runs])) for name in live}
    assert sim["heat_kwh_d"] == pytest.approx(live["heat_kwh_d"], rel=0.10)
    assert sim["starts_d"] == pytest.approx(live["starts_d"], rel=0.20)
    assert live["outside_pct"] / 1.5 <= sim["outside_pct"] <= live["outside_pct"] * 1.5
