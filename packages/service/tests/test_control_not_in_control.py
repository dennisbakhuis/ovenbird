"""The room PI's integrator while ovenbird does not control: pause, restart and the setting."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from ovenbird.config import Settings
from ovenbird.configstore import Actor
from ovenbird.configstore.fields import FIELDS
from ovenbird.control.adapter import FOREIGN_WRITER_HOLD, CommandAdapter
from ovenbird.control.persist import decode_state, encode_state
from ovenbird.control.settings import controller_config
from ovenbird.mqtt import MqttIngest
from ovenbird.service import Service, build_service
from ovenbird.testing import FakeClock, pump_messages
from ovenbird_core import Instant
from ovenbird_core.control import ControlGap, Mode, OvenbirdController, OvenbirdState
from ovenbird_core.control.synthetic import PlantView, synthetic_inputs

PUBLISH: dict[str, Any] = {
    "control_mode": "auto",
    "allow_commands": True,
    "mqtt_host": "mosquitto",
    "command_brokers": ("mosquitto",),
    "simulation": False,
}
ADMIN = Actor("admin from 127.0.0.1", "127.0.0.1")
HOUR = 3600.0
T0 = datetime(2026, 12, 23, 17, tzinfo=UTC).timestamp()


class Rig:
    """A publishing service on a fake clock that ticks on simulated pump messages."""

    def __init__(self, service: Service, clock: FakeClock) -> None:
        """Attach the fake clock and an MQTT ingest to the service."""
        self.service = service
        self.clock = clock
        service.runtime.clock = clock
        self.ingest = MqttIngest(service.settings, service.runtime)

    @property
    def config(self) -> Any:
        """Return the service's configuration manager."""
        assert self.service.config is not None
        return self.service.config

    def tick(self, seconds: float = 60.0) -> dict[str, Any]:
        """Advance the clock, feed the pump and return the tick's decision record."""
        self.clock.advance(seconds)
        for message in pump_messages():
            self.ingest.ingest(message)
        return dict(json.loads(self.service.control.tick().record))


def rig(make_settings: Callable[..., Settings], **overrides: Any) -> Rig:
    """Build a publishing service with a wound integrator (-3 K)."""
    clock = FakeClock()
    service = build_service(make_settings(**{**PUBLISH, **overrides}))
    service.config.clock = clock  # type: ignore[union-attr]
    loop = service.control
    loop.state = replace(loop.state, integral_k=-3.0)
    return Rig(service, clock)


def test_a_pause_reaches_the_controller_as_paused(make_settings: Callable[..., Settings]) -> None:
    """A paused auto installation ticks as shadow with the integrator held and the gap marked."""
    run = rig(make_settings)
    run.config.pause(ADMIN, "checking")
    record = run.tick()
    assert record["mode"] == "shadow"
    assert record["controller_state"]["control_gap"] == "paused"
    assert record["controller_state"]["uncontrolled_resets"] is False
    assert run.service.control.state.integral_k == -3.0


def test_a_short_pause_resumes_with_the_held_integral(
    make_settings: Callable[..., Settings],
) -> None:
    """An hour's pause keeps the integrator at go-live."""
    run = rig(make_settings)
    run.config.pause(ADMIN, "checking")
    run.tick()
    run.tick(HOUR)
    run.config.resume(ADMIN)
    record = run.tick()
    assert record["mode"] == "auto"
    assert "integral_reset_k" not in record["controller_state"]
    assert run.service.control.state.integral_k == -3.0
    assert run.service.control.state.uncontrolled_since is None


def test_a_long_pause_resets_the_integral_at_go_live(
    make_settings: Callable[..., Settings],
) -> None:
    """A pause of 7 h resumes with the integrator at 0 and the record says what it was."""
    run = rig(make_settings)
    run.config.pause(ADMIN, "checking")
    run.tick()
    run.tick(7 * HOUR)
    run.config.resume(ADMIN)
    record = run.tick()
    assert record["controller_state"]["integral_reset_k"] == -3.0
    assert "integral reset at go-live, was -3.0 K" in record["note"]
    assert run.service.control.state.integral_k == 0.0


def test_the_reset_time_is_a_setting(make_settings: Callable[..., Settings]) -> None:
    """``control_feedback_go_live_reset_after_s`` 0 keeps the integrator after a long pause."""
    run = rig(make_settings, control_feedback_go_live_reset_after_s=0.0)
    run.config.pause(ADMIN, "checking")
    run.tick()
    run.tick(7 * HOUR)
    run.config.resume(ADMIN)
    run.tick()
    assert run.service.control.state.integral_k == -3.0


def adapter_of(run: Rig) -> CommandAdapter:
    """Return the rig's command adapter."""
    adapter = run.service.control.adapter
    assert adapter is not None
    return adapter


def test_auto_without_an_adapter_holds_the_integral(
    make_settings: Callable[..., Settings],
) -> None:
    """Configured auto without permission to publish: nothing reaches the pump, the I holds."""
    run = rig(make_settings, allow_commands=False)
    assert run.service.control.adapter is None
    for _ in range(30):
        record = run.tick()
    assert record["mode"] == "auto"
    assert record["controller_state"]["control_gap"] == "no_adapter"
    assert run.service.control.state.integral_k == -3.0
    assert run.service.control.state.uncontrolled_since is not None


