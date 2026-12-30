"""Vocabulary of the control interface: enums, controller inputs and intents.

See ``docs/control-interface.md``. Everything here is immutable and pure.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from ovenbird_core.control.forecast import EffectiveOutside, StoredForecast
from ovenbird_core.instant import Instant
from ovenbird_core.pumpmodel import FrequencyRegime as FrequencyRegime
from ovenbird_core.readings import SignalId
from ovenbird_core.store import Snapshot

if TYPE_CHECKING:
    from ovenbird_core.control.state import ControlGap


class Mode(StrEnum):
    """Operating mode chosen by the owner.

    ``shadow`` and ``auto`` decide alike; whether intents are sent is the arbiter's
    concern. In ``shadow`` the room PI's integrator holds (ovenbird's setpoint does not
    reach the pump, so the room says nothing about it). ``manual`` follows a setpoint
    override only. ``off`` disables the controller (no intents).
    """

    OFF = "off"
    SHADOW = "shadow"
    AUTO = "auto"
    MANUAL = "manual"


class IntentKind(StrEnum):
    """Pump setting an intent describes."""

    WATER_SETPOINT = "water_setpoint"
    MAX_PUMP_DUTY = "max_pump_duty"
    QUIET_MODE = "quiet_mode"
    PUMP_POWER = "pump_power"


class LadderLevel(StrEnum):
    """Degradation ladder, from the richest to the most defensive behaviour."""

    OPTIMISER_PLAN = "optimiser_plan"
    RULE_PLAN = "rule_plan"
    SCHEDULE_CURVE_FEEDBACK = "schedule_curve_feedback"
    CURVE_ONLY = "curve_only"
    HOLD = "hold"
    REFUSE = "refuse"


class ReasonCode(StrEnum):
    """Closed set of reasons a decision or intent was made."""

    CURVE = "curve"
    ROOM_FEEDBACK = "room_feedback"
    START_RAMP = "start_ramp"
    CYCLING_PROTECT = "cycling_protect"
    DEFROST_FREEZE = "defrost_freeze"
    DHW_FREEZE = "dhw_freeze"
    ROOM_STALE = "room_stale"
    ROOM_IMPLAUSIBLE = "room_implausible"
    HEISHAMON_DEAD = "heishamon_dead"
    MODE_MISMATCH = "mode_mismatch"
    MODE_UNKNOWN = "mode_unknown"
    MODE_OFF = "mode_off"
    INPUTS_MISSING = "inputs_missing"
    SAFETY_CLAMP = "safety_clamp"
    DEADBAND_HOLD = "deadband_hold"
    DWELL_HOLD = "dwell_hold"
    OVERRIDE = "override"
    OVERRIDE_MISSING = "override_missing"
    PLAN_PREHEAT = "plan_preheat"
    PLAN_SETBACK = "plan_setback"
    PUMP_DUTY_HEAT = "pump_duty_heat"
    PUMP_DUTY_IDLE = "pump_duty_idle"
    QUIET_SCHEDULE = "quiet_schedule"
    QUIET_START = "quiet_start"
    STOVE = "stove"
    ROOM_TARGET = "room_target"
    AWAY = "away"
    SUMMER = "summer"
    PUMP_OFF_PANEL = "pump_off_panel"
    PUMP_POWER_ON = "pump_power_on"
    ROOM_FALLBACK = "room_fallback"
    SCHEDULE = "schedule"
    FLOOR_HOLD = "floor_hold"
    DELIBERATE_STOP = "deliberate_stop"


class RoomProfile(StrEnum):
    """How the room sensor reports, and so how long its value stays usable.

    ``periodic``: on a schedule or with a heartbeat; stale after
    ``max(1800 s, 3 x report interval)``. ``on_change``: only when the value moves
    by one step; the value is held while the device is alive and the source link
    is up, up to a silence limit.
    """

    PERIODIC = "periodic"
    ON_CHANGE = "on_change"


class OverrideKind(StrEnum):
    """What a manual override sets."""

    SETPOINT = "setpoint"
    BOOST = "boost"
    STOVE = "stove"
    ROOM_TARGET = "room_target"
    AWAY = "away"


class PlanSource(StrEnum):
    """Which planner produced a plan slice."""

    OPTIMISER = "optimiser"
    RULE = "rule"


class PowerCommand(StrEnum):
    """What became of ovenbird's switch-off command of its current power-off episode.

    The command adapter reports it (the service latches its events); ovenbird owns a
    pump's off only once its own ``SetHeatpump 0`` is ``verified``.

    ``none``: nothing is queued, in flight or verified (not submitted yet, refused,
    dropped or failed); ``queued``: waiting in the adapter's queue; ``sent``: published
    and awaiting the pump's read-back; ``verified``: the pump read back off after
    ovenbird's own command.
    """

    NONE = "none"
    QUEUED = "queued"
    SENT = "sent"
    VERIFIED = "verified"


def _require_finite(name: str, value: float) -> None:
    """Raise ``ValueError`` naming ``name`` unless ``value`` is finite."""
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")


@dataclass(frozen=True, slots=True)
class RoomInput:
    """The room temperature the caller chose for control.

    Parameters
    ----------
    value
        Room temperature in °C.
    age
        Seconds since the last proof of life: a report of the value or of one of
        its liveness signals; ``None`` when unknown.
    fresh
        Whether the value is usable (decided by the caller's staleness policy).
    source
        Signal id the value came from.
    reason
        Why it is not usable, when the source invalidated it.
    quantum_k
        The sensor's step: the value is only known to within this much (``0``:
        unknown, no dead zone).
    held_s
        Seconds since the value last changed; ``None`` when unknown.
    alive_by
        Liveness signal that gave the last proof of life, if not the value itself.
    profile
        Reporting profile of the sensor.
    """

    value: float
    age: float | None
    fresh: bool
    source: SignalId
    reason: str | None = None
    quantum_k: float = 0.0
    held_s: float | None = None
    alive_by: SignalId | None = None
    profile: RoomProfile = RoomProfile.PERIODIC

    def __post_init__(self) -> None:
        """Reject non-finite temperatures and a negative quantum."""
        _require_finite("room value", self.value)
        _require_finite("quantum_k", self.quantum_k)
        if self.quantum_k < 0.0:
            raise ValueError("quantum_k must be non-negative")

    @property
    def alive_s(self) -> float | None:
        """Seconds since any proof of life (the same as :attr:`age`)."""
        return self.age


@dataclass(frozen=True, slots=True)
class PlanSlice:
    """Planner output for one interval, expressed as a room-temperature offset.

    Parameters
    ----------
    room_offset_k
        Offset to the comfort room temperature in K (positive pre-heats).
    reason
        Why the planner chose it (``plan_preheat``, ``plan_setback``, ...).
    valid_from, valid_until
        Half-open interval ``[valid_from, valid_until)`` in which the slice applies.
    source
        Planner that produced it.
    """

    room_offset_k: float
    reason: ReasonCode
    valid_from: Instant
    valid_until: Instant
    source: PlanSource = PlanSource.RULE

    def __post_init__(self) -> None:
        """Validate the offset and the interval."""
        _require_finite("room_offset_k", self.room_offset_k)
        if not self.valid_from < self.valid_until:
            raise ValueError("plan slice interval must be non-empty")

    def active(self, now: Instant) -> bool:
        """Whether the slice applies at ``now``."""
        return self.valid_from <= now < self.valid_until


@dataclass(frozen=True, slots=True)
class Override:
    """A manual setpoint, boost or wood-stove request with an optional expiry.

    Parameters
    ----------
    kind
        ``setpoint``: absolute water setpoint in °C; ``boost``: K added to the
        computed water setpoint; ``stove``: wood-stove mode on (``value`` 1) or a
        stop (``value`` 0, which also blocks the automatic detection until the room
        has cooled below its exit threshold); ``room_target`` (a manual boost or a
        cooler room) and ``away``: K added to the comfort room target, passed in
        :attr:`ControlInputs.room_override`.
    value
        The setpoint, boost, stove flag or room-target shift.
    until
        Expiry (exclusive); ``None`` never expires.
    actor
        Who set it (user, token name, ...).
    """

    kind: OverrideKind
    value: float
    until: Instant | None = None
    actor: str = "user"

    def __post_init__(self) -> None:
        """Reject non-finite values."""
        _require_finite("override value", self.value)

    def active(self, now: Instant) -> bool:
        """Whether the override applies at ``now``."""
        return self.until is None or now < self.until


@dataclass(frozen=True, slots=True)
class ActualValue:
    """One pump setting as the pump reports it.

    Parameters
    ----------
    value
        Reported integer value.
    age
        Seconds since it was last confirmed; ``None`` when unknown.
    fresh
        Whether it is usable under the staleness policy.
    signal
        Signal id it was read from.
    """

    value: int
    age: float | None
    fresh: bool
    signal: SignalId


@dataclass(frozen=True, slots=True)
class PumpActual:
    """What the pump currently reports as applied.

    Parameters
    ----------
    water_target
        Zone 1 water target (``Z1_Water_Target_Temp``).
    max_pump_duty
        Configured maximum pump duty.
    quiet_mode
        Quiet mode level.
    heating_mode
        Heating setpoint mode (0 compensation curve, 1 direct).
    operating_mode
        Operating mode (0 heat, ...).
    heatpump_state
        Power state (``Heatpump_State``: 0 off, 1 on).
    """

    water_target: ActualValue | None = None
    max_pump_duty: ActualValue | None = None
    quiet_mode: ActualValue | None = None
    heating_mode: ActualValue | None = None
    operating_mode: ActualValue | None = None
    heatpump_state: ActualValue | None = None


@dataclass(frozen=True, slots=True)
class RestoredInput:
    """A pump value taken from before a service restart (:mod:`ovenbird_core.control.restart`).

    Parameters
    ----------
    signal
        Signal id.
    age_s
        Seconds since HeishaMon last confirmed the value (before the restart).
    """

    signal: SignalId
    age_s: float


@dataclass(frozen=True, slots=True)
class ControlInputs:
    """Everything a controller sees on one tick.

    Parameters
    ----------
    now
        The tick's instant.
    snapshot
        State snapshot with values, ages, freshness and reasons.
    room
        Room temperature chosen by the caller; ``None`` without a room sensor.
    plan
        Planner output for ``now``; ``None`` without a planner.
    mode
        Operating mode.
    override
        Manual setpoint or boost, if any.
    actual
        Pump settings as reported.
    room_override
        A temporary room target (``room_target`` or ``away``), if any; it lives next to
        ``override`` so a wood-stove request and a room target can be active together.
    power_command
        What became of ovenbird's switch-off command of its current power-off episode
        (from the command adapter; ``none`` without one).
    forecast
        The stored weather forecast (``None``: none given; only the forecast-effective
        outside temperature reads it).
    uncontrolled_reason
        Why ovenbird's setpoint does not reach the pump for a reason the service knows
        (``None``: nothing stops it): ``paused`` with mode ``shadow`` (an ``auto``
        installation paused, reset or releasing control), or in ``auto`` an adapter
        hold (``foreign_writer``, ``hold``), a spent write budget (``budget``) or no
        publishing adapter (``no_adapter``). The integrator holds; see
        :mod:`ovenbird_core.control.integrator` for which of them reset it at go-live.
    outside_effective
        A recorded forecast-effective outside temperature (replay rebuilds it from the
        record): used instead of computing it from ``forecast`` (``None``: computed; a
        recorded ``measured`` fallback takes this tick's filtered value).
    restored
        Pump values in ``snapshot`` that the service took from before its restart
        (fresh at their real age); the note names them.
    """

    now: Instant
    snapshot: Snapshot
    room: RoomInput | None
    plan: PlanSlice | None
    mode: Mode
    override: Override | None
    actual: PumpActual
    room_override: Override | None = None
    power_command: PowerCommand = PowerCommand.NONE
    forecast: StoredForecast | None = None
    uncontrolled_reason: ControlGap | None = None
    outside_effective: EffectiveOutside | None = None
    restored: tuple[RestoredInput, ...] = ()


@dataclass(frozen=True, slots=True)
class CommandIntent:
    """A desired pump setting (a state, not a command).

    Parameters
    ----------
    kind
        Setting the intent is about.
    value
        Integer value as HeishaMon expects it.
    reason
        Why this value is desired.
    """

    kind: IntentKind
    value: int
    reason: ReasonCode
