"""Pump settings and one-shot actions an operator may send: the second closed allowlist.

The controller's own intents (:class:`~ovenbird_core.control.IntentKind`) cover the
water setpoint, the maximum pump duty, the quiet mode level and the pump's power.
Besides those, only the settings below may be written, one at a time and only on an
operator's request. Three are always offered:

- ``heat_delta``: ``SetFloorHeatDelta``, read back on ``main/Heat_Delta``, 3-10 K;
- ``pump_flowrate_mode``: ``SetPumpFlowrateMode``, ``main/Pump_Flowrate_Mode``, 0-1;
- ``heating_off_outdoor``: ``SetHeatingOffOutdoorTemp``, ``main/Heating_Off_Outdoor_Temp``,
  10-35 °C.

Seven more change how the pump itself behaves and are only offered in **pro mode**
(``pump_pro_enabled``; :attr:`PumpSettingSpec.pro`). Commands, payload encodings and
read-back topics are taken from HeishaMon (``HeishaMon/commands.cpp`` and
``HeishaMon/decode.h``, commit ``78f41dd``; ``MQTT-Topics.md``); the ranges follow
``MQTT-Topics.md`` or, where it gives none, the values HeishaMoNR's dashboard offers
(``flows (26.5.1 stable).json``, tab "WP Dash"):

- ``quiet_mode_priority``: ``SetQuietModePriority`` (``commands.cpp`` 923, byte 11),
  ``main/Quiet_Mode_Priority`` (TOP141), 0 sound, 1 capacity;
- ``powerful_mode_time``: ``SetPowerfulMode`` (``commands.cpp`` 362, byte 7),
  ``main/Powerful_Mode_Time`` (TOP17), 0 off, 1-3 times 30 min; the pump ends a run by
  itself, so a later report of 0 is not someone else's change;
- ``holiday_mode``: ``SetHolidayMode`` (``commands.cpp`` 339, byte 5), 0 off, 1 on;
  read back on ``main/Holiday_Mode_State`` (TOP19: 0 off, 1 scheduled, 2 active), where
  both 1 and 2 mean "on";
- ``heater_on_outdoor``: ``SetHeaterOnOutdoorTemp`` (``commands.cpp`` 1038, byte 85),
  ``main/Heater_On_Outdoor_Temp`` (TOP78), -15 to 20 °C (``MQTT-Topics.md`` SET46);
- ``heater_delay_time``: ``SetHeaterDelayTime`` (``commands.cpp`` 627, byte 104),
  ``main/Heater_Delay_Time`` (TOP96), 0-60 min (HeishaMoNR; J-series only);
- ``heater_start_delta``: ``SetHeaterStartDelta`` (``commands.cpp`` 646, byte 105),
  ``main/Heater_Start_Delta`` (TOP97), -10 to -2 K (HeishaMoNR; J-series only);
- ``heater_stop_delta``: ``SetHeaterStopDelta`` (``commands.cpp`` 665, byte 106),
  ``main/Heater_Stop_Delta`` (TOP98), -8 to 0 K (HeishaMoNR; J-series only).

HeishaMon reads each payload as an integer and passes it to the pump without a range
check, so only clamped decimal integers are ever sent.

Two **one-shot actions** (:class:`PumpAction`) are pro-only as well. Each sends ``1`` and
has no setting to read back; it counts as verified when the pump reports the expected
state after the publish, within :attr:`PumpActionSpec.timeout_s`:

- ``force_defrost``: ``SetForceDefrost`` (``commands.cpp`` 293: ``1`` sets byte 8 to
  0x02, anything else sends nothing new), verified by ``main/Defrosting_State`` reading
  1 (TOP26; HeishaMon has no separate force-defrost state);
- ``error_reset``: ``SetReset`` (``commands.cpp`` 604: ``1`` sets byte 8 to 0x01, the
  "Error reset (reboot)" frame of ``ProtocolByteDecrypt.md``), verified by
  ``main/Error`` reading ``No error`` (TOP44, ``decode.cpp`` ``getErrorInfo``).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.readings import SignalId

NO_ERROR: Final = "No error"


class PumpSetting(StrEnum):
    """Pump settings an operator may write (the closed allowlist)."""

    HEAT_DELTA = "heat_delta"
    PUMP_FLOWRATE_MODE = "pump_flowrate_mode"
    HEATING_OFF_OUTDOOR = "heating_off_outdoor"
    QUIET_MODE_PRIORITY = "quiet_mode_priority"
    POWERFUL_MODE_TIME = "powerful_mode_time"
    HOLIDAY_MODE = "holiday_mode"
    HEATER_ON_OUTDOOR = "heater_on_outdoor"
    HEATER_DELAY_TIME = "heater_delay_time"
    HEATER_START_DELTA = "heater_start_delta"
    HEATER_STOP_DELTA = "heater_stop_delta"


class PumpAction(StrEnum):
    """One-shot pump actions an operator may trigger in pro mode."""

    FORCE_DEFROST = "force_defrost"
    ERROR_RESET = "error_reset"


@dataclass(frozen=True, slots=True)
class PumpSettingSpec:
    """How one writable pump setting is written and verified.

    Parameters
    ----------
    setting
        The setting.
    command
        HeishaMon command name (below ``<base>/commands/``).
    signal
        Read-back signal the write is verified against.
    low, high
        Inclusive integer clamp; values outside are refused, never clamped.
    unit
        Unit of the value (``None`` for an enum).
    pro
        Offered only in pro mode (``pump_pro_enabled``).
    readback
        ``(reported, setting)`` pairs translating a reported value into the setting value
        it stands for; ``None`` when the pump reports the setting value itself.
    settles
        A value the pump returns to by itself (the end of a timed run); a report of it
        is not someone else's change.
    """

    setting: PumpSetting
    command: str
    signal: SignalId
    low: int
    high: int
    unit: str | None
    pro: bool = False
    readback: tuple[tuple[int, int], ...] | None = None
    settles: int | None = None

    def __post_init__(self) -> None:
        """Check that the clamp is ordered and the read-back map lands inside it."""
        if self.low > self.high:
            raise ValueError("pump setting clamps must be ordered")
        if self.readback is not None and any(
            not self.low <= value <= self.high for _, value in self.readback
        ):
            raise ValueError("a read-back value must map into the clamp")

    def setting_value(self, reported: int) -> int | None:
        """Return the setting value a reported value stands for (``None`` when unknown)."""
        if self.readback is None:
            return reported
        return dict(self.readback).get(reported)


@dataclass(frozen=True, slots=True)
class PumpActionSpec:
    """How one one-shot action is sent and recognised.

    Parameters
    ----------
    action
        The action.
    command
        HeishaMon command name; the payload is always ``1``.
    signal
        Signal whose report shows that the action took effect.
    done
        The value of ``signal`` that shows it.
    timeout_s
        How long after the publish the report may take before the action counts as
        failed.
    """

    action: PumpAction
    command: str
    signal: SignalId
    done: int | str
    timeout_s: float


_SPECS: Final = (
    PumpSettingSpec(
        PumpSetting.HEAT_DELTA, "SetFloorHeatDelta", HeishaSignal.HEAT_DELTA, 3, 10, "K"
    ),
    PumpSettingSpec(
        PumpSetting.PUMP_FLOWRATE_MODE,
        "SetPumpFlowrateMode",
        HeishaSignal.PUMP_FLOWRATE_MODE,
        0,
        1,
        None,
    ),
    PumpSettingSpec(
        PumpSetting.HEATING_OFF_OUTDOOR,
        "SetHeatingOffOutdoorTemp",
        HeishaSignal.HEATING_OFF_OUTDOOR_TEMP,
        10,
        35,
        "°C",
    ),
    PumpSettingSpec(
        PumpSetting.QUIET_MODE_PRIORITY,
        "SetQuietModePriority",
        HeishaSignal.QUIET_MODE_PRIORITY,
        0,
        1,
        None,
        pro=True,
    ),
    PumpSettingSpec(
        PumpSetting.POWERFUL_MODE_TIME,
        "SetPowerfulMode",
        HeishaSignal.POWERFUL_MODE_TIME,
        0,
        3,
        None,
        pro=True,
        settles=0,
    ),
    PumpSettingSpec(
        PumpSetting.HOLIDAY_MODE,
        "SetHolidayMode",
        HeishaSignal.HOLIDAY_MODE_STATE,
        0,
        1,
        None,
        pro=True,
        readback=((0, 0), (1, 1), (2, 1)),
        settles=0,
    ),
    PumpSettingSpec(
        PumpSetting.HEATER_ON_OUTDOOR,
        "SetHeaterOnOutdoorTemp",
        HeishaSignal.HEATER_ON_OUTDOOR_TEMP,
        -15,
        20,
        "°C",
        pro=True,
    ),
    PumpSettingSpec(
        PumpSetting.HEATER_DELAY_TIME,
        "SetHeaterDelayTime",
        HeishaSignal.HEATER_DELAY_TIME,
        0,
        60,
        "min",
        pro=True,
    ),
    PumpSettingSpec(
        PumpSetting.HEATER_START_DELTA,
        "SetHeaterStartDelta",
        HeishaSignal.HEATER_START_DELTA,
        -10,
        -2,
        "K",
        pro=True,
    ),
    PumpSettingSpec(
        PumpSetting.HEATER_STOP_DELTA,
        "SetHeaterStopDelta",
        HeishaSignal.HEATER_STOP_DELTA,
        -8,
        0,
        "K",
        pro=True,
    ),
)

PUMP_SETTINGS: Final[MappingProxyType[PumpSetting, PumpSettingSpec]] = MappingProxyType(
    {spec.setting: spec for spec in _SPECS}
)

PRO_SETTINGS: Final = frozenset(setting for setting, spec in PUMP_SETTINGS.items() if spec.pro)
"""The settings offered only in pro mode."""

PUMP_ACTIONS: Final[MappingProxyType[PumpAction, PumpActionSpec]] = MappingProxyType(
    {
        PumpAction.FORCE_DEFROST: PumpActionSpec(
            PumpAction.FORCE_DEFROST, "SetForceDefrost", HeishaSignal.DEFROSTING_STATE, 1, 600.0
        ),
        PumpAction.ERROR_RESET: PumpActionSpec(
            PumpAction.ERROR_RESET, "SetReset", HeishaSignal.ERROR, NO_ERROR, 300.0
        ),
    }
)


def pump_setting_spec(setting: PumpSetting) -> PumpSettingSpec:
    """Return the specification of ``setting``."""
    return PUMP_SETTINGS[setting]
