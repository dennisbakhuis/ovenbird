from __future__ import annotations

import pytest

from ovenbird_core.pumpmodel import (
    PROFILES,
    DeiceSpec,
    FrequencyFloors,
    FrequencyRegime,
    frequency_regime,
    profile_for,
)


def test_the_verified_id_bytes_select_their_profile() -> None:
    """The verified model ID bytes select their profile, ignoring surrounding whitespace."""
    profile = profile_for("32 D4 0B 88 84 73 90 0C 85 84")
    assert profile is not None
    assert profile.name == "WH-MXC12J9E8"
    assert "14.2.2" in profile.source
    assert profile.deice == DeiceSpec()
    assert profile.to_json() == {"name": "WH-MXC12J9E8", "source": profile.source}
    assert profile_for(" 32 D4 0B 88 84 73 90 0C 85 84\n") is profile


@pytest.mark.parametrize("model", ["C2 D3 0B 33 65 B2 D3 0B 94 65", "", None, 42])
def test_unknown_or_missing_bytes_are_generic(model: object) -> None:
    """Unknown, empty or non-string model values give no profile."""
    assert profile_for(model) is None


def test_only_verified_units_have_a_profile() -> None:
    """Only the verified unit is registered."""
    assert list(PROFILES) == ["32 D4 0B 88 84 73 90 0C 85 84"]


@pytest.mark.parametrize(
    ("inlet", "outside", "mode"),
    [
        (25.5, 3.0, 2),
        (27.0, 3.0, 1),
        (45.0, -12.0, 2),
        (45.0, -9.0, 1),
        (60.0, -15.0, 1),
        (61.0, -15.0, 1),
        (45.0, None, 1),
        (None, -15.0, 1),
    ],
)
def test_the_deice_mode_follows_the_service_manual(
    inlet: float | None, outside: float | None, mode: int
) -> None:
    """The de-ice mode follows the service manual thresholds, and unknown inputs give mode 1."""
    assert DeiceSpec().mode(inlet, outside) == mode


FLOORS = FrequencyFloors(mild_hz=21.0, cold_hz=36.0, cold_at_c=4.0, mild_at_c=5.0)
R = FrequencyRegime


@pytest.mark.parametrize(
    ("outside", "hz", "expected"),
    [
        (8.0, 19.0, R.MILD_FLOOR),
        (5.0, 20.0, R.MILD_FLOOR),
        (5.0, 21.0, R.MILD_FLOOR),
        (5.0, 35.0, R.MODULATING),
        (4.0, 35.0, R.COLD_FLOOR),
        (4.0, 34.0, R.COLD_FLOOR),
        (-3.0, 36.0, R.COLD_FLOOR),
        (-3.0, 37.0, R.MODULATING),
        (2.0, 20.0, R.MILD_FLOOR),
        (8.0, 45.0, R.MODULATING),
    ],
)
def test_the_frequency_and_the_pump_outside_reading_select_the_floor(
    outside: float, hz: float, expected: FrequencyRegime
) -> None:
    """At or below 4 °C the cold floor counts, at or above 5 °C only the mild one."""
    assert frequency_regime(outside, hz, True, FLOORS) is expected


@pytest.mark.parametrize(
    ("previous", "expected"),
    [
        (R.MILD_FLOOR, R.MODULATING),
        (R.COLD_FLOOR, R.COLD_FLOOR),
        (R.MODULATING, R.COLD_FLOOR),
        (None, R.COLD_FLOOR),
    ],
)
def test_between_the_thresholds_the_previous_floor_holds(
    previous: FrequencyRegime | None, expected: FrequencyRegime
) -> None:
    """Between 4 and 5 °C a mild floor keeps the mild side; otherwise the cold one holds."""
    assert frequency_regime(4.5, 35.0, True, FLOORS, previous) is expected


def test_integer_readings_switch_at_four_and_five() -> None:
    """Falling 6 → 3 °C and rising 3 → 6 °C at 35 Hz switch at 4 and at 5 °C."""
    falling, rising = [], []
    previous: FrequencyRegime | None = None
    for outside in (6.0, 5.0, 4.0, 3.0):
        previous = frequency_regime(outside, 35.0, True, FLOORS, previous)
        falling.append(previous)
    for outside in (3.0, 4.0, 5.0, 6.0):
        previous = frequency_regime(outside, 35.0, True, FLOORS, previous)
        rising.append(previous)
    assert falling == [R.MODULATING, R.MODULATING, R.COLD_FLOOR, R.COLD_FLOOR]
    assert rising == [R.COLD_FLOOR, R.COLD_FLOOR, R.MODULATING, R.MODULATING]


@pytest.mark.parametrize(
    ("outside", "hz", "running", "expected"),
    [
        (5.0, 20.0, False, R.OFF),
        (5.0, None, False, R.OFF),
        (5.0, 20.0, None, R.UNKNOWN),
        (None, 20.0, True, R.UNKNOWN),
        (5.0, None, True, R.UNKNOWN),
    ],
)
def test_off_and_stale_inputs(
    outside: float | None, hz: float | None, running: bool | None, expected: FrequencyRegime
) -> None:
    """A stopped compressor is off; a stale frequency, run state or outside is unknown."""
    assert frequency_regime(outside, hz, running, FLOORS) is expected


def test_only_the_floors_count_as_at_floor() -> None:
    """``at_floor`` is true for the two floors only."""
    assert {regime for regime in R if regime.at_floor} == {R.MILD_FLOOR, R.COLD_FLOOR}


@pytest.mark.parametrize(
    ("mild", "cold", "cold_at", "mild_at"),
    [(40.0, 36.0, 4.0, 5.0), (0.0, 36.0, 4.0, 5.0), (21.0, 36.0, 5.0, 5.0)],
)
def test_crossed_floors_are_rejected(
    mild: float, cold: float, cold_at: float, mild_at: float
) -> None:
    """A mild floor above the cold one or crossed outside thresholds are rejected."""
    with pytest.raises(ValueError, match="floors"):
        FrequencyFloors(mild, cold, cold_at, mild_at)
