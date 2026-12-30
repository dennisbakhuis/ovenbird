"""Model profiles: what a heat pump does by design, keyed by its HeishaMon ID bytes.

HeishaMon identifies the unit only by ``main/Heat_Pump_Model``, ten bytes in hex. A
profile holds facts from Panasonic's own service manuals for a model whose bytes were
verified on a real unit; any other unit is generic and nothing is assumed about it.

The deice rules (Panasonic service manual PAPAMY2110029CE, WH-MXC09J3E8/WH-MXC12J9E8,
14.2.2 "Deice Operation"): deice mode 1 is the reverse-cycle defrost with the water
pump running; deice mode 2 is a hot-gas-bypass defrost with the water pump off by
design for most of it, at most 30 min. The unit picks mode 2 when the water inlet is
below 27 °C, or below 60 °C with the outdoor air below -10 °C (a rule on the unit's
outlet sensor 2 is not visible through HeishaMon). The manual covers WH-MXC09J3E8 too;
its ID bytes can be added once verified on a real unit.

The frequency regime (:func:`frequency_regime`): a Panasonic unit cannot modulate below
its minimum compressor frequency, and that floor depends on the pump's own outside
reading (``main/Outside_Temp``, an integer). A T-CAP unit such as the WH-MXC12J9E8 has a
mild floor (about 20 Hz) at 5 °C and above and a cold floor (about 35 Hz) at 4 °C and
below; HeishaMoNR's soft start uses the same two values (21 and 36 Hz below 5 °C). At a
floor the outlet floats above the setpoint, so a lower setpoint can meet the pump's own
stop rule (outlet at or above setpoint + 2 K) and stop the compressor.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final, Literal

MXC_MANUAL: Final = (
    "Panasonic service manual PAPAMY2110029CE (WH-MXC09J3E8/WH-MXC12J9E8), 14.2.2 Deice Operation"
)

type DeiceMode = Literal[1, 2]


@dataclass(frozen=True, slots=True)
class DeiceSpec:
    """When a model defrosts with its water pump off (deice mode 2).

    Parameters
    ----------
    mode2_inlet_below_c
        Mode 2 when the water inlet is below this.
    mode2_inlet_cold_below_c
        Mode 2 when the water inlet is below this and the outdoor air below
        ``mode2_outside_below_c``.
    mode2_outside_below_c
        Outdoor temperature of the cold rule.
    mode2_max_s
        Longest mode 2 defrost by design.
    """

    mode2_inlet_below_c: float = 27.0
    mode2_inlet_cold_below_c: float = 60.0
    mode2_outside_below_c: float = -10.0
    mode2_max_s: float = 1800.0

    def mode(self, inlet_c: float | None, outside_c: float | None) -> DeiceMode:
        """Return the deice mode the unit picks; mode 1 when the inlet is unknown."""
        if inlet_c is None:
            return 1
        cold = outside_c is not None and outside_c < self.mode2_outside_below_c
        if inlet_c < self.mode2_inlet_below_c or (inlet_c < self.mode2_inlet_cold_below_c and cold):
            return 2
        return 1


@dataclass(frozen=True, slots=True)
class PumpProfile:
    """What one heat pump model does by design.

    Parameters
    ----------
    name
        Model name.
    source
        Where the facts come from (manual and section).
    deice
        Deice rules; ``None`` when unknown.
    """

    name: str
    source: str
    deice: DeiceSpec | None = None

    def to_json(self) -> dict[str, Any]:
        """Return the API form."""
        return {"name": self.name, "source": self.source}


PROFILES: Final[Mapping[str, PumpProfile]] = MappingProxyType(
    {
        "32 D4 0B 88 84 73 90 0C 85 84": PumpProfile("WH-MXC12J9E8", MXC_MANUAL, DeiceSpec()),
    }
)


def profile_for(model: object) -> PumpProfile | None:
    """Return the profile of the ``Heat_Pump_Model`` bytes; ``None`` when unknown or missing."""
    return PROFILES.get(model.strip()) if isinstance(model, str) else None


class FrequencyRegime(StrEnum):
    """Where the compressor runs relative to its minimum frequency.

    ``off``: the compressor is off; ``mild_floor`` and ``cold_floor``: it runs at the
    minimum frequency of the mild or the cold outside range, so it cannot modulate
    down; ``modulating``: it runs above its floor; ``unknown``: the frequency, the
    run state or the pump's outside reading is not fresh.
    """

    OFF = "off"
    MILD_FLOOR = "mild_floor"
    COLD_FLOOR = "cold_floor"
    MODULATING = "modulating"
    UNKNOWN = "unknown"

    @property
    def at_floor(self) -> bool:
        """Whether the compressor runs at one of its frequency floors."""
        return self in (FrequencyRegime.MILD_FLOOR, FrequencyRegime.COLD_FLOOR)


@dataclass(frozen=True, slots=True)
class FrequencyFloors:
    """The two frequency floors of a pump and the outside readings that select them.

    Parameters
    ----------
    mild_hz
        Highest frequency that counts as the mild floor (the floor plus about 1 Hz).
    cold_hz
        Highest frequency that counts as the cold floor.
    cold_at_c
        Pump outside reading at or below which the cold floor applies.
    mild_at_c
        Pump outside reading at or above which the mild floor applies; in between the
        previous side holds (hysteresis).
    """

    mild_hz: float
    cold_hz: float
    cold_at_c: float
    mild_at_c: float

    def __post_init__(self) -> None:
        """Reject a cold floor below the mild one and crossed outside thresholds."""
        if not 0.0 < self.mild_hz <= self.cold_hz:
            raise ValueError("the floors need 0 < mild_hz <= cold_hz")
        if not self.cold_at_c < self.mild_at_c:
            raise ValueError("the floors need cold_at_c < mild_at_c")


def _cold_side(floors: FrequencyFloors, outside_c: float, previous: FrequencyRegime | None) -> bool:
    """Return whether the cold floor applies at the pump's outside reading ``outside_c``."""
    if outside_c <= floors.cold_at_c:
        return True
    if outside_c >= floors.mild_at_c:
        return False
    return previous is not FrequencyRegime.MILD_FLOOR


def frequency_regime(
    outside_pump_c: float | None,
    hz: float | None,
    running: bool | None,
    floors: FrequencyFloors,
    previous: FrequencyRegime | None = None,
) -> FrequencyRegime:
    """Return the compressor's frequency regime.

    A frequency at or below ``mild_hz`` is the mild floor whatever the outside reading
    (no floor lies below it). A frequency at or below ``cold_hz`` is the cold floor
    when the pump's outside reading selects it: at or below ``cold_at_c``; between
    ``cold_at_c`` and ``mild_at_c`` unless the previous regime was the mild floor.
    Anything higher modulates.

    Parameters
    ----------
    outside_pump_c
        The pump's own fresh outside reading (``main/Outside_Temp``), in °C.
    hz
        Fresh compressor frequency, in Hz.
    running
        Whether the compressor runs (``None``: unknown).
    floors
        The pump's floors.
    previous
        The previous tick's regime, for the hysteresis between the outside thresholds.
    """
    if running is None:
        return FrequencyRegime.UNKNOWN
    if not running:
        return FrequencyRegime.OFF
    if hz is None or outside_pump_c is None:
        return FrequencyRegime.UNKNOWN
    if hz <= floors.mild_hz:
        return FrequencyRegime.MILD_FLOOR
    if hz <= floors.cold_hz and _cold_side(floors, outside_pump_c, previous):
        return FrequencyRegime.COLD_FLOOR
    return FrequencyRegime.MODULATING
