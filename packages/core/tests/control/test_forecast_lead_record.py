from __future__ import annotations

import json
from dataclasses import replace

import pytest

from ovenbird_core.control import ForecastLeadConfig, Mode, OvenbirdConfig, OvenbirdController
from ovenbird_core.control.forecast import HOUR_S, ForecastHour, StoredForecast
from ovenbird_core.control.observe import control_inputs
from ovenbird_core.control.record import DecisionRecord
from ovenbird_core.control.synthetic import ROOM_SIGNAL, PlantView, synthetic_snapshot
from ovenbird_core.instant import Instant

T0 = 1_794_528_000.0
MIXED = OvenbirdConfig.preset("mixed")
ON = replace(MIXED, forecast_lead=ForecastLeadConfig(enabled=True))
FORECAST = StoredForecast(
    tuple(ForecastHour(T0 + h * HOUR_S, 2.0, 50.0) for h in range(-3, 10)), T0 - HOUR_S
)
KEYS = {
    "outside_effective_c",
    "outside_effective_source",
    "outside_effective_reason",
    "outside_effective_forecast_c",
    "outside_effective_hours",
    "outside_effective_sun_wm2",
    "outside_effective_bias_k",
}


def decide(
    config: OvenbirdConfig, forecast: StoredForecast | None, mode: Mode = Mode.AUTO
) -> DecisionRecord:
    """Return the first decision of a fresh controller at 4 °C outside."""
    now = Instant.from_unix(T0)
    snapshot = synthetic_snapshot(now, PlantView(outside=4.0, room=20.5))
    inputs = replace(
        control_inputs(snapshot, room_signal=ROOM_SIGNAL, mode=mode), forecast=forecast
    )
    controller = OvenbirdController(config)
    return controller.step(controller.initial_state(), inputs).decision


def test_off_by_default() -> None:
    """The forecast lead is off in every preset."""
    for emitter in ("mixed", "screed_floor", "radiators"):
        assert OvenbirdConfig.preset(emitter).forecast_lead.enabled is False


def test_disabled_records_are_identical_with_or_without_a_forecast() -> None:
    """Off, a forecast in the inputs changes no byte of the decision record."""
    plain = decide(MIXED, None).to_json_dict()
    given = decide(MIXED, FORECAST).to_json_dict()
    assert json.dumps(plain, sort_keys=True) == json.dumps(given, sort_keys=True)
    assert not KEYS & set(decide(MIXED, FORECAST).controller_state)


def test_enabled_records_the_effective_outside_without_a_term() -> None:
    """On, the record carries the blend and its source; terms and setpoint are unchanged."""
    off = decide(MIXED, FORECAST)
    on = decide(ON, FORECAST)
    state = on.controller_state
    assert set(state) >= KEYS
    assert state["outside_effective_source"] == "forecast"
    assert state["outside_effective_reason"] is None
    assert state["outside_effective_c"] == pytest.approx(0.3 * 4.0 + 0.7 * 2.0)
    assert state["outside_effective_forecast_c"] == pytest.approx(2.0)
    assert state["outside_effective_hours"] == 7
    assert state["outside_effective_sun_wm2"] == pytest.approx(50.0)
    assert on.terms == off.terms
    assert on.setpoint == off.setpoint
    assert on.intents == off.intents
    assert on.note == off.note
    assert {k: v for k, v in state.items() if k not in KEYS} == dict(off.controller_state)
    assert DecisionRecord.from_json_dict(on.to_json_dict()) == on


def test_enabled_without_a_forecast_records_the_fallback() -> None:
    """On without forecast hours the measured value is recorded with the reason."""
    state = decide(ON, None).controller_state
    assert state["outside_effective_source"] == "measured"
    assert state["outside_effective_reason"] == "no_forecast"
    assert state["outside_effective_c"] == pytest.approx(4.0)
    assert state["outside_effective_sun_wm2"] is None


def test_enabled_stale_forecast_records_the_fallback() -> None:
    """On with an old issue the measured value is recorded as stale."""
    stale = replace(FORECAST, issued_ts=T0 - 7 * HOUR_S)
    state = decide(ON, stale).controller_state
    assert state["outside_effective_reason"] == "forecast_stale"
    assert state["outside_effective_c"] == pytest.approx(4.0)


def test_enabled_in_shadow_and_off_records_it_too() -> None:
    """The entries are in every record, a refused tick's included."""
    for mode in (Mode.SHADOW, Mode.OFF):
        state = decide(ON, FORECAST, mode).controller_state
        assert state["outside_effective_source"] == "forecast"


@pytest.mark.parametrize(("max_bias_k", "reason"), [(3.0, "bias_large"), (5.0, None)])
def test_a_large_bias_is_recorded_with_its_fallback(max_bias_k: float, reason: str | None) -> None:
    """A forecast 4 K off the sensor falls back under the default limit; the bias is kept."""
    measured = tuple((T0 - h * HOUR_S, 6.0) for h in range(24))
    forecast = replace(FORECAST, measured_hours=measured)
    hours = tuple(ForecastHour(T0 + h * HOUR_S, 2.0, 50.0) for h in range(-26, 10))
    forecast = replace(forecast, hours=hours)
    lead = ForecastLeadConfig(enabled=True, max_bias_k=max_bias_k, max_disagreement_k=5.0)
    state = decide(replace(MIXED, forecast_lead=lead), forecast).controller_state
    assert state["outside_effective_reason"] == reason
    assert state["outside_effective_bias_k"] == pytest.approx(4.0)
    expected = "measured" if reason is not None else "forecast"
    assert state["outside_effective_source"] == expected


def test_max_bias_k_defaults_to_three_and_is_validated() -> None:
    """``max_bias_k`` defaults to 3 K and refuses values outside 0.5 to 10 K."""
    assert ForecastLeadConfig().max_bias_k == 3.0
    with pytest.raises(ValueError, match="max_bias_k"):
        ForecastLeadConfig(max_bias_k=0.1)
