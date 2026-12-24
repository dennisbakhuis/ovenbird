"""The house curve in the controller: off, advise and on, the integral, flow, target, replay."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any

import pytest

from ovenbird_core.control import (
    DecisionRecord,
    ForecastLeadConfig,
    HouseCurveConfig,
    HouseCurveMode,
    OvenbirdConfig,
    OvenbirdController,
    OvenbirdState,
    Override,
    OverrideKind,
    StoveConfig,
    StoveSource,
    carry_state,
    control_inputs,
    replay_inputs,
    state_from_flat,
)
from ovenbird_core.control.forecast import HOUR_S, ForecastHour, StoredForecast
from ovenbird_core.control.housecurve import effective_emitter, house_curve, room_pi
from ovenbird_core.control.record import StateValue
from ovenbird_core.control.synthetic import ROOM_SIGNAL, PlantView, synthetic_snapshot
from ovenbird_core.instant import Instant

START = datetime(2026, 11, 10, 0, 0, tzinfo=UTC)
TICK_S = 60.0
MIXED = replace(OvenbirdConfig.preset("mixed"), comfort_room_c=21.0)
APPROVED = HouseCurveConfig(
    mode=HouseCurveMode.ON,
    h_w_per_k=362.0,
    g_w=496.0,
    k_w_per_k=735.0,
    flow_lpm=24.3,
    c_full_k=0.55,
    c_cycle_k=2.6,
    candidate_id="c-1",
)
HOUSE_KEYS = ("house_curve_", "house_flow_", "house_target_")


def num(state: Mapping[str, StateValue], key: str) -> float:
    """Return the number a record kept under ``key``."""
    value = state[key]
    assert isinstance(value, int | float)
    return float(value)


def with_house(**changes: Any) -> OvenbirdConfig:
    """Return the mixed preset with the approved house curve changed by ``changes``."""
    return replace(MIXED, house_curve=replace(APPROVED, **changes))


def plant(index: int, flow: float | None = 20.0, room_k: float = 0.0) -> PlantView:
    """Return the synthetic plant at minute ``index`` (swinging outside, runs, defrosts)."""
    hour = index / 60.0
    running = (index // 50) % 3 != 2
    return PlantView(
        outside=float(round(3.0 + 4.0 * math.sin(hour / 4.0))),
        outlet=31.0 + 2.0 * math.sin(index / 7.0) if running else 27.0,
        inlet=27.0,
        compressor_hz=40 if running else 0,
        defrost=1 if index % 97 in (5, 6, 7) else 0,
        water_target=32,
        max_pump_duty=159,
        room=round(20.6 + room_k + 0.6 * math.sin(hour / 3.0), 1),
        flow=flow if running else None,
    )


def forecast_at(ts: float, offset_k: float = -1.0, age_h: float = 1.0) -> StoredForecast:
    """Return a forecast issued ``age_h`` before ``ts``: the plant's outside + ``offset_k``."""
    base = ts - ts % HOUR_S
    origin = START.timestamp()

    def outside(at: float) -> float:
        """Return the plant's outside swing at unix time ``at``."""
        return 3.0 + 4.0 * math.sin((at - origin) / HOUR_S / 4.0)

    hours = tuple(
        ForecastHour(
            base + h * HOUR_S,
            outside(base + h * HOUR_S) + offset_k,
            max(0.0, 300.0 * math.sin((base + h * HOUR_S - origin) / HOUR_S / 3.0)),
        )
        for h in range(-24, 12)
    )
    measured = tuple((base - h * HOUR_S, outside(base - h * HOUR_S)) for h in range(1, 24))
    return StoredForecast(hours, base - age_h * HOUR_S, measured)


