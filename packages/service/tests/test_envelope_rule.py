from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest

from ovenbird.config import Settings
from ovenbird.control.alarms import ENVELOPE_JOURNAL_CODE, AlarmEvent, AlarmEventKind, Severity
from ovenbird.control.envelope import CONFIRM_KEY, EVIDENCE_KEY, EnvelopeProofError, EnvelopeWatch
from ovenbird.control.envelope_rule import READ_TOPICS, RULE_STRIKES, STRIKES, rule_text
from ovenbird.control.loop import ControlLoop
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.system.facts import Facts
from ovenbird.testing import FakeClock
from ovenbird_core.control import HeatingCurve, SafetyLimits

LIMITS = (
    SafetyLimits(max_supply_c=40.0, envelope=HeatingCurve.of((-10, 39), (0, 34), (15, 25))),
    SafetyLimits(
        max_supply_c=40.0,
        envelope=HeatingCurve.of((-10, 39), (0, 34), (15, 25)),
        min_setpoint_c=25.0,
    ),
    SafetyLimits(
        max_supply_c=55.0,
        envelope=HeatingCurve.of((-7, 52), (20, 28)),
        min_setpoint_c=30.0,
        envelope_below_k=3.0,
        envelope_above_k=2.0,
    ),
    SafetyLimits(
        max_supply_c=35.0,
        envelope=HeatingCurve.of((2, 38), (6.5, 33), (12, 22)),
        min_setpoint_c=24.0,
    ),
)
EDGE_K = 0.01


def run_rule(
    text: str, parameters: Mapping[str, float], state: dict[str, float] | None = None
) -> dict[str, Any]:
    """Run the timer block of a rule once and return what it wrote.

    The rules language is translated line by line to Python: enough for the subset the
    envelope rule uses (conditions, ``min``/``max``/``round``, ``concat``, assignments).

    Parameters
    ----------
    text
        Rule text.
    parameters
        Heat pump parameters by name (without the ``@``).
    state
        The rule's globals, kept between runs; as after a boot when omitted.
    """
    block = text.rstrip().split("on timer=", 1)[1].splitlines()[1:-1]
    source = []
    depth = 0
    for raw in block:
        line = raw.strip().rstrip(";")
        if not line or line.startswith("setTimer"):
            continue
        line = line.replace("||", " or ").replace("&&", " and ")
        line = re.sub(r"\$(\w+)", r"local_\1", line)
        line = re.sub(r"#(\w+)", r"state['\1']", line)
        line = re.sub(r"@(Set\w+) = (.+)", r"written['\1'] = \2", line)
        line = re.sub(r"@(\w+)", r"parameters['\1']", line)
        if line == "end":
            depth -= 1
            continue
        if line.startswith("elseif "):
            source.append("    " * (depth - 1) + "elif " + line[7:].removesuffix(" then") + ":")
        elif line == "else":
            source.append("    " * (depth - 1) + "else:")
        elif line.startswith("if "):
            source.append("    " * depth + line.removesuffix(" then") + ":")
            depth += 1
        else:
            source.append("    " * depth + line)
    assert depth == 0
    written: dict[str, Any] = {}
    scope = {
        "parameters": parameters,
        "written": written,
        "state": booted() if state is None else state,
        "concat": lambda *parts: "".join(
            f"{part:g}" if isinstance(part, float) else str(part) for part in parts
        ),
    }
    exec("\n".join(source), scope)  # noqa: S102
    return written


def booted() -> dict[str, float]:
    """Return the rule's globals as its boot block sets them."""
    return {STRIKES.removeprefix("#"): 0}


def persistent(text: str, parameters: Mapping[str, float]) -> dict[str, Any]:
    """Run a rule with unchanged readings until it may act and return what it wrote.

    The runs before the last one must write nothing.
    """
    state = booted()
    for _ in range(RULE_STRIKES - 1):
        assert run_rule(text, parameters, state) == {}
    return run_rule(text, parameters, state)


