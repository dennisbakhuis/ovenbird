"""Configuration of :class:`~ovenbird_core.control.ovenbird.OvenbirdController`.

**Presets per emitter type**
The presets differ in how much thermal mass the emitters add to the loop:

* ``screed_floor``: a screed floor stores many hours of heat and answers a
  setpoint change after hours. Slow outside filter (6 h), gentle PI (Kp 1.5 K/K,
  Ti 10 h), long dwell (20 min), start ramp on, 30 min minimum run.
* ``radiators``: cast-iron or panel radiators answer within the hour. Faster
  filter (2 h), stronger PI (Kp 3 K/K, Ti 3 h), 10 min dwell, start ramp off (low
  mass gains little), 20 min minimum run. Hard maximum 55 °C.
* ``mixed`` (screed floor plus radiators on one loop, no mixing valve): the screed
  sets the hard maximum (40 °C) and dominates the dynamics, the radiators make the
  room answer a little faster. Filter 4 h, Kp 2 K/K, Ti 6 h, 15 min dwell, start
  ramp on, 30 min minimum run.

PI gains are in K water per K room error (``kp``) and the integral time ``ti_s``
(integrator gain ``kp / ti_s``). They are first estimates from the emitter type.

**Room sensor profile**
:class:`RoomSensorProfile` says how the room sensor reports (``periodic`` or
``on_change``, see :class:`~ovenbird_core.control.types.RoomProfile`), its step,
report interval, silence limit, liveness signals and an optional plausibility
cross-check. It sets the store's staleness rule for the room signal
(:meth:`RoomSensorProfile.policy`) and the controller's guards on a held value
(integrator dead zone, stuck-warm authority decay, cross-check).

Stuck-warm rule (``on_change`` only): the cooling feedback authority is the smaller
of two linear ramps, one on the proof-of-life age (full up to 3 h without any report
of the value or a liveness signal, zero from 8 h) and one on the held time (full up
to 12 h without a value change, zero at the silence limit, 24 h by default). A device
that still reports its humidity keeps its authority for 12 h of an unchanged value;
a device that went silent loses it within 8 h.

**Settings**
Every user-facing value is declared with :func:`~ovenbird_core.setting.setting`: its
default, range, unit and description live on the field, ``__post_init__`` enforces the
range (:func:`~ovenbird_core.setting.check_settings`) and the service derives its
settings fields from the same metadata. Only the cross-field rules are written out.
The wood-stove settings (:class:`StoveConfig`) live next to the stove logic in
:mod:`ovenbird_core.control.stove` and the pump power-off rule (:class:`PowerConfig`) in
:mod:`ovenbird_core.control.power`, the time schedule (:class:`ScheduleConfig`) in
:mod:`ovenbird_core.control.schedule`; all are re-exported here.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, time
from enum import StrEnum
from typing import Any, Final
from zoneinfo import ZoneInfo

from ovenbird_core.catalogue import HeishaSignal
from ovenbird_core.control.curve import HeatingCurve
from ovenbird_core.control.housecurve import (
    C_RANGE_K,
    FLOW_RANGE_LPM,
    G_RANGE_W,
    H_RANGE_W_PER_K,
    K_RANGE_W_PER_K,
    Q_FULL_RANGE_W,
    SUN_RANGE_W_PER_WM2,
    FlowSource,
    HouseCurveMode,
    HouseCurveParams,
)
from ovenbird_core.control.power import POWER_MAX_DWELL_S, PowerConfig, PowerMode
from ovenbird_core.control.safety import (
    ABSOLUTE_MAX_SUPPLY_C,
    ABSOLUTE_MIN_SETPOINT_C,
    EmitterType,
    SafetyLimits,
)
from ovenbird_core.control.schedule import ScheduleConfig
from ovenbird_core.control.stove import (
    STOVE_MAX_BACKOFF_K,
    STOVE_MAX_CROSSCHECK_ALLOW_K,
    STOVE_MAX_ENTER_K,
    STOVE_MAX_FAULT_WINDOW_S,
    STOVE_MAX_MAX_ACTIVE_S,
    STOVE_MAX_MIN_ACTIVE_S,
    STOVE_MAX_REENTRY_HOLD_S,
    STOVE_MAX_RISE_WINDOW_S,
    STOVE_MIN_MAX_ACTIVE_S,
    STOVE_MIN_RISE_WINDOW_S,
    STOVE_REFERENCE_MISSING_SHARE,
    StoveConfig,
)
from ovenbird_core.control.types import RoomProfile
from ovenbird_core.pumpmodel import FrequencyFloors
from ovenbird_core.readings import SignalId
from ovenbird_core.setting import check_settings, setting, setting_metadata
from ovenbird_core.store import HA_MAX_AGE_S, StalenessPolicy

__all__ = [
    "ALIVE_DECAY_END_S",
    "ALIVE_DECAY_START_S",
    "CROSSCHECK_SUSTAIN_S",
    "CROSSCHECK_TAU_S",
    "CROSSCHECK_THRESHOLD_K",
    "DECAY_START_S",
    "DEFAULT_PLAN_RULE_MAX_K",
    "DIRECT_HEATING_MODE",
    "FALLBACK_AFTER_S",
    "HEAT_OPERATING_MODE",
    "MAX_RAMP_RESTARTS",
    "MAX_SILENCE_LIMIT_S",
    "MAX_UPPER_LIMIT_K",
    "MIN_DEADBAND_K",
    "ON_CHANGE_STEP_K",
    "PERIODIC_AGE_FACTOR",
    "PERIODIC_STEP_K",
    "PLAN_RULE_MAX_K",
    "POWER_MAX_DWELL_S",
    "RELAXED_HZ",
    "REPORT_INTERVAL_S",
    "SILENCE_LIMIT_S",
    "STOVE_MAX_BACKOFF_K",
    "STOVE_MAX_CROSSCHECK_ALLOW_K",
    "STOVE_MAX_ENTER_K",
    "STOVE_MAX_FAULT_WINDOW_S",
    "STOVE_MAX_MAX_ACTIVE_S",
    "STOVE_MAX_MIN_ACTIVE_S",
    "STOVE_MAX_REENTRY_HOLD_S",
    "STOVE_MAX_RISE_WINDOW_S",
    "STOVE_MIN_MAX_ACTIVE_S",
    "STOVE_MIN_RISE_WINDOW_S",
    "STOVE_REFERENCE_MISSING_SHARE",
    "TCAP_BELOW_C",
    "TCAP_RELAXED_HZ",
    "CyclingConfig",
    "ForecastLeadConfig",
    "HouseCurveConfig",
    "HouseCurveMode",
    "OvenbirdConfig",
    "PowerConfig",
    "PowerMode",
    "PumpDutyConfig",
    "QuietDefrost",
    "QuietModeConfig",
    "QuietStartConfig",
    "QuietWindow",
    "RoomFallbackConfig",
    "RoomFeedbackConfig",
    "RoomSensorProfile",
    "ScheduleConfig",
    "SetpointStageConfig",
    "StartRampConfig",
    "StoveConfig",
    "SummerConfig",
    "default_curve",
    "envelope_violations",
    "linear_ramp",
]

MIN_DEADBAND_K: Final = 1.0
_ENVELOPE_TOLERANCE_K: Final = 1e-9
PERIODIC_STEP_K: Final = 0.1
ON_CHANGE_STEP_K: Final = 0.2
REPORT_INTERVAL_S: Final = 300.0
PERIODIC_AGE_FACTOR: Final = 3.0
SILENCE_LIMIT_S: Final = 24 * 3600.0
MAX_SILENCE_LIMIT_S: Final = 7 * 24 * 3600.0
DECAY_START_S: Final = 12 * 3600.0
ALIVE_DECAY_START_S: Final = 3 * 3600.0
ALIVE_DECAY_END_S: Final = 8 * 3600.0
CROSSCHECK_THRESHOLD_K: Final = 1.5
CROSSCHECK_SUSTAIN_S: Final = 2 * 3600.0
CROSSCHECK_TAU_S: Final = 24 * 3600.0
DIRECT_HEATING_MODE: Final = 1
DEFAULT_PLAN_RULE_MAX_K: Final = 1.0
PLAN_RULE_MAX_K: Final = 1.5
HEAT_OPERATING_MODE: Final = 0
MAX_UPPER_LIMIT_K: Final = 15.0
RELAXED_HZ: Final = 21.0
TCAP_RELAXED_HZ: Final = 36.0
TCAP_BELOW_C: Final = 5.0
COLD_FLOOR_AT_C: Final = 4.0
FLOOR_STOP_K: Final = 1.5
LATE_RAISE_AT_K: Final = 1.75
MAX_RAMP_RESTARTS: Final = 7
FALLBACK_AFTER_S: Final = 5 * 3600.0
_WEEK_S: Final = 604_800.0
_DAY_S: Final = 86_400.0
_HOUR_S: Final = 3600.0


def _check(condition: bool, message: str) -> None:
    """Raise ``ValueError(message)`` unless ``condition`` holds."""
    if not condition:
        raise ValueError(message)


def linear_ramp(value: float | None, full_until: float, zero_from: float) -> float:
    """Return 1 up to ``full_until``, 0 from ``zero_from`` and linear in between.

    ``None`` (unknown) counts as full; with ``zero_from <= full_until`` the ramp is a
    step at ``full_until``.
    """
    if value is None or value <= full_until:
        return 1.0
    if value >= zero_from:
        return 0.0
    return max(0.0, min(1.0, (zero_from - value) / (zero_from - full_until)))


@dataclass(frozen=True, slots=True)
class RoomFeedbackConfig:
    """PI room feedback on the water setpoint (the settings are described on the fields)."""

    kp: float = setting(2.0, ge=0.0, le=6.0, unit="K/K", doc="PI gain (K water per K room).")
    ti_s: float = setting(
        6 * 3600.0,
        ge=0.0,
        le=_DAY_S,
        unit="s",
        doc="Integral time (0 disables the integral part).",
    )
    output_limit_k: float = setting(
        3.0,
        ge=0.0,
        le=5.0,
        unit="K",
        doc=(
            "Clamp of the feedback (K water): how far it may lower the water, and how far "
            "it may raise it while no upper limit is set."
        ),
    )
    upper_limit_k: float | None = setting(
        None,
        ge=0.0,
        le=MAX_UPPER_LIMIT_K,
        unit="K",
        doc=(
            "How far the feedback may raise the water (K); unset takes the feedback "
            "clamp. The integrator's upper clamp scales with it."
        ),
    )
    integral_limit_k: float = setting(
        3.0,
        ge=0.0,
        le=5.0,
        unit="K",
        doc="Clamp of the feedback's integrator (±, K water); at most the feedback clamp.",
    )
    max_integration_step_s: float = setting(
        300.0,
        gt=0.0,
        le=_HOUR_S,
        unit="s",
        doc=(
            "Longest interval integrated in one tick, so a gap in ticks never produces "
            "a jump in the integrator."
        ),
    )
    held_step_max_k: float = setting(
        0.4,
        ge=0.0,
        le=5.0,
        unit="K",
        doc=(
            "Largest sensor-step part (kp times the room sensor's step) of the offset held "
            "over the curve while the room value is not trusted."
        ),
    )
    go_live_reset_after_s: float = setting(
        6 * _HOUR_S,
        ge=0.0,
        le=30 * _DAY_S,
        unit="s",
        doc=(
            "The integrator starts at 0 when ovenbird takes control again (go-live) after "
            "shadow or off (always), or after a pause, a foreign-writer hold or a missing "
            "adapter at least this long (0: never after those); a refusal never resets it."
        ),
    )
    trend_td_s: float = setting(
        0.0,
        ge=0.0,
        le=8 * _HOUR_S,
        unit="s",
        doc=(
            "Derivative time of the room trend term (0: off): the feedback adds kp times "
            "minus this time times the measured room's slope, so a falling room raises "
            "the water before the error grows and a rising one lowers it earlier."
        ),
    )
    trend_fast_s: float = setting(
        1800.0,
        gt=0.0,
        le=6 * _HOUR_S,
        unit="s",
        doc="Time constant of the fast room filter of the trend term (below the slow one).",
    )
    trend_slow_s: float = setting(
        5400.0,
        gt=0.0,
        le=12 * _HOUR_S,
        unit="s",
        doc=(
            "Time constant of the slow room filter of the trend term; the slope is the "
            "difference of the two filters over the difference of their time constants."
        ),
    )
    trend_limit_k: float = setting(
        0.3,
        ge=0.0,
        le=1.0,
        unit="K",
        doc="Clamp of the trend term (±, K room) before the gain.",
    )

    def __post_init__(self) -> None:
        """Validate the gains and limits."""
        check_settings(self)
        _check(
            self.integral_limit_k <= self.output_limit_k,
            "integral limit must be in [0, output_limit_k]",
        )
        _check(
            self.trend_fast_s < self.trend_slow_s,
            "the trend's fast time constant must be below its slow one",
        )

    @property
    def trend_on(self) -> bool:
        """Whether the room trend term is on (a derivative time above 0)."""
        return self.trend_td_s > 0.0

    @property
    def ki_per_s(self) -> float:
        """Integrator gain in K water per (K room x second)."""
        return 0.0 if self.ti_s == 0.0 else self.kp / self.ti_s

    @property
    def high_k(self) -> float:
        """How far the feedback may raise the water (the upper limit, else the clamp)."""
        return self.output_limit_k if self.upper_limit_k is None else self.upper_limit_k

    @property
    def low_k(self) -> float:
        """How far the feedback may lower the water (the clamp)."""
        return self.output_limit_k

    @property
    def integral_high_k(self) -> float:
        """Upper clamp of the integrator: the integral limit scaled by ``high_k / low_k``.

        The integrator holds the steady part of the correction, so a larger upper limit
        is only reachable at rest when its clamp grows with it; with the default
        (no upper limit) this is ``integral_limit_k``. Zero when the clamp is zero.
        """
        if self.upper_limit_k is None:
            return self.integral_limit_k
        if self.output_limit_k == 0.0:
            return 0.0
        return self.integral_limit_k * self.upper_limit_k / self.output_limit_k

    @property
    def integral_low_k(self) -> float:
        """Lower clamp of the integrator (magnitude): ``integral_limit_k``."""
        return self.integral_limit_k

    def clamp_output(self, value: float) -> float:
        """Clamp a feedback output to ``[-low_k, high_k]``."""
        return min(max(value, -self.low_k), self.high_k)

    def clamp_integral(self, value: float) -> float:
        """Clamp an integrator value to ``[-integral_low_k, integral_high_k]``."""
        return min(max(value, -self.integral_low_k), self.integral_high_k)


@dataclass(frozen=True, slots=True)
class RoomSensorProfile:
    """How the room sensor reports and how a held value is guarded.

    The settings are described on the fields. The liveness signals and the
    cross-check confirm the room value; the decay settings shape the stuck-warm rule
    (see the module docstring).
    """

    kind: RoomProfile = setting(
        RoomProfile.PERIODIC,
        doc=(
            "How the room sensor reports: ``periodic`` (default; on a schedule or with a "
            "heartbeat, stale after ``max(1800 s, 3 x report interval)``) or "
            "``on_change`` (only when the value moves by one step; held while the device "
            "is alive and the source link is up, up to the silence limit)."
        ),
    )
    step_k: float | None = setting(
        None,
        gt=0.0,
        le=2.0,
        unit="K",
        doc="The sensor's step; unset takes 0.1 K (``periodic``) or 0.2 K (``on_change``).",
    )
    report_interval_s: float = setting(
        REPORT_INTERVAL_S,
        ge=10.0,
        le=_DAY_S,
        unit="s",
        doc="Report or heartbeat interval of a ``periodic`` sensor.",
    )
    silence_limit_s: float = setting(
        SILENCE_LIMIT_S,
        ge=HA_MAX_AGE_S,
        le=MAX_SILENCE_LIMIT_S,
        unit="s",
        doc="An ``on_change`` value without any proof of life for this long is stale.",
    )
    liveness: tuple[SignalId, ...] = setting(
        (),
        doc=(
            "Sibling signals of the room sensor's device whose reports prove it alive "
            "(``ha/<entity_id>`` or an MQTT input's signal)."
        ),
    )
    crosscheck: SignalId | None = setting(
        None,
        doc=(
            "Optional plausibility cross-check of the room value (e.g. "
            "``main/Room_Thermostat_Temp``): a disagreement of more than 1.5 K after a "
            "slowly learned offset for 2 h switches the room feedback off."
        ),
    )
    decay_start_s: float = setting(
        DECAY_START_S,
        ge=0.0,
        le=_WEEK_S,
        unit="s",
        doc=(
            "Held time (no value change) from which the cooling feedback authority "
            "decays (linearly to zero at the silence limit)."
        ),
    )
    alive_decay_start_s: float = setting(
        ALIVE_DECAY_START_S,
        ge=0.0,
        le=_WEEK_S,
        unit="s",
        doc="Proof-of-life age from which the cooling feedback authority decays.",
    )
    alive_decay_end_s: float = setting(
        ALIVE_DECAY_END_S,
        gt=0.0,
        le=_WEEK_S,
        unit="s",
        doc="Proof-of-life age at which the cooling feedback authority reaches zero.",
    )
    crosscheck_threshold_k: float = setting(
        CROSSCHECK_THRESHOLD_K,
        gt=0.0,
        le=10.0,
        unit="K",
        doc="Disagreement (after the learned offset) that counts as implausible.",
    )
    crosscheck_sustain_s: float = setting(
        CROSSCHECK_SUSTAIN_S,
        ge=0.0,
        le=_DAY_S,
        unit="s",
        doc="How long the disagreement must last.",
    )
    crosscheck_tau_s: float = setting(
        CROSSCHECK_TAU_S,
        gt=0.0,
        le=_WEEK_S,
        unit="s",
        doc="Time constant of the learned offset between the two signals.",
    )

    def __post_init__(self) -> None:
        """Validate the profile."""
        object.__setattr__(self, "kind", RoomProfile(self.kind))
        check_settings(self)
        _check(
            self.alive_decay_start_s < self.alive_decay_end_s,
            "alive_decay_start_s must be non-negative and below alive_decay_end_s",
        )

    @property
    def quantum_k(self) -> float:
        """The sensor's step (the profile's default when not set)."""
        if self.step_k is not None:
            return self.step_k
        return ON_CHANGE_STEP_K if self.kind is RoomProfile.ON_CHANGE else PERIODIC_STEP_K

    @property
    def held(self) -> bool:
        """Whether a value is held between reports (``on_change``)."""
        return self.kind is RoomProfile.ON_CHANGE

    @property
    def max_age_s(self) -> float:
        """Age at which the value is stale while the source link is up."""
        if self.held:
            return self.silence_limit_s
        return max(HA_MAX_AGE_S, PERIODIC_AGE_FACTOR * self.report_interval_s)

    def policy(self, base: StalenessPolicy, signal: SignalId) -> StalenessPolicy:
        """Return ``base`` with this profile's staleness rule for ``signal``.

        ``periodic``: a per-signal maximum age of ``max(1800 s, 3 x interval)``.
        ``on_change``: the silence limit, applied only while the source link is up
        (the source default otherwise). Liveness signals confirm the value in both.
        """
        policy = (
            base.with_held(signal, self.silence_limit_s)
            if self.held
            else base.with_override(signal, self.max_age_s)
        )
        return policy.with_liveness(signal, self.liveness) if self.liveness else policy

    def authority(self, held_s: float | None, alive_s: float | None = None) -> float:
        """Share of the cooling feedback allowed for a value held ``held_s``, alive ``alive_s``.

        The smaller of a ramp on the proof-of-life age (full up to
        :attr:`alive_decay_start_s`, zero from :attr:`alive_decay_end_s`) and a ramp on
        the held time (full up to :attr:`decay_start_s`, zero at the silence limit);
        always full for a ``periodic`` sensor. Unknown ages count as full.
        """
        if not self.held:
            return 1.0
        alive = linear_ramp(alive_s, self.alive_decay_start_s, self.alive_decay_end_s)
        held = linear_ramp(held_s, self.decay_start_s, self.silence_limit_s)
        return min(alive, held)


@dataclass(frozen=True, slots=True)
class RoomFallbackConfig:
    """The pump's own room thermostat as the room input after a long silence (off unless set).

    After HeishaMoNR's room input selector: once the room sensor has given no trusted
    value (fresh and plausible) for ``after_s``, the room feedback uses ``signal`` (the
    remote control's ``main/Room_Thermostat_Temp``), but only while that value is
    fresh, a finite number inside ``plausible_min_c`` .. ``plausible_max_c`` (a zone
    without a thermostat reports a constant such as -128 or -78) and changed within
    ``max_held_s`` (a constant default never moves). When the cross-check watches the
    same signal and has learned its offset to the room sensor, that offset is taken
    off. The fallback counts as reduced trust: wood-stove detection and the pump
    power-off never act on it, and a plan slice stays paused. The room sensor takes
    over again at its first trusted value. The settings are described on the fields.
    """

    signal: SignalId = setting(
        HeishaSignal.ROOM_THERMOSTAT_TEMP,
        doc="The pump's room thermostat used as the fallback room input.",
    )
    after_s: float = setting(
        FALLBACK_AFTER_S,
        ge=3600.0,
        le=2 * _DAY_S,
        unit="s",
        doc="How long the room sensor must have given no trusted value before the fallback.",
    )
    plausible_min_c: float = setting(
        5.0,
        ge=-10.0,
        le=15.0,
        unit="°C",
        doc="A thermostat value below this is implausible (not used).",
    )
    plausible_max_c: float = setting(
        35.0,
        ge=25.0,
        le=50.0,
        unit="°C",
        doc="A thermostat value above this is implausible (not used).",
    )
    max_held_s: float = setting(
        _DAY_S,
        ge=_HOUR_S,
        le=_WEEK_S,
        unit="s",
        doc="A thermostat value unchanged for this long is not used (a constant default).",
    )
    step_k: float = setting(
        1.0,
        gt=0.0,
        le=2.0,
        unit="K",
        doc="The thermostat's step (the pump reports whole degrees).",
    )

    def __post_init__(self) -> None:
        """Validate the limits."""
        check_settings(self)


@dataclass(frozen=True, slots=True)
class StartRampConfig:
    """Gentle start after a compressor start.

    For ``hold_s`` seconds of non-defrost run time after a detected start, the
    setpoint is capped just under the outlet temperature (``below_outlet_k``) so
    the compressor stays near its minimum modulation, but the cap never drops
    below ``curve - max_below_curve_k``. The first cap waits ``settle_s`` of run
    time: right after a start the outlet still reads the cold loop and surges
    several kelvin within the first minute, so a cap taken then lands far below
    the surging outlet and the pump stops the compressor at once. A compressor
    stop under the cap undoes the ramp without waiting for the dwell. Afterwards the cap rises by
    ``release_k_per_h`` until it no longer limits the setpoint. The cap never
    decreases during a ramp, so a defrost (outlet drops) never ramps the setpoint
    down; the ramp clock pauses during defrost. The ramp's first cap ignores the
    dwell time (a start is a pump event, not a setpoint whim); later ramp changes
    wait ``ramp_dwell_s``. The settings are described on the fields.

    **Frequency-based restart** (``restart``, off by default, after HeishaMoNR's
    SoftStart): when the hold phase ends while the compressor still runs above its
    relaxed frequency (``relaxed_hz``; a T-CAP unit below ``tcap_below_c`` outside uses
    ``tcap_hz``), the hold starts again, at most ``max_restarts`` times per run. The
    compressor has not settled to its minimum modulation yet, so the cap keeps
    tracking the outlet instead of releasing.
    """

    enabled: bool = setting(True, doc="Start ramp after a compressor start.")
    restart: bool = setting(
        False,
        doc=(
            "Restart the hold phase while the compressor still runs above its relaxed "
            "frequency when the hold ends (HeishaMoNR SoftStart)."
        ),
    )
    relaxed_hz: float = setting(
        RELAXED_HZ,
        ge=10.0,
        le=60.0,
        unit="Hz",
        doc="Compressor frequency above which the hold restarts.",
    )
    tcap: bool = setting(
        False,
        doc=(
            "The pump is a high-capacity T-CAP unit: below the T-CAP outside limit it "
            "relaxes at a higher frequency."
        ),
    )
    tcap_hz: float = setting(
        TCAP_RELAXED_HZ,
        ge=10.0,
        le=80.0,
        unit="Hz",
        doc="Relaxed frequency of a T-CAP unit below the T-CAP outside limit.",
    )
    tcap_below_c: float = setting(
        TCAP_BELOW_C,
        ge=-15.0,
        le=15.0,
        unit="°C",
        doc="Outside temperature below which a T-CAP unit uses its own relaxed frequency.",
    )
    max_restarts: int = setting(
        MAX_RAMP_RESTARTS,
        ge=1,
        le=20,
        doc="Most restarts of the hold phase per compressor run.",
    )
    hold_s: float = setting(
        15 * 60.0,
        ge=0.0,
        le=_HOUR_S,
        unit="s",
        doc="Tracking phase length in non-defrost run seconds.",
    )
    settle_s: float = setting(
        120.0,
        ge=0.0,
        le=600.0,
        unit="s",
        doc="Run seconds after a start before the first cap, while the outlet surges.",
    )
    below_outlet_k: float = setting(
        1.0, ge=0.0, lt=2.0, unit="K", doc="Distance of the cap below the outlet temperature."
    )
    max_below_curve_k: float = setting(
        5.0, ge=0.0, le=10.0, unit="K", doc="Lowest cap relative to the curve."
    )
    release_k_per_h: float = setting(
        4.0, ge=1.0, le=12.0, unit="K/h", doc="Rise rate of the cap after the tracking phase."
    )

    def __post_init__(self) -> None:
        """Validate the ramp parameters."""
        check_settings(self)

    def threshold_hz(self, outside_c: float | None) -> float:
        """Return the relaxed frequency at the pump's outside temperature ``outside_c``.

        A T-CAP unit uses ``tcap_hz`` below ``tcap_below_c`` and while the outside
        temperature is unknown (as HeishaMoNR does).
        """
        if self.tcap and (outside_c is None or outside_c < self.tcap_below_c):
            return self.tcap_hz
        return self.relaxed_hz


class FloorStopMode(StrEnum):
    """What the floor-stop rule does with a decrease that would stop the compressor.

    ``off`` (default): nothing, not even recorded; ``shadow``: the decision is
    unchanged, the record says what the rule would have done; ``on``: such a decrease
    is held (``floor_hold``) unless it is a deliberate stop (``deliberate_stop``).
    """

    OFF = "off"
    SHADOW = "shadow"
    ON = "on"


class CyclingRaise(StrEnum):
    """How the cycling floor raises and releases the setpoint around a compressor start.

    ``legacy`` (default): inside the minimum-run window the setpoint is kept at or above
    ``outlet - stop_delta_k + margin_k``, and when the window ends the floor falls away
    at once. ``late``: the floor raises only once the outlet reaches ``late_raise_at_k``
    above the setpoint (the pump lowers its own frequency first), the run's first
    floor-to-floor flip of the compressor starts a new window, and after the window the
    setpoint comes down in 1 K steps (see :func:`~ovenbird_core.control.terms.late_floor`).
    """

    LEGACY = "legacy"
    LATE = "late"


@dataclass(frozen=True, slots=True)
class CyclingConfig:
    """Protection against the pump's own stop rule.

    The pump stops when ``outlet >= setpoint + stop_delta_k`` for about three
    minutes. Within ``min_run_s`` of a detected start, the setpoint is kept at or
    above ``outlet - stop_delta_k + margin_k`` (bypassing deadband and dwell), but
    never more than ``max_raise_k`` above the unconstrained setpoint. A decrease
    inside the window must leave ``decrease_headroom_k`` more room than a raise,
    so the outlet's 0.25-0.5 K jitter cannot flip the setpoint between the two.
    This is an approximation: the rule's timer and the firmware's exact hysteresis
    are not observable, so the margins stand in for both.

    **Floor stop** (``floor_stop``, off by default): at a frequency floor
    (:func:`~ovenbird_core.pumpmodel.frequency_regime` with :attr:`floors`) the pump
    cannot modulate down, so a decrease that brings the setpoint more than
    ``stop_delta_k - margin_k`` under the outlet stops the compressor.
    Such a decrease is held unless the continuous setpoint lies at least
    ``floor_stop_k`` below the current one, or the room is above its target and still
    rising (see :func:`~ovenbird_core.control.stages.floor_stop`).

    **Late raise** (``raise_mode`` ``late``, off by default): inside the window the
    setpoint is raised only when the outlet lies more than ``late_raise_at_k`` above it,
    and then to at least ``outlet - stop_delta_k + margin_k``; the run's first flip of
    the compressor from the mild to the cold frequency floor starts a new window; after
    the window the setpoint comes down at most 1 K per ``ramp_dwell_s`` and, for
    ``release_max_s`` and while the room has not been above its target in the release,
    not below ``outlet - stop_delta_k + margin_k`` (and it is still raised as in the
    window, but not within ``ramp_dwell_s`` of a step); past ``release_max_s`` the steps
    go on without that guard until the calculated setpoint needs no floor. With the
    late raise ``late_raise_at_k`` must lie below ``stop_delta_k``. The settings are
    described on the fields.
    """

    enabled: bool = setting(True, doc="Protection against the pump's stop rule early in a run.")
    min_run_s: float = setting(
        30 * 60.0, ge=0.0, le=_HOUR_S, unit="s", doc="Minimum-run window after a start."
    )
    stop_delta_k: float = setting(
        2.0, gt=0.0, le=10.0, unit="K", doc="Overshoot at which the pump stops."
    )
    margin_k: float = setting(
        0.5,
        ge=0.0,
        le=10.0,
        unit="K",
        doc="Safety margin below that overshoot (below ``stop_delta_k``).",
    )
    max_raise_k: float = setting(
        3.0, ge=0.0, le=10.0, unit="K", doc="Largest raise above the unconstrained setpoint."
    )
    decrease_headroom_k: float = setting(
        0.5, ge=0.0, le=5.0, unit="K", doc="Extra distance to the floor a decrease must keep."
    )
    floor_stop: FloorStopMode = setting(
        FloorStopMode.OFF,
        doc=(
            "At a compressor frequency floor, hold a decrease that would meet the pump's "
            "stop rule unless it is a deliberate stop: ``off`` (default), ``shadow`` "
            "(record only) or ``on``."
        ),
    )
    floor_stop_k: float = setting(
        FLOOR_STOP_K,
        ge=0.5,
        le=5.0,
        unit="K",
        doc=(
            "A decrease at a frequency floor stops the compressor deliberately when the "
            "continuous setpoint lies at least this far below the current setpoint."
        ),
    )
    floor_mild_hz: float = setting(
        RELAXED_HZ,
        ge=10.0,
        le=60.0,
        unit="Hz",
        doc="Highest compressor frequency that counts as the mild-weather floor.",
    )
    floor_cold_hz: float = setting(
        TCAP_RELAXED_HZ,
        ge=10.0,
        le=80.0,
        unit="Hz",
        doc="Highest compressor frequency that counts as the cold-weather floor.",
    )
    floor_cold_at_c: float = setting(
        COLD_FLOOR_AT_C,
        ge=-15.0,
        le=15.0,
        unit="°C",
        doc="Pump outside reading at or below which the cold-weather floor applies.",
    )
    floor_mild_at_c: float = setting(
        TCAP_BELOW_C,
        ge=-15.0,
        le=20.0,
        unit="°C",
        doc=(
            "Pump outside reading at or above which the mild-weather floor applies (in "
            "between, the previous one holds)."
        ),
    )
    raise_mode: CyclingRaise = setting(
        CyclingRaise.LEGACY,
        doc=(
            "How the cycling floor raises and releases the setpoint: ``legacy`` (default) "
            "or ``late`` (raise only near the stop rule, release in 1 K steps, a new "
            "window on the run's first flip to the cold frequency floor)."
        ),
    )
    late_raise_at_k: float = setting(
        LATE_RAISE_AT_K,
        ge=1.5,
        lt=2.0,
        unit="K",
        doc=(
            "With the late raise, the outlet lies more than this far above the setpoint "
            "before the cycling floor raises it (below ``stop_delta_k``)."
        ),
    )
    release_max_s: float = setting(
        30 * 60.0,
        ge=0.0,
        le=2 * _HOUR_S,
        unit="s",
        doc=(
            "With the late raise, how long the stepped release after the minimum-run "
            "window keeps the outlet guard; past it the release steps on 1 K per ramp "
            "dwell (0: no release)."
        ),
    )

    def __post_init__(self) -> None:
        """Validate the cycling parameters."""
        check_settings(self)
        _check(self.margin_k < self.stop_delta_k, "margin_k must be in [0, stop_delta_k)")
        _check(
            self.floor_mild_hz <= self.floor_cold_hz,
            "the mild frequency floor must not lie above the cold one",
        )
        _check(
            self.floor_cold_at_c < self.floor_mild_at_c,
            "the cold floor's outside reading must lie below the mild floor's",
        )
        _check(
            not self.late or self.late_raise_at_k < self.stop_delta_k,
            "with the late raise, late_raise_at_k must lie below stop_delta_k",
        )

    @property
    def floor_stop_on(self) -> bool:
        """Whether the floor-stop rule runs (``shadow`` or ``on``)."""
        return self.floor_stop is not FloorStopMode.OFF

    @property
    def late(self) -> bool:
        """Whether the cycling floor raises late and releases in steps."""
        return self.raise_mode is CyclingRaise.LATE

    @property
    def tracks_regime(self) -> bool:
        """Whether the controller follows the compressor's frequency regime."""
        return self.floor_stop_on or self.late

    @property
    def hold_k(self) -> float:
        """Outlet overshoot the floor leaves the setpoint: ``stop_delta_k - margin_k``."""
        return self.stop_delta_k - self.margin_k

    @property
    def floors(self) -> FrequencyFloors:
        """The pump's frequency floors."""
        return FrequencyFloors(
            self.floor_mild_hz, self.floor_cold_hz, self.floor_cold_at_c, self.floor_mild_at_c
        )


@dataclass(frozen=True, slots=True)
class SetpointStageConfig:
    """Rounding, deadband and dwell between the continuous and the issued setpoint.

    The integer setpoint keeps its value while the continuous one stays within
    ``0.5 + rounding_hysteresis_k`` of it. The settings are described on the fields.
    """

    rounding_hysteresis_k: float = setting(
        0.25,
        ge=0.0,
        lt=0.5,
        unit="K",
        doc="Hysteresis of the rounding to the integer setpoint.",
    )
    deadband_k: float = setting(
        1.0,
        ge=MIN_DEADBAND_K,
        le=3.0,
        unit="K",
        doc="Smallest worthwhile setpoint change.",
    )
    dwell_s: float = setting(
        15 * 60.0,
        ge=0.0,
        le=7200.0,
        unit="s",
        doc="Minimum time between setpoint changes.",
    )
    ramp_dwell_s: float = setting(
        3 * 60.0,
        ge=0.0,
        le=_HOUR_S,
        unit="s",
        doc="Minimum time between changes while a start ramp runs.",
    )

    def __post_init__(self) -> None:
        """Validate the stage parameters."""
        check_settings(self)

    @property
    def change_threshold_k(self) -> float:
        """Continuous distance from the issued setpoint at which it changes."""
        return max(self.deadband_k, 0.5 + self.rounding_hysteresis_k)


@dataclass(frozen=True, slots=True)
class PumpDutyConfig:
    """Optional ``max_pump_duty`` intent.

    The heat value applies while the compressor runs or defrosts and is never
    lowered then (a higher reported value is kept). The idle value applies once
    the compressor has been stopped for ``idle_delay_s``; idle circulation never
    stops. The settings are described on the fields.
    """

    heat: int = setting(
        159, ge=1, le=254, doc="Maximum pump duty while the compressor runs or defrosts."
    )
    idle: int = setting(102, ge=1, le=254, doc="Maximum pump duty while the compressor is idle.")
    idle_delay_s: float = setting(
        300.0,
        ge=0.0,
        le=_HOUR_S,
        unit="s",
        doc="Wait after a compressor stop before lowering the duty to the idle value.",
    )

    def __post_init__(self) -> None:
        """Validate the duty values."""
        check_settings(self)
        _check(self.idle <= self.heat, "pump duty must satisfy 1 <= idle <= heat <= 254")


@dataclass(frozen=True, slots=True)
class QuietWindow:
    """A daily window with a quiet-mode level (``end < start`` wraps midnight).

    Parameters
    ----------
    start, end
        Local start (inclusive) and end (exclusive) times.
    level
        Quiet mode level 1-3.
    """

    start: time
    end: time
    level: int

    def __post_init__(self) -> None:
        """Validate the level."""
        _check(1 <= self.level <= 3, "quiet level must be 1-3")

    def contains(self, moment: time) -> bool:
        """Whether local time ``moment`` falls in the window."""
        if self.start <= self.end:
            return self.start <= moment < self.end
        return moment >= self.start or moment < self.end


@dataclass(frozen=True, slots=True)
class QuietModeConfig:
    """Quiet-mode schedule hook (off unless configured).

    Parameters
    ----------
    windows
        Daily windows; the first match wins, level 0 outside all windows.
    timezone
        Setting, described on the field.
    """

    windows: tuple[QuietWindow, ...] = ()
    timezone: str = setting("UTC", doc="IANA zone of the quiet windows.")

    def __post_init__(self) -> None:
        """Validate the zone name."""
        ZoneInfo(self.timezone)

    def level_at(self, wall: datetime) -> int:
        """Return the scheduled quiet level at wall-clock time ``wall``."""
        local = wall.astimezone(ZoneInfo(self.timezone)).time()
        return next((w.level for w in self.windows if w.contains(local)), 0)


class QuietDefrost(StrEnum):
    """What quiet mode around a start does during a defrost."""

    KEEP = "keep"
    DEFAULT_LEVEL = "default_level"


@dataclass(frozen=True, slots=True)
class QuietStartConfig:
    """Quiet mode around a compressor start (off unless configured).

    Many units run the compressor at a high frequency for the first minutes of a run,
    whatever the setpoint, and only then settle. Quiet mode caps that frequency. Inside the
    window after a detected start the requested quiet level is the quieter (higher) of this
    level and the scheduled one; afterwards the schedule (level 0 outside its windows)
    applies again.

    With ``arm_before_start`` the level is also requested while the compressor is off, so
    the next run already starts quiet: a command sent after the start arrives a minute or
    more into the burst it is meant to cap. Arming applies only while the filtered outside
    temperature is at or above ``min_outside_c``, so a start on a cold night keeps full
    power; a start below the limit gets no quiet window either. A hot-water run releases
    the start level. During a defrost ``defrost`` decides: ``keep`` (default) keeps the
    level of the tick before the defrost; ``default_level`` asks for the scheduled level
    (level 0 outside the quiet windows) from the first tick that sees the defrost, as
    HeishaMoNR's quiet-mode add-on does, and the usual rule applies again after it. The
    settings are described on the fields.
    """

    duration_s: float = setting(
        600.0,
        ge=60.0,
        le=1800.0,
        unit="s",
        doc="How long after a compressor start quiet mode is requested.",
    )
    level: int = setting(3, ge=1, le=3, doc="Quiet level requested around a compressor start.")
    arm_before_start: bool = setting(
        True,
        doc="Request the level while the compressor is off, so the next start is already quiet.",
    )
    min_outside_c: float = setting(
        -5.0,
        ge=-25.0,
        le=15.0,
        unit="°C",
        doc="Below this filtered outside temperature no quiet mode is requested around a start.",
    )
    defrost: QuietDefrost = setting(
        QuietDefrost.KEEP,
        doc=(
            "Quiet level during a defrost: ``keep`` (default) keeps the level asked before "
            "it; ``default_level`` asks for the scheduled level (0 outside the quiet "
            "windows) while the pump defrosts."
        ),
    )

    def __post_init__(self) -> None:
        """Validate the window and the level."""
        object.__setattr__(self, "defrost", QuietDefrost(self.defrost))
        check_settings(self)


@dataclass(frozen=True, slots=True)
class SummerConfig:
    """Summer switch: no space heating while the slow outside mean is warm (off unless set).

    The mean is an exponential filter of the curve's outside temperature with time
    constant ``mean_tau_s`` (24 h by default: a full day and night, so one warm afternoon
    does not switch heating off while a warm spell does). The switch turns on once the
    mean is above ``off_c`` and the filter has run for ``mean_tau_s`` (a fresh start
    cannot switch off on its first sample), and off again below ``off_c -
    hysteresis_k``. While on, the water setpoint is the safety minimum and the room
    feedback is paused with its integrator held. The settings are described on the
    fields.
    """

    off_c: float = setting(
        18.0,
        ge=10.0,
        le=25.0,
        unit="°C",
        doc="Slow outside mean above which no space heating is requested.",
    )
    hysteresis_k: float = setting(
        2.0,
        ge=0.5,
        le=5.0,
        unit="K",
        doc="Heating resumes once the slow outside mean is this far below the limit.",
    )
    mean_tau_s: float = setting(
        _DAY_S,
        ge=6 * _HOUR_S,
        le=3 * _DAY_S,
        unit="s",
        doc="Time constant of the slow outside mean.",
    )

    def __post_init__(self) -> None:
        """Validate the limits."""
        check_settings(self)

    @property
    def on_c(self) -> float:
        """Slow outside mean below which heating resumes."""
        return self.off_c - self.hysteresis_k


@dataclass(frozen=True, slots=True)
class ForecastLeadConfig:
    """The forecast-effective outside temperature (off by default).

    The effective outside temperature blends the filtered measured value with the mean
    forecast air temperature over the next ``lead_h`` hours
    (:func:`~ovenbird_core.control.forecast.effective_outside`); while enabled, every
    decision record carries it (``outside_effective_*``). Nothing steers on it yet. The
    forecast is first corrected by its mean difference from the measured value over the
    last ``bias_window_h`` hours (at most the 24 h of forecast history the service reads).
    The settings are described on the fields.
    """

    enabled: bool = setting(
        False,
        doc="Compute the forecast-effective outside temperature and record it.",
    )
    lead_h: float = setting(
        6.0,
        ge=1.0,
        le=24.0,
        unit="h",
        doc="How far ahead the forecast is averaged.",
    )
    weight_now: float = setting(
        0.3,
        ge=0.0,
        le=1.0,
        doc="Weight of the measured outside temperature in the blend (0: forecast only).",
    )
    max_disagreement_k: float = setting(
        3.0,
        ge=0.5,
        le=10.0,
        unit="K",
        doc="The measured value is used when the forecast for now differs from it by more.",
    )
    max_age_s: float = setting(
        6 * _HOUR_S,
        ge=_HOUR_S,
        le=2 * _DAY_S,
        unit="s",
        doc="The measured value is used when the newest forecast is older than this.",
    )
    bias_window_h: float = setting(
        24.0,
        ge=0.0,
        le=24.0,
        unit="h",
        doc=(
            "Hours back over which the forecast is corrected by its mean difference from "
            "the measured outside temperature (0: no correction)."
        ),
    )
    max_bias_k: float = setting(
        3.0,
        ge=0.5,
        le=10.0,
        unit="K",
        doc=(
            "The measured value is used when that correction is larger than this (a broken "
            "sensor or forecast, not an offset)."
        ),
    )

    def __post_init__(self) -> None:
        """Validate the limits."""
        check_settings(self)


@dataclass(frozen=True, slots=True)
class HouseCurveConfig:
    """The house curve (off by default; see :mod:`ovenbird_core.control.housecurve`).

    The parameters are the approved ones: written by the approval (and its rollback)
    through the normal configuration path. The settings are described on the fields.
    """

    mode: HouseCurveMode = setting(
        HouseCurveMode.OFF,
        doc=(
            "``off`` (default): nothing is computed; ``advise``: the house curve is "
            "computed and recorded with every decision, without any effect; ``on``: it "
            "replaces the heating curve's value while its approved parameters are valid."
        ),
    )
    h_w_per_k: float | None = setting(
        None,
        ge=H_RANGE_W_PER_K[0],
        le=H_RANGE_W_PER_K[1],
        unit="W/K",
        doc="Approved heat loss per kelvin between the room target and the outside.",
    )
    g_w: float | None = setting(
        None,
        ge=G_RANGE_W[0],
        le=G_RANGE_W[1],
        unit="W",
        doc="Approved free gains (heat the house gets without the heating).",
    )
    sun_w_per_wm2: float | None = setting(
        None,
        ge=SUN_RANGE_W_PER_WM2[0],
        le=SUN_RANGE_W_PER_WM2[1],
        unit="m²",
        doc=(
            "Approved gain of the sun: W per W/m² of irradiance, an effective window area "
            "(used only with the sun switched on)."
        ),
    )
    k_w_per_k: float | None = setting(
        None,
        ge=K_RANGE_W_PER_K[0],
        le=K_RANGE_W_PER_K[1],
        unit="W/K",
        doc="Approved emitter of the floor (W per K of mean water above the room).",
    )
    flow_lpm: float | None = setting(
        None,
        ge=FLOW_RANGE_LPM[0],
        le=FLOW_RANGE_LPM[1],
        unit="l/min",
        doc=(
            "The calibration's water flow: the emitter's temperature drop uses it until a "
            "live flow was seen during a compressor run."
        ),
    )
    flow_min_lpm: float = setting(
        10.0,
        ge=FLOW_RANGE_LPM[0],
        le=FLOW_RANGE_LPM[1],
        unit="l/min",
        doc="Lowest live flow the emitter's temperature drop uses (the calibrated range).",
    )
    flow_max_lpm: float = setting(
        40.0,
        ge=FLOW_RANGE_LPM[0],
        le=FLOW_RANGE_LPM[1],
        unit="l/min",
        doc="Highest live flow the emitter's temperature drop uses (the calibrated range).",
    )
    c_full_k: float | None = setting(
        None,
        ge=C_RANGE_K[0],
        le=C_RANGE_K[1],
        unit="K",
        doc="Approved cycling calibration at and above the full-load heat.",
    )
    c_cycle_k: float | None = setting(
        None,
        ge=C_RANGE_K[0],
        le=C_RANGE_K[1],
        unit="K",
        doc="Approved extra cycling calibration at no load (linear to 0 at the full load).",
    )
    q_full_w: float = setting(
        4000.0,
        ge=Q_FULL_RANGE_W[0],
        le=Q_FULL_RANGE_W[1],
        unit="W",
        doc="Heat from which the pump no longer cycles (the cycling calibration's hinge).",
    )
    candidate_id: str | None = setting(
        None, doc="The approved candidate the parameters came from (informational)."
    )
    max_deviation_k: float = setting(
        3.0,
        ge=0.0,
        le=10.0,
        unit="K",
        doc="Largest distance of the house curve from the configured heating curve.",
    )
    integral_limit_k: float = setting(
        1.5,
        ge=0.0,
        le=5.0,
        unit="K",
        doc=(
            "Clamp of the room feedback's integrator while the house curve drives the "
            "water (instead of the feedback's own; at most the feedback clamp)."
        ),
    )
    target_rate_k_per_h: float = setting(
        1.0,
        ge=0.1,
        le=10.0,
        unit="K/h",
        doc=(
            "How fast the room target the house curve follows may change: a target step "
            "reaches the house curve at this rate (the room feedback answers it at once)."
        ),
    )
    use_sun: bool = setting(
        False,
        doc="Take the forecast sun's gain off the heat loss (locked until evaluated).",
    )

    def __post_init__(self) -> None:
        """Validate the mode, the ranges and the flow range's order."""
        object.__setattr__(self, "mode", HouseCurveMode(self.mode))
        check_settings(self)
        _check(
            self.flow_min_lpm <= self.flow_max_lpm,
            "the house curve's lowest flow must not exceed its highest",
        )

    def _required(self) -> tuple[float | None, ...]:
        """Return the parameters every house curve needs (the sun's only with ``use_sun``)."""
        values = (
            self.h_w_per_k,
            self.g_w,
            self.k_w_per_k,
            self.flow_lpm,
            self.c_full_k,
            self.c_cycle_k,
        )
        return (*values, self.sun_w_per_wm2) if self.use_sun else values

    @property
    def partial(self) -> bool:
        """Whether some, but not all, of the needed parameters are set."""
        given = [value is not None for value in self._required()]
        return any(given) and not all(given)

    def flow_in_use(self, live_lpm: float | None) -> tuple[float | None, FlowSource | None]:
        """Return the flow the emitter's temperature drop uses, and where it came from.

        The live flow clamped to ``[flow_min_lpm, flow_max_lpm]``, else the calibration's
        reference flow (``None`` without one).
        """
        if live_lpm is not None:
            return min(max(live_lpm, self.flow_min_lpm), self.flow_max_lpm), FlowSource.LIVE
        if self.flow_lpm is None:
            return None, None
        return self.flow_lpm, FlowSource.REFERENCE

    def params(self, flow_lpm: float | None = None) -> HouseCurveParams | None:
        """Return the approved parameters at a flow, ``None`` while a needed one is not set.

        Parameters
        ----------
        flow_lpm
            The flow to use (``None``: the calibration's reference flow).
        """
        h, g, k, c_full, c_cycle = (
            self.h_w_per_k,
            self.g_w,
            self.k_w_per_k,
            self.c_full_k,
            self.c_cycle_k,
        )
        if h is None or g is None or k is None or c_full is None or c_cycle is None:
            return None
        if self.flow_lpm is None or (self.use_sun and self.sun_w_per_wm2 is None):
            return None
        return HouseCurveParams(
            h_w_per_k=h,
            g_w=g,
            k_w_per_k=k,
            flow_lpm=self.flow_lpm if flow_lpm is None else flow_lpm,
            c_full_k=c_full,
            c_cycle_k=c_cycle,
            q_full_w=self.q_full_w,
            sun_w_per_wm2=self.sun_w_per_wm2 or 0.0,
            use_sun=self.use_sun,
        )


def default_curve(emitter: EmitterType) -> HeatingCurve:
    """Return the preset heating curve for ``emitter``.

    The mixed curve is a typical low-temperature curve for underfloor heating with
    some radiators, as a weather-dependent curve is often set (about 34 °C at 0 °C and
    25 °C at 15 °C), extended to -10 °C with a flatter cold end.
    """
    match emitter:
        case EmitterType.SCREED_FLOOR:
            return HeatingCurve.of((-10.0, 36.0), (0.0, 31.0), (15.0, 24.0))
        case EmitterType.RADIATORS:
            return HeatingCurve.of((-10.0, 50.0), (0.0, 43.0), (15.0, 30.0))
        case EmitterType.MIXED:
            return HeatingCurve.of((-10.0, 39.0), (0.0, 34.0), (15.0, 25.0))


DEFAULT_OUTSIDE_MAX_AGE_S: Final = 1800.0
DEFAULT_OUTSIDE_PLAUSIBLE_MIN_C: Final = -40.0
DEFAULT_OUTSIDE_PLAUSIBLE_MAX_C: Final = 50.0
DEFAULT_OUTSIDE_MAX_DEVIATION_K: Final = 10.0


@dataclass(frozen=True, slots=True)
class OutsideSource:
    """Another outside thermometer for the heating curve than the pump's own sensor.

    Only the weather-dependent base (the curve term, through the outside filter) and
    what depends on the filtered value (the plan) use it. The safety envelope keeps
    the pump's ``main/Outside_Temp``: the HeishaMon fallback rule knows only that
    sensor. While the chosen signal is missing, not fresh or older than
    ``max_age_s``, not a finite number, outside ``plausible_min_c`` ..
    ``plausible_max_c``, or more than ``max_deviation_k`` from the pump's fresh
    reading, the curve falls back to the pump's sensor and its note says why: one
    bad sample never enters the outside filter.

    Parameters
    ----------
    signal
        Signal id of the thermometer (``ha/<entity_id>`` or an MQTT input's signal).
    max_age_s
        A value older than this is stale.
    plausible_min_c, plausible_max_c
        A value outside this range is implausible.
    max_deviation_k
        A value further than this from the pump's own reading is not used.
    """

    signal: SignalId = field(
        metadata=setting_metadata(
            doc=(
                "Outside thermometer for the heating curve (``ha/<entity_id>`` or an MQTT "
                "input's signal); unset uses the pump's sensor."
            )
        )
    )
    max_age_s: float = setting(
        DEFAULT_OUTSIDE_MAX_AGE_S,
        ge=300.0,
        le=86_400.0,
        unit="s",
        doc="A value of the outside thermometer older than this is stale (the pump's is used).",
    )
    plausible_min_c: float = setting(
        DEFAULT_OUTSIDE_PLAUSIBLE_MIN_C,
        ge=-60.0,
        le=0.0,
        unit="°C",
        doc="A value of the outside thermometer below this is implausible (the pump's is used).",
    )
    plausible_max_c: float = setting(
        DEFAULT_OUTSIDE_PLAUSIBLE_MAX_C,
        ge=20.0,
        le=70.0,
        unit="°C",
        doc="A value of the outside thermometer above this is implausible (the pump's is used).",
    )
    max_deviation_k: float = setting(
        DEFAULT_OUTSIDE_MAX_DEVIATION_K,
        ge=2.0,
        le=50.0,
        unit="K",
        doc=(
            "A value of the outside thermometer further than this from the pump's own "
            "outside sensor is not used (the pump's is used)."
        ),
    )

    def __post_init__(self) -> None:
        """Validate the limits and the signal."""
        check_settings(self)
        _check(bool(str(self.signal)), "the outside sensor needs a signal id")


@dataclass(frozen=True, slots=True)
class OvenbirdConfig:
    """Complete configuration of the ovenbird controller.

    Build one with :meth:`preset` and override fields as needed.

    Parameters
    ----------
    emitter
        Emitter type the preset was made for.
    curve
        Heating curve.
    safety
        Safety envelope.
    weather_compensation, fixed_water_c
        Weather-dependent control (WAR): the base water temperature follows
        ``curve``; off, it is ``fixed_water_c`` at every outside temperature.
    comfort_room_c, outside_filter_tau_s, plan_max_water_k, compressor_min_hz
        Settings, described on the fields.
    plan_rule_max_k
        Largest room-target shift (±, K) a rule plan slice may apply, in
        ``[0, PLAN_RULE_MAX_K]`` (default ``DEFAULT_PLAN_RULE_MAX_K``, 1 K); a larger
        slice is clamped to it and the decision says so, 0 disables rule slices.
    feedback
        PI room feedback.
    ramp
        Start ramp.
    cycling
        Cycling protection.
    stages
        Rounding, deadband and dwell.
    pump_duty
        Optional max-pump-duty intent; ``None`` disables it.
    quiet
        Optional quiet-mode schedule; ``None`` disables it.
    direct_heating_mode
        ``Heating_Mode`` value the controller requires (Direct).
    allowed_operating_modes
        ``Operating_Mode_State`` values the controller accepts (heat).
    room
        Room sensor profile (staleness of the room value and its guards).
    stove
        Optional wood-stove mode; ``None`` disables it (manual requests included).
    outside
        Optional outside thermometer for the curve; ``None`` uses the pump's sensor.
    summer
        Optional summer switch; ``None`` disables it.
    quiet_start
        Optional quiet mode after a compressor start; ``None`` disables it.
    power
        Optional pump power-off rule (wood stove, summer); ``None`` disables it. The
        wall panel is respected without it.
    room_fallback
        Optional fallback to the pump's room thermostat after a long room-sensor
        silence; ``None`` disables it.
    schedule
        Optional weekly time schedule (room target, quiet level, pump power, feature
        switches); ``None`` disables it.
    forecast_lead
        The forecast-effective outside temperature (off by default).
    house_curve
        The house curve (off by default).
    """

    emitter: EmitterType
    curve: HeatingCurve
    safety: SafetyLimits
    weather_compensation: bool = setting(
        True,
        doc="Weather-dependent control (WAR): the water follows the heating curve.",
    )
    fixed_water_c: float = setting(
        30.0,
        ge=ABSOLUTE_MIN_SETPOINT_C,
        le=ABSOLUTE_MAX_SUPPLY_C,
        unit="°C",
        doc="Water temperature while weather-dependent control is off.",
    )
    comfort_room_c: float = setting(21.0, ge=5.0, le=30.0, unit="°C", doc="Room target.")
    outside_filter_tau_s: float = setting(
        4 * 3600.0,
        ge=0.0,
        le=_DAY_S,
        unit="s",
        doc="Time constant of the outside-temperature filter.",
    )
    feedback: RoomFeedbackConfig = field(default_factory=RoomFeedbackConfig)
    plan_max_water_k: float = setting(
        5.0,
        ge=0.0,
        le=10.0,
        unit="K",
        doc="Clamp of the plan term when it maps to water directly (no room sensor).",
    )
    plan_rule_max_k: float = setting(
        DEFAULT_PLAN_RULE_MAX_K,
        ge=0.0,
        le=PLAN_RULE_MAX_K,
        unit="K",
        doc="Largest room-target shift a rule plan slice may apply; a larger one is clamped.",
    )
    ramp: StartRampConfig = field(default_factory=StartRampConfig)
    cycling: CyclingConfig = field(default_factory=CyclingConfig)
    stages: SetpointStageConfig = field(default_factory=SetpointStageConfig)
    pump_duty: PumpDutyConfig | None = None
    quiet: QuietModeConfig | None = None
    direct_heating_mode: int = DIRECT_HEATING_MODE
    allowed_operating_modes: frozenset[int] = frozenset({HEAT_OPERATING_MODE})
    compressor_min_hz: float = setting(
        1.0, gt=0.0, unit="Hz", doc="Lowest compressor frequency counted as running."
    )
    room: RoomSensorProfile = field(default_factory=RoomSensorProfile)
    stove: StoveConfig | None = None
    outside: OutsideSource | None = None
    summer: SummerConfig | None = None
    quiet_start: QuietStartConfig | None = None
    power: PowerConfig | None = None
    room_fallback: RoomFallbackConfig | None = None
    schedule: ScheduleConfig | None = None
    forecast_lead: ForecastLeadConfig = field(default_factory=ForecastLeadConfig)
    house_curve: HouseCurveConfig = field(default_factory=HouseCurveConfig)

    def __post_init__(self) -> None:
        """Validate the settings and the cross-field constraints."""
        check_settings(self)
        _check(
            self.ramp.max_below_curve_k <= self.safety.envelope_below_k,
            "the start ramp may not reach below the safety envelope",
        )
        outside = envelope_violations(self.curve, self.safety)
        _check(
            not outside,
            "the heating curve leaves the safety envelope at "
            + ", ".join(f"{o:g} °C outside" for o, _ in outside),
        )
        _check(
            self.weather_compensation
            or self.safety.min_setpoint_c <= self.fixed_water_c <= self.safety.max_supply_c,
            "the fixed water temperature must lie between the minimum setpoint and the "
            "maximum supply temperature",
        )

    def base_water(self, outside_c: float) -> float:
        """Return the base water temperature: the curve at ``outside_c``, or the fixed one."""
        if self.weather_compensation:
            return self.curve.water(outside_c)
        return self.fixed_water_c

    def base_sensitivity(self, outside_c: float) -> float:
        """Return ``|d base / d outside|`` (zero while weather-dependent control is off)."""
        return self.curve.sensitivity(outside_c) if self.weather_compensation else 0.0

    @classmethod
    def preset(cls, emitter: EmitterType | str, **overrides: Any) -> OvenbirdConfig:
        """Return the preset for ``emitter`` with ``overrides`` applied.

        Parameters
        ----------
        emitter
            ``screed_floor``, ``radiators`` or ``mixed``.
        **overrides
            Field values replacing the preset's. The safety envelope stays anchored
            to the emitter's preset curve when ``curve`` is overridden, so a curve
            edit can never move its own guard; the curve must lie inside it.

        Returns
        -------
        OvenbirdConfig
            The configuration.
        """
        kind = EmitterType(emitter)
        base = cls(
            emitter=kind,
            curve=default_curve(kind),
            safety=SafetyLimits.for_emitter(kind, default_curve(kind)),
            **_PRESET_FIELDS[kind],
        )
        return replace(base, **overrides) if overrides else base


def envelope_violations(curve: HeatingCurve, safety: SafetyLimits) -> list[tuple[float, float]]:
    """Return where ``curve`` leaves ``[envelope - below, envelope + above]``.

    Both curves are piecewise linear and flat beyond their end points, so their
    difference is extreme only at a break point of either curve; checking those
    covers every outside temperature.

    Parameters
    ----------
    curve
        Heating curve to check.
    safety
        Safety limits with the envelope curve and band.

    Returns
    -------
    list of tuple
        ``(outside_c, distance_k)`` per offending break point; ``distance_k`` is
        how far the curve lies outside the band (negative below it).
    """
    envelope = safety.envelope
    breaks = sorted({p.outside_c for p in (*curve.points, *envelope.points)})
    found: list[tuple[float, float]] = []
    for outside in breaks:
        offset = curve.water(outside) - envelope.water(outside)
        if offset < -safety.envelope_below_k - _ENVELOPE_TOLERANCE_K:
            found.append((outside, offset + safety.envelope_below_k))
        elif offset > safety.envelope_above_k + _ENVELOPE_TOLERANCE_K:
            found.append((outside, offset - safety.envelope_above_k))
    return found


_PRESET_FIELDS: Final[dict[EmitterType, dict[str, Any]]] = {
    EmitterType.SCREED_FLOOR: {
        "outside_filter_tau_s": 6 * 3600.0,
        "feedback": RoomFeedbackConfig(kp=1.5, ti_s=10 * 3600.0),
        "ramp": StartRampConfig(enabled=True, hold_s=20 * 60.0, release_k_per_h=4.0),
        "cycling": CyclingConfig(min_run_s=30 * 60.0),
        "stages": SetpointStageConfig(dwell_s=20 * 60.0, ramp_dwell_s=3 * 60.0),
    },
    EmitterType.RADIATORS: {
        "outside_filter_tau_s": 2 * 3600.0,
        "feedback": RoomFeedbackConfig(kp=3.0, ti_s=3 * 3600.0),
        "ramp": StartRampConfig(enabled=False, hold_s=10 * 60.0, release_k_per_h=6.0),
        "cycling": CyclingConfig(min_run_s=20 * 60.0),
        "stages": SetpointStageConfig(dwell_s=10 * 60.0, ramp_dwell_s=3 * 60.0),
    },
    EmitterType.MIXED: {
        "outside_filter_tau_s": 4 * 3600.0,
        "feedback": RoomFeedbackConfig(kp=2.0, ti_s=6 * 3600.0),
        "ramp": StartRampConfig(enabled=True, hold_s=15 * 60.0, release_k_per_h=4.0),
        "cycling": CyclingConfig(min_run_s=30 * 60.0),
        "stages": SetpointStageConfig(dwell_s=15 * 60.0, ramp_dwell_s=3 * 60.0),
    },
}