def run(
    config: OvenbirdConfig,
    ticks: int,
    *,
    forecast: bool = False,
    offset_k: float = -1.0,
    age_h: float = 1.0,
    room_override: Override | None = None,
    **plant_args: Any,
) -> list[DecisionRecord]:
    """Run ``ticks`` minutes and return the records as stored (through JSON)."""
    controller = OvenbirdController(config)
    state = controller.initial_state()
    records: list[DecisionRecord] = []
    for index in range(ticks):
        now = Instant(1000.0 + index * TICK_S, START + timedelta(seconds=index * TICK_S))
        snapshot = synthetic_snapshot(now, plant(index, **plant_args))
        inputs = control_inputs(
            snapshot, room_signal=ROOM_SIGNAL, room_profile=config.room, room_override=room_override
        )
        if forecast:
            inputs = replace(inputs, forecast=forecast_at(now.wall.timestamp(), offset_k, age_h))
        result = controller.step(state, inputs)
        state = result.state
        text = json.dumps(result.decision.to_json_dict())
        records.append(DecisionRecord.from_json_dict(json.loads(text)))
    return records


def without_house(record: DecisionRecord) -> dict[str, Any]:
    """Return the record's JSON form without the house curve's entries, refs and notes."""
    data = record.to_json_dict()
    state = data["controller_state"]
    assert isinstance(state, dict)
    data["controller_state"] = {k: v for k, v in state.items() if not k.startswith(HOUSE_KEYS)}
    refs = data["inputs_used"]
    assert isinstance(refs, list)
    data["inputs_used"] = [
        r for r in refs if isinstance(r, dict) and r["signal"] != "main/Pump_Flow"
    ]
    terms = data["terms"]
    assert isinstance(terms, list)
    for term in terms:
        assert isinstance(term, dict)
        if term["name"] == "curve":
            term["note"] = ""
    return data


def test_off_with_parameters_records_byte_for_byte_as_without() -> None:
    """Mode off with approved parameters set changes no byte of any record."""
    plain = run(MIXED, 240)
    off = run(with_house(mode=HouseCurveMode.OFF), 240)
    assert [r.to_json_dict() for r in off] == [r.to_json_dict() for r in plain]
    assert not any(k.startswith(HOUSE_KEYS) for r in off for k in r.controller_state)


def test_advise_decides_byte_for_byte_as_off() -> None:
    """Advise records the house curve but every decision is the one off makes."""
    off = run(MIXED, 480, forecast=True)
    advise = run(with_house(mode=HouseCurveMode.ADVISE), 480, forecast=True)
    assert [without_house(r) for r in advise] == [without_house(r) for r in off]
    controlled = [r for r in advise if r.term("curve") is not None]
    assert controlled
    for record in controlled:
        state = record.controller_state
        assert state["house_curve_mode"] == "advise"
        assert state["house_curve_applied"] is False
        curve = record.term("curve")
        assert curve is not None
        assert "house curve would ask" in curve.note
        assert curve.value == pytest.approx(MIXED.base_water(num(state, "outside_filtered_c")))


def test_on_replaces_the_curve_term() -> None:
    """On, the curve term is the house curve; its note and the decision note say so."""
    records = run(with_house(), 120)
    last = records[-1]
    state = last.controller_state
    curve = last.term("curve")
    assert curve is not None
    assert state["house_curve_applied"] is True
    assert curve.value == pytest.approx(num(state, "house_curve_c"))
    assert curve.raw == pytest.approx(num(state, "house_curve_water_c"))
    assert curve.note.startswith("house curve ")
    assert "house curve's" in last.note
    params = APPROVED.params(num(state, "house_curve_flow_lpm"))
    assert params is not None
    expected = house_curve(
        params,
        num(state, "house_curve_target_c"),
        num(state, "house_curve_outside_c"),
        None,
        MIXED.base_water(num(state, "house_curve_outside_c")),
        max_deviation_k=3.0,
    )
    assert curve.value == pytest.approx(expected.value_c)
    assert state["house_curve_candidate_id"] == "c-1"
    assert abs(curve.value - num(state, "house_curve_configured_c")) <= 3.0 + 1e-9


def test_on_with_wrong_parameters_stays_within_the_deviation() -> None:
    """A far too high heat loss is held at the configured curve + max_deviation_k."""
    for record in run(with_house(h_w_per_k=1500.0), 120):
        state = record.controller_state
        curve = record.term("curve")
        if curve is None:
            continue
        assert state["house_curve_clamp"] == "deviation_high"
        assert curve.value == pytest.approx(num(state, "house_curve_configured_c") + 3.0)