def written_setpoint(written: dict[str, Any]) -> int | None:
    """Return the setpoint a rule run wrote, or ``None`` when it wrote nothing."""
    if "SetCurves" in written:
        match = re.fullmatch(
            r"\{zone1:\{heat:\{target:\{high:(-?\d+)\}\}\}\}", written["SetCurves"]
        )
        assert match is not None
        return int(match.group(1))
    value = written.get("SetZ1HeatRequestTemperature")
    return None if value is None else int(value)


@pytest.mark.parametrize("limits", LIMITS)
@pytest.mark.parametrize("register", sorted(READ_TOPICS))
def test_the_rule_enforces_the_band_the_controller_clamps_with(
    limits: SafetyLimits, register: str
) -> None:
    """The rule writes only outside the band, and then a value the service recognises."""
    text = rule_text(limits, register)
    topic = READ_TOPICS[register].removeprefix("@")
    for outside in range(-25, 31):
        bounds = limits.bounds(float(outside))
        for target in range(10, 66):
            if min(abs(target - bounds.low), abs(target - bounds.high)) < EDGE_K:
                continue
            parameters = {"Heating_Mode": 1, "Outside_Temp": outside, topic: target}
            value = written_setpoint(persistent(text, parameters))
            if bounds.low <= target <= bounds.high:
                assert value is None, (outside, target)
            else:
                assert value in limits.fallback_values(float(outside)), (outside, target)
                assert bounds.low_int <= value <= bounds.high_int


def test_the_rule_does_nothing_outside_direct_mode() -> None:
    """In compensation mode the register holds a shift, so the rule leaves it alone."""
    text = rule_text(LIMITS[0], "setcurves_target_high")
    parameters = {"Heating_Mode": 0, "Outside_Temp": 0, "Z1_Heat_Curve_Target_High_Temp": 60}
    assert persistent(text, parameters) == {}


def test_the_rule_waits_until_the_setpoint_stayed_outside_the_band() -> None:
    """A value outside the band for a moment, as after an outside step, is left alone."""
    text = rule_text(LIMITS[0], "setcurves_target_high")
    outside = {"Heating_Mode": 1, "Outside_Temp": -5, "Z1_Heat_Curve_Target_High_Temp": 30}
    inside = {**outside, "Z1_Heat_Curve_Target_High_Temp": 31}
    state = booted()
    for _ in range(4):
        for _ in range(RULE_STRIKES - 1):
            assert run_rule(text, outside, state) == {}
        assert run_rule(text, inside, state) == {}
    for _ in range(RULE_STRIKES - 1):
        assert run_rule(text, outside, state) == {}
    assert written_setpoint(run_rule(text, outside, state)) in LIMITS[0].fallback_values(-5.0)
    assert run_rule(text, outside, state) == {}


def test_the_rule_text_is_valid_for_the_rules_language() -> None:
    """Statements end with a semicolon, operators have spaces, the timer re-arms itself."""
    text = rule_text(LIMITS[3], "setcurves_target_high")
    assert text.count("setTimer(3, 60);") == 2
    assert text.startswith("on System#Boot then\n  #envelopeStrikes = 0;\n")
    assert not re.search(r"[\w)]-|[\w)]\+|\+[\w(]", text)
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped in {"end", "else"} or stripped.endswith(" then"):
            continue
        assert stripped.endswith(";"), stripped
    assert len(text) < 2000


def test_an_unknown_register_is_refused() -> None:
    """A register the adapter does not know has no rule."""
    with pytest.raises(ValueError, match="unknown setpoint register"):
        rule_text(LIMITS[0], "other")


def test_the_documented_example_is_what_the_service_renders() -> None:
    """The example in the deployment guide is the rule of the floor-heating preset."""
    guide = Path(__file__).parents[3] / "docs" / "deploy.md"
    assert rule_text(LIMITS[0], "setcurves_target_high") in guide.read_text(encoding="utf-8")


