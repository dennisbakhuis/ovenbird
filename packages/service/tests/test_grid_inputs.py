"""Grid and solar inputs: settings, unit conversion, history samples, candidates."""

from __future__ import annotations

import time
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from ovenbird.config import Settings
from ovenbird.ha import SUBSCRIBE_ID, EntityState, HaInput
from ovenbird.history.database import Sample, TextSample
from ovenbird.runtime import Runtime
from ovenbird.signals import signal_candidates
from ovenbird_core import GridPower, HeishaMonParser, InputRouter, MqttMessage, Reading

HA: dict[str, Any] = {"ha_url": "http://ha.local:8123", "ha_token": "token"}
NET = "sensor.p1_power"
IMPORT_1 = "sensor.p1_import_t1"
IMPORT_2 = "sensor.p1_import_t2"
PV = "sensor.pv_power"


class Sink:
    """History stand-in that keeps the offered samples."""

    def __init__(self) -> None:
        """Start empty."""
        self.samples: list[Sample] = []

    def offer(self, sample: Sample | TextSample) -> None:
        """Keep a numeric sample; text samples are not used here."""
        if isinstance(sample, Sample):
            self.samples.append(sample)

    def healthy(self) -> bool:
        """Report a healthy writer."""
        return True

    def starting(self) -> bool:
        """Report a started writer."""
        return False


def feed(client: HaInput, entity_id: str, state: str, unit: str) -> None:
    """Hand an entity state with its unit to the client as a subscription event."""
    now = time.time()
    data = {"s": state, "a": {"unit_of_measurement": unit}, "lc": now, "lu": now, "lr": now}
    client.handle({"id": SUBSCRIBE_ID, "type": "event", "event": {"a": {entity_id: data}}})


def test_defaults_leave_everything_unset() -> None:
    """A new install reads nothing extra."""
    settings = Settings(**HA)
    assert settings.grid_import_energy_signals == ()
    assert settings.grid_net_power_signal is None
    assert settings.grid_net_positive == "import"
    assert settings.pv_power_signal is None
    assert settings.ha_subscriptions == ()
    assert settings.grid_power().inputs == ()


def test_signals_are_subscribed_and_classified() -> None:
    """Configured grid and solar entities are subscribed and read as power or energy."""
    settings = Settings(
        **HA,
        grid_import_energy_signals=(f"ha/{IMPORT_1}", f"ha/{IMPORT_2}"),
        grid_net_power_signal=f"ha/{NET}",
        pv_power_signal=f"ha/{PV}",
    )
    assert settings.grid_import_energy_signals == (f"ha/{IMPORT_1}", f"ha/{IMPORT_2}")
    assert set(settings.ha_subscriptions) == {IMPORT_1, IMPORT_2, NET, PV}
    assert settings.ha_power_signals == {f"ha/{NET}", f"ha/{PV}"}
    assert settings.ha_energy_signals == {f"ha/{IMPORT_1}", f"ha/{IMPORT_2}"}


@pytest.mark.parametrize(
    ("values", "code"),
    [
        (
            {"grid_net_power_signal": "ha/sensor.a", "grid_import_power_signal": "ha/sensor.b"},
            "grid_power_ambiguous",
        ),
        ({"grid_import_power_signal": "ha/sensor.a"}, "grid_power_incomplete"),
        ({"pv_power_signal": "mqtt/nothing"}, "signal_unknown"),
    ],
)
def test_inconsistent_grid_settings_are_refused(values: dict[str, Any], code: str) -> None:
    """The pair rule, the net rule and unknown signals are reported by code."""
    with pytest.raises(ValidationError) as error:
        Settings(**HA, **values)
    issues = error.value.errors()[0]["ctx"]["issues"]
    assert [issue["code"] for issue in issues] == [code]


def test_unit_conversion_and_history() -> None:
    """kW becomes W, Wh becomes kWh, and both land in history like other HA signals."""
    settings = Settings(
        **HA,
        grid_import_energy_signals=(f"ha/{IMPORT_1}",),
        grid_net_power_signal=f"ha/{NET}",
    )
    sink = Sink()
    runtime = Runtime(ha_enabled=True, history=sink)
    runtime.grid = settings.grid_power()
    client = HaInput(
        "http://ha",
        SecretStr("t"),
        settings.ha_subscriptions,
        runtime,
        power=settings.ha_power_signals,
        energy=settings.ha_energy_signals,
    )
    client.open_session()
    feed(client, NET, "-1.5", "kW")
    feed(client, IMPORT_1, "4200", "Wh")
    stored = {sample.signal: sample for sample in sink.samples}
    assert stored[f"ha/{NET}"].value == pytest.approx(-1500.0)
    assert stored[f"ha/{NET}"].unit == "W"
    assert stored[f"ha/{IMPORT_1}"].value == pytest.approx(4.2)
    assert stored[f"ha/{IMPORT_1}"].unit == "kWh"
    surplus = stored["derived/grid_surplus_w"]
    assert surplus.value == pytest.approx(1500.0)
    assert surplus.unit == "W"