def test_fallbacks_keep_the_configured_curve() -> None:
    """Without parameters, or with weather compensation off, the curve stays, with a reason."""
    cases = {
        "no_params": replace(MIXED, house_curve=HouseCurveConfig(mode=HouseCurveMode.ON)),
        "invalid_params": with_house(c_cycle_k=None),
        "fixed_water": replace(with_house(), weather_compensation=False),
    }
    for reason, config in cases.items():
        plain = run(replace(config, house_curve=HouseCurveConfig()), 60)
        records = run(config, 60)
        assert [r.setpoint for r in records] == [r.setpoint for r in plain]
        last = records[-1]
        assert last.controller_state["house_curve_fallback"] == reason
        curve = last.term("curve")
        assert curve is not None
        assert "house curve not used" in curve.note
        assert room_pi(config).integral_limit_k == config.feedback.integral_limit_k


def test_switching_on_clamps_the_integral_and_off_restores_the_limit() -> None:
    """Off → on clamps a carried -3 K to -1.5 K; on → off keeps it under the normal limit."""
    on = with_house()
    state = OvenbirdState(integral_k=-3.0, integral_at_life_k=2.5)
    carried = carry_state(state, MIXED, on)
    assert carried.integral_k == pytest.approx(-1.5)
    assert carried.integral_at_life_k == pytest.approx(1.5)
    back = carry_state(replace(carried, house_target_c=21.0, house_flow_lpm=20.0), on, MIXED)
    assert back.integral_k == pytest.approx(-1.5)
    assert back.house_target_c is None
    assert back.house_flow_lpm is None
    assert room_pi(MIXED).integral_limit_k == pytest.approx(3.0)


def test_the_integral_stays_within_the_house_limit() -> None:
    """A cold room winds the integrator up to the house curve's limit, not beyond."""
    records = run(with_house(), 36 * 60, room_k=-0.6)
    integrals = [num(r.controller_state, "integral_k") for r in records]
    assert max(integrals) <= 1.5 + 1e-9
    assert max(integrals) == pytest.approx(1.5)


def test_live_flow_sets_the_emitter() -> None:
    """The filtered live flow drives K_s; a flow 30 % low lowers K_s and raises the water."""
    normal = run(with_house(), 600, flow=24.3)
    low = run(with_house(), 600, flow=24.3 * 0.7)
    a, b = normal[-1].controller_state, low[-1].controller_state
    assert a["house_curve_flow_source"] == "live"
    assert a["house_curve_flow_lpm"] == pytest.approx(24.3)
    assert b["house_curve_flow_lpm"] == pytest.approx(24.3 * 0.7, rel=1e-3)
    assert b["house_curve_k_s_w_per_k"] == pytest.approx(
        effective_emitter(735.0, 24.3 * 0.7), rel=1e-3
    )
    assert num(b, "house_curve_water_c") > num(a, "house_curve_water_c")
    unseen = run(with_house(), 30, flow=None)[-1].controller_state
    assert unseen["house_curve_flow_source"] == "reference"
    assert unseen["house_curve_flow_lpm"] == pytest.approx(24.3)


def test_a_target_step_reaches_the_house_curve_at_its_rate() -> None:
    """A +2 K manual room target moves the house curve's target by at most 1 K/h."""
    until = START + timedelta(days=2)
    boost = Override(OverrideKind.ROOM_TARGET, 2.0, Instant(10**9, until), "test")
    records = run(with_house(), 181, room_override=boost)
    targets = [
        (
            num(r.controller_state, "house_curve_target_c"),
            num(r.controller_state, "house_curve_room_target_c"),
        )
        for r in records
        if "house_curve_target_c" in r.controller_state
    ]
    assert targets[0] == (23.0, 23.0)
    stepped = run(with_house(), 1)[-1].controller_state
    assert stepped["house_curve_target_c"] == 21.0
    for (before, _), (after, _) in pairwise(targets):
        assert abs(after - before) <= 1.0 / 60.0 + 1e-9