async def no_sleep(_: float) -> None:
    """Skip sleeping so the control loop never waits."""
    return


def watched(
    make_settings: Callable[..., Settings],
) -> tuple[ControlLoop, EnvelopeWatch, Facts, FakeClock]:
    """Build a control loop with the envelope rule declared installed and in-memory facts."""
    clock = FakeClock()
    facts = Facts()
    settings = make_settings(envelope_rule_installed=True)
    loop, _ = build_control(settings, Runtime(clock=clock), None, sleep=no_sleep, facts=facts)
    assert loop.envelope is not None
    return loop, loop.envelope, facts, clock


def correction(loop: ControlLoop, before: int, after: int) -> None:
    """Journal a recognised rule correction from ``before`` to ``after`` °C."""
    detail = {
        "ovenbird_value": before,
        "seen_value": after,
        "outside_c": 10.0,
        "low_c": 23.0,
        "high_c": 34.0,
    }
    event = AlarmEvent(
        loop.runtime.clock(),
        ENVELOPE_JOURNAL_CODE,
        Severity.INFO,
        AlarmEventKind.RECOGNISED,
        "rule correction",
        detail,
    )
    loop.alarms.record(event)


def test_recorded_corrections_are_proven_only_after_an_admin_confirmed_them(
    make_settings: Callable[..., Settings],
) -> None:
    """A recorded correction is ``recorded``; an admin's confirmation makes it ``proven``."""
    loop, watch, facts, clock = watched(make_settings)
    assert watch.status()["envelope_rule"]["state"] == "declared"
    correction(loop, 38, 29)
    rule = watch.status()["envelope_rule"]
    assert rule["state"] == "recorded"
    assert rule["count"] == 1
    assert rule["confirmed"] is None
    assert rule["first"]["from_c"] == 38.0
    assert rule["first"]["to_c"] == 29.0
    assert rule["last"]["to_c"] == 29.0
    watch.confirm("admin from 10.0.0.2", clock())
    rule = watch.status()["envelope_rule"]
    assert rule["state"] == "proven"
    assert rule["confirmed"]["by"] == "admin"
    assert rule["confirmed"]["count"] == 1
    assert rule["confirmed"]["at"] is not None
    assert facts.get(CONFIRM_KEY)["by"] == "admin from 10.0.0.2"
    clock.advance(3600)
    correction(loop, 39, 30)
    rule = watch.status()["envelope_rule"]
    assert rule["state"] == "proven"
    assert rule["count"] == 2
    assert rule["first"]["from_c"] == 38.0
    assert rule["last"]["from_c"] == 39.0
    assert rule["confirmed"]["count"] == 1


def test_clearing_removes_the_evidence_and_the_confirmation(
    make_settings: Callable[..., Settings],
) -> None:
    """Clearing forgets the recorded corrections and the confirmation."""
    loop, watch, facts, clock = watched(make_settings)
    correction(loop, 38, 29)
    watch.confirm("admin", clock())
    assert watch.clear() == 1
    rule = watch.status()["envelope_rule"]
    assert rule["state"] == "declared"
    assert rule["count"] == 0
    assert rule["first"] is None
    assert rule["confirmed"] is None
    assert facts.get(EVIDENCE_KEY) is None
    assert facts.get(CONFIRM_KEY) is None
    correction(loop, 38, 29)
    assert watch.status()["envelope_rule"]["state"] == "recorded"


def test_confirming_without_recorded_evidence_is_refused(
    make_settings: Callable[..., Settings],
) -> None:
    """There is nothing to confirm before a correction was recorded."""
    _loop, watch, facts, clock = watched(make_settings)
    with pytest.raises(EnvelopeProofError):
        watch.confirm("admin", clock())
    assert facts.get(CONFIRM_KEY) is None
    assert watch.status()["envelope_rule"]["state"] == "declared"