@pytest.mark.parametrize(
    ("reason", "gap"), [(FOREIGN_WRITER_HOLD, "foreign_writer"), ("verification failed", "hold")]
)
def test_an_adapter_hold_holds_the_integral(
    make_settings: Callable[..., Settings], reason: str, gap: str
) -> None:
    """While the adapter holds, the auto decision records the gap and the I does not move."""
    run = rig(make_settings)
    run.tick()
    adapter_of(run)._start_hold(run.clock(), reason)
    for _ in range(30):
        record = run.tick()
    assert record["mode"] == "auto"
    assert record["controller_state"]["control_gap"] == gap
    assert "not_in_control" in record["controller_state"]["frozen_by"]
    assert run.service.control.state.integral_k == -3.0


@pytest.mark.parametrize(
    ("reason", "reset"), [(FOREIGN_WRITER_HOLD, True), ("verification failed", False)]
)
def test_only_a_long_foreign_writer_hold_resets(
    make_settings: Callable[..., Settings], reason: str, reset: bool
) -> None:
    """A 7 h hold: after a foreign writer the go-live starts at 0, after a failed check not."""
    run = rig(make_settings)
    run.tick()
    adapter = adapter_of(run)
    adapter._start_hold(run.clock(), reason)
    run.tick()
    run.tick(7 * HOUR)
    adapter.release_hold(run.clock(), "admin")
    record = run.tick()
    assert "control_gap" not in record["controller_state"]
    assert ("integral_reset_k" in record["controller_state"]) is reset
    assert (run.service.control.state.integral_k == 0.0) is reset


def test_a_spent_budget_holds_the_integral_and_never_resets(
    make_settings: Callable[..., Settings],
) -> None:
    """The daily write budget used up: the I holds, and the next day resumes with it."""
    run = rig(make_settings)
    run.tick()
    adapter = adapter_of(run)
    adapter._day = run.clock().wall.date()
    adapter._sent_today = adapter.config.daily_budget
    record = run.tick()
    assert record["controller_state"]["control_gap"] == "budget"
    record = run.tick(7 * HOUR)
    assert record["controller_state"]["control_gap"] == "budget"
    assert run.service.control.state.uncontrolled_since is None
    adapter._sent_today = 0
    record = run.tick()
    assert "control_gap" not in record["controller_state"]
    assert "integral_reset_k" not in record["controller_state"]
    assert run.service.control.state.integral_k == -3.0


def test_configured_shadow_is_not_paused(make_settings: Callable[..., Settings]) -> None:
    """A configured shadow installation ticks unpaused: its go-live always resets."""
    run = rig(make_settings, control_mode="shadow", allow_commands=False)
    record = run.tick()
    assert record["controller_state"]["control_gap"] == "shadow"
    assert record["controller_state"]["uncontrolled_resets"] is True


def test_a_restart_in_shadow_keeps_the_gap_and_counts_the_downtime() -> None:
    """The saved gap survives a restart (its age includes the downtime) and still resets."""
    controller = OvenbirdController()
    saved = Instant(1_000.0, datetime.fromtimestamp(T0, UTC))
    shadow = controller.step(
        replace(OvenbirdState(), integral_k=-3.0),
        replace(
            synthetic_inputs(saved, PlantView(room=21.5), mode=Mode.SHADOW),
            uncontrolled_reason=ControlGap.PAUSED,
        ),
    ).state
    assert shadow.uncontrolled_since == 1_000.0
    text = encode_state(shadow, saved)
    assert json.loads(text)["state"]["uncontrolled_since"] == 0.0
    later = Instant(50.0, datetime.fromtimestamp(T0 + 600.0, UTC))
    restored, why = decode_state(text, later, 900.0)
    assert restored is not None, why
    assert restored.uncontrolled_since == pytest.approx(50.0 - 600.0)
    assert restored.integral_k == -3.0
    assert not restored.uncontrolled_resets


def test_a_restart_from_configured_shadow_into_auto_resets() -> None:
    """Shadow, a restart into auto ten minutes later: the first auto tick starts from 0."""
    controller = OvenbirdController()
    saved = Instant(1_000.0, datetime.fromtimestamp(T0, UTC))
    shadow = controller.step(
        replace(OvenbirdState(), integral_k=-3.0),
        synthetic_inputs(saved, PlantView(room=21.5), mode=Mode.SHADOW),
    ).state
    later = Instant(50.0, datetime.fromtimestamp(T0 + 600.0, UTC))
    restored, _ = decode_state(encode_state(shadow, saved), later, 900.0)
    assert restored is not None
    assert restored.uncontrolled_resets
    result = controller.step(restored, synthetic_inputs(later, PlantView(room=21.0)))
    assert result.state.integral_k == 0.0
    assert result.decision.controller_state["integral_reset_k"] == -3.0


def test_a_state_without_a_gap_stores_no_gap_fields() -> None:
    """A controlled state is stored exactly as before (the gap fields left out)."""
    now = Instant(1_000.0, datetime.fromtimestamp(T0, UTC))
    stored = json.loads(encode_state(OvenbirdState(integral_k=1.0), now))["state"]
    assert "uncontrolled_since" not in stored
    assert "uncontrolled_resets" not in stored


def test_the_setting_reaches_the_controller_and_the_ui(
    make_settings: Callable[..., Settings],
) -> None:
    """The setting defaults to 6 h, is bounded, and the UI shows it in hours."""
    settings = make_settings()
    assert settings.control_feedback_go_live_reset_after_s == 6 * HOUR
    two = make_settings(control_feedback_go_live_reset_after_s=2 * HOUR)
    assert controller_config(two).feedback.go_live_reset_after_s == 2 * HOUR
    with pytest.raises(ValueError, match="go_live_reset_after_s"):
        make_settings(control_feedback_go_live_reset_after_s=-1.0)
    meta = FIELDS["control_feedback_go_live_reset_after_s"]
    assert (meta.group, meta.display) == ("feedback", "h")