def test_a_target_step_is_rate_limited_after_a_settled_start() -> None:
    """The step arrives over two hours: half after one hour, all after two."""
    config = with_house()
    controller = OvenbirdController(config)
    state = controller.initial_state()
    seen: list[tuple[float, float]] = []
    until = Instant(10**9, START + timedelta(days=2))
    for index in range(200):
        now = Instant(1000.0 + index * TICK_S, START + timedelta(seconds=index * TICK_S))
        override = Override(OverrideKind.ROOM_TARGET, 2.0, until, "t") if index >= 60 else None
        inputs = control_inputs(
            synthetic_snapshot(now, plant(index)),
            room_signal=ROOM_SIGNAL,
            room_profile=config.room,
            room_override=override,
        )
        result = controller.step(state, inputs)
        state = result.state
        flat = result.decision.controller_state
        if "house_curve_target_c" in flat:
            seen.append((index, num(flat, "house_curve_target_c")))
    by_index = dict(seen)
    assert by_index[59] == pytest.approx(21.0)
    assert by_index[119] == pytest.approx(22.0)
    assert by_index[179] == pytest.approx(23.0)
    assert by_index[199] == pytest.approx(23.0)


def replay(config: OvenbirdConfig, records: list[DecisionRecord]) -> list[DecisionRecord]:
    """Replay ``records`` (no forecast feed) through a fresh controller on ``config``."""
    controller = OvenbirdController(config)
    state = controller.initial_state()
    out: list[DecisionRecord] = []
    for record in records:
        inputs = replay_inputs(record, room_signal=ROOM_SIGNAL, room_profile=config.room)
        assert inputs.plan is None
        result = controller.step(state, inputs)
        state = result.state
        out.append(
            DecisionRecord.from_json_dict(json.loads(json.dumps(result.decision.to_json_dict())))
        )
    return out


@pytest.mark.parametrize("mode", [HouseCurveMode.ON, HouseCurveMode.ADVISE])
def test_replay_reproduces_the_term_without_the_forecast_feed(mode: HouseCurveMode) -> None:
    """With the forecast lead on, a replay from the records alone reproduces every record."""
    config = replace(with_house(mode=mode), forecast_lead=ForecastLeadConfig(enabled=True))
    records = run(config, 480, forecast=True)
    sources = {r.controller_state.get("house_curve_outside_source") for r in records}
    assert "forecast" in sources
    replayed = replay(config, records)
    assert [r.to_json_dict() for r in replayed] == [r.to_json_dict() for r in records]


def test_state_round_trips_with_the_house_fields() -> None:
    """The house curve's flow and target survive the flat form."""
    state = OvenbirdState(
        house_flow_lpm=18.0, house_flow_at=5.0, house_target_c=21.5, house_target_at=6.0
    )
    assert state_from_flat(state.as_flat()) == state
    assert "house_flow_lpm" not in OvenbirdState().as_flat()


LEAD = ForecastLeadConfig(enabled=True)


def test_a_stale_forecast_falls_back_to_the_measured_outside() -> None:
    """A forecast older than its limit: the house curve uses the filtered outside, and says so."""
    config = replace(with_house(), forecast_lead=LEAD)
    records = run(config, 120, forecast=True, age_h=LEAD.max_age_s / HOUR_S + 2.0)
    for record in records:
        state = record.controller_state
        if "house_curve_outside_source" not in state:
            continue
        assert state["house_curve_outside_source"] == "measured"
        assert state["outside_effective_reason"] == "forecast_stale"
        assert num(state, "house_curve_outside_c") == pytest.approx(
            num(state, "outside_filtered_c")
        )
    assert [r.to_json_dict() for r in replay(config, records)] == [
        r.to_json_dict() for r in records
    ]