def test_surplus_sample_is_a_gap_without_input() -> None:
    """A pair with one input missing stores a gap, not a number."""
    sink = Sink()
    runtime = Runtime(ha_enabled=True, history=sink)
    runtime.grid = GridPower(import_power=f"ha/{NET}", export_power="ha/sensor.export")
    client = HaInput("http://ha", SecretStr("t"), (NET,), runtime)
    client.open_session()
    feed(client, NET, "200", "W")
    surplus = [s for s in sink.samples if s.signal == "derived/grid_surplus_w"]
    assert [s.value for s in surplus] == [None]


def test_candidates_offer_power_and_energy_sensors() -> None:
    """Power and energy sensors appear in their own candidate lists."""

    class FakeHa:
        """Entity index without devices."""

        def __init__(self, index: dict[str, EntityState]) -> None:
            """Keep the index."""
            self.index = index
            self.temperature_unit = "°C"

        def area_of(self, entity_id: str) -> str | None:
            """No area."""
            return None

        def device_of(self, entity_id: str) -> str | None:
            """No device."""
            return None

    index = {
        NET: EntityState("350", {"unit_of_measurement": "W"}),
        PV: EntityState("1.2", {"unit_of_measurement": "kW"}),
        IMPORT_1: EntityState("100", {"unit_of_measurement": "kWh", "device_class": "energy"}),
        "sensor.temp": EntityState("20", {"unit_of_measurement": "°C"}),
    }
    runtime = Runtime(ha_enabled=True)
    body = signal_candidates(Settings(**HA), runtime, FakeHa(index))  # type: ignore[arg-type]
    assert {c["signal"] for c in body["power"]} == {f"ha/{NET}", f"ha/{PV}"}
    assert {c["signal"] for c in body["energy"]} == {f"ha/{IMPORT_1}"}


P1_TOPIC = "p1/power"
P1_SIGNAL = "p1_power"
METER_TOPIC = "p1/energy"
METER_SIGNAL = "p1_energy"


def mqtt_grid(power_unit: str | None, energy_unit: str | None) -> dict[str, Any]:
    """Return settings values reading the grid power and energy from plain MQTT topics."""
    return {
        "mqtt_inputs": [
            {"topic": P1_TOPIC, "signal": P1_SIGNAL, "unit": power_unit},
            {"topic": METER_TOPIC, "signal": METER_SIGNAL, "unit": energy_unit},
        ],
        "grid_net_power_signal": P1_SIGNAL,
        "grid_import_energy_signals": (METER_SIGNAL,),
    }


def test_plain_mqtt_grid_inputs_are_converted() -> None:
    """A plain MQTT grid input in kW or MWh is read as W or kWh, as an HA one is."""
    settings = Settings(**mqtt_grid("kW", "MWh"))
    specs = settings.mqtt_signals()
    assert specs[P1_TOPIC].quantity == "power"
    assert specs[METER_TOPIC].quantity == "energy"
    assert settings.power_signals == {P1_SIGNAL}
    assert settings.energy_signals == {METER_SIGNAL}
    assert settings.ha_power_signals == frozenset()
    router = InputRouter(HeishaMonParser(), specs)
    power = router.route(MqttMessage(P1_TOPIC, "1.5", False, Runtime().clock()))
    energy = router.route(MqttMessage(METER_TOPIC, "0.25", False, Runtime().clock()))
    assert isinstance(power, Reading)
    assert isinstance(energy, Reading)
    assert (power.value, power.unit, power.source_unit) == (1500.0, "W", "kW")
    assert (energy.value, energy.unit, energy.source_unit) == (250.0, "kWh", "MWh")


@pytest.mark.parametrize(("power_unit", "energy_unit"), [("kVA", "kWh"), ("W", None)])
def test_plain_mqtt_grid_input_needs_a_fitting_unit(
    power_unit: str | None, energy_unit: str | None
) -> None:
    """A plain MQTT grid input without a power or energy unit is refused when saved."""
    with pytest.raises(ValidationError) as error:
        Settings(**mqtt_grid(power_unit, energy_unit))
    issues = error.value.errors()[0]["ctx"]["issues"]
    assert [issue["code"] for issue in issues] == ["grid_unit"]


def test_ha_grid_input_in_an_odd_unit_is_refused_not_stored() -> None:
    """An HA grid power in a unit that is no power unit is refused: no number reaches history."""
    settings = Settings(**HA, grid_net_power_signal=f"ha/{NET}")
    sink = Sink()
    runtime = Runtime(ha_enabled=True, history=sink)
    runtime.grid = settings.grid_power()
    client = HaInput(
        "http://ha",
        SecretStr("t"),
        settings.ha_subscriptions,
        runtime,
        power=settings.ha_power_signals,
        energy=settings.ha_energy_signals,
    )
    client.open_session()
    feed(client, NET, "1.5", "kVA")
    assert [s.value for s in sink.samples if s.signal == f"ha/{NET}"] in ([], [None])
    view = runtime.snapshot()["signals"].get(f"ha/{NET}")
    assert view is None or view["value"] is None or view["reason"] is not None