@pytest.mark.parametrize("offset_k", [-4.0, 4.0])
def test_a_biased_forecast_stays_within_the_deviation(offset_k: float) -> None:
    """A forecast 4 K off: bias correction or fallback holds T_eff, the clamp the curve."""
    config = replace(with_house(), forecast_lead=LEAD)
    records = run(config, 480, forecast=True, offset_k=offset_k)
    applied = [r for r in records if r.controller_state.get("house_curve_applied")]
    assert applied
    for record in applied:
        state = record.controller_state
        assert abs(num(state, "house_curve_outside_c") - num(state, "outside_filtered_c")) < 4.0
        assert abs(num(state, "house_curve_c") - num(state, "house_curve_configured_c")) <= 3.0
    assert [r.to_json_dict() for r in replay(config, records)] == [
        r.to_json_dict() for r in records
    ]


def test_the_house_target_snaps_when_the_room_value_comes_and_goes() -> None:
    """Losing the room value drops the +2 K target offset to the slope at once, not ramped."""
    config = with_house()
    controller = OvenbirdController(config)
    state = controller.initial_state()
    until = Instant(10**9, START + timedelta(days=2))
    seen: dict[int, tuple[float, float]] = {}
    for index in range(130):
        now = Instant(1000.0 + index * TICK_S, START + timedelta(seconds=index * TICK_S))
        view = plant(index)
        if 60 <= index < 100:
            view = replace(view, room=None)
        inputs = control_inputs(
            synthetic_snapshot(now, view),
            room_signal=ROOM_SIGNAL,
            room_profile=config.room,
            room_override=Override(OverrideKind.ROOM_TARGET, 2.0, until, "t"),
        )
        result = controller.step(state, inputs)
        state = result.state
        flat = result.decision.controller_state
        if "house_curve_target_c" in flat:
            seen[index] = (
                num(flat, "house_curve_target_c"),
                num(flat, "house_curve_room_target_c"),
            )
    lost = next(i for i in range(60, 100) if seen[i][1] == pytest.approx(21.0))
    assert seen[lost - 1][0] == pytest.approx(23.0)
    assert seen[lost][0] == pytest.approx(21.0)
    back = next(i for i in range(100, 130) if seen[i][1] == pytest.approx(23.0))
    assert seen[back][0] == pytest.approx(23.0)


def test_a_config_change_clamps_the_stove_integral_to_the_house_limit() -> None:
    """The integral a stove episode holds is clamped like the integral while the limit applies."""
    plain = replace(MIXED, stove=StoveConfig())
    house = replace(with_house(), stove=StoveConfig())
    state = OvenbirdState(
        integral_k=-3.0, stove_integral_k=-2.8, stove_source=StoveSource.AUTO, stove_since=1.0
    )
    assert carry_state(state, plain, house).stove_integral_k == pytest.approx(-1.5)
    assert carry_state(state, plain, plain).stove_integral_k == pytest.approx(-2.8)
    assert carry_state(OvenbirdState(), plain, house).stove_integral_k is None


def test_with_the_lead_on_the_term_stays_near_both_configured_curves() -> None:
    """A too-high heat loss with a forecast 4 K colder: within 3 K of both configured curves."""
    config = replace(with_house(h_w_per_k=1500.0), forecast_lead=LEAD)
    records = run(config, 480, forecast=True, offset_k=-4.0)
    applied = [r for r in records if r.controller_state.get("house_curve_applied")]
    assert applied
    bases = set()
    for record in applied:
        state = record.controller_state
        value = num(state, "house_curve_c")
        for outside in ("house_curve_outside_c", "outside_filtered_c"):
            assert abs(value - MIXED.base_water(num(state, outside))) <= 3.0 + 1e-9
        assert state["house_curve_clamp"] == "deviation_high"
        assert num(state, "house_curve_configured_measured_c") == pytest.approx(
            MIXED.base_water(num(state, "outside_filtered_c"))
        )
        bases.add(state["house_curve_clamp_basis"])
    assert bases <= {"effective", "measured"}
    assert [r.to_json_dict() for r in replay(config, records)] == [
        r.to_json_dict() for r in records
    ]
