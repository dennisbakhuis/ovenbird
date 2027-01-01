"""State the controller carries from tick to tick, and the enums it holds."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ovenbird_core.control.record import StateValue
from ovenbird_core.pumpmodel import FrequencyRegime


class RampPhase(StrEnum):
    """Phase of the start ramp."""

    IDLE = "idle"
    HOLD = "hold"
    RELEASE = "release"


class StoveSource(StrEnum):
    """Who started the wood-stove episode."""

    AUTO = "auto"
    MANUAL = "manual"


class StoveTrigger(StrEnum):
    """What started the wood-stove episode.

    ``level``: the room reached the entry threshold; ``rise``: the fast-rise trigger;
    ``manual``: a request; ``handover``: a manual episode ended while the room was
    still above the exit threshold, so the automatic detection took over.
    """

    LEVEL = "level"
    RISE = "rise"
    MANUAL = "manual"
    HANDOVER = "handover"


class ControlGap(StrEnum):
    """Why ovenbird does not control this tick (its integrator holds).

    ``shadow`` and ``off``: the configured mode; ``paused``: an ``auto`` installation
    runs as ``shadow`` for a runtime reason (an operator pause, a configuration reset,
    a release of control); ``refused``: a gate refused control in ``auto`` or ``manual``
    (a dead HeishaMon, the pump off at the panel, a heating or operating mode that is
    not ovenbird's; in ``shadow`` or a pause the tick keeps that gap's name).

    In ``auto`` the command adapter may not deliver the setpoint either:
    ``foreign_writer``: a hold (timed or latched) after another writer changed a value
    ovenbird had verified; ``hold``: any other adapter hold (a failed verification, a
    mode or board problem); ``budget``: the daily write budget is used up;
    ``no_adapter``: nothing publishes (commands not permitted).
    """

    SHADOW = "shadow"
    OFF = "off"
    PAUSED = "paused"
    REFUSED = "refused"
    FOREIGN_WRITER = "foreign_writer"
    HOLD = "hold"
    BUDGET = "budget"
    NO_ADAPTER = "no_adapter"


class PowerCause(StrEnum):
    """Why ovenbird has the pump switched off (its own power-off episode).

    ``schedule``: a ``pump_power`` entry of the time schedule
    (:mod:`ovenbird_core.control.schedule`) asks the pump off.
    """

    STOVE = "stove"
    SUMMER = "summer"
    SCHEDULE = "schedule"


@dataclass(frozen=True, slots=True)
class OvenbirdState:
    """Controller state carried from tick to tick (monotonic seconds for times).

    Parameters
    ----------
    setpoint
        Last desired integer water setpoint.
    last_change_at
        When the desired setpoint last changed.
    integral_k
        PI integrator in K water.
    outside_filtered
        Filtered outside temperature.
    outside_at
        When the filter last took a sample.
    last_tick_at
        When the previous tick ran.
    running
        Compressor running at the previous tick (``None`` before it was known).
    run_started_at
        Detected start of the current run (``None`` when unknown or stopped).
    stopped_at
        Detected end of the previous run.
    ramp_phase
        Start-ramp phase.
    ramp_elapsed_s
        Non-defrost run time since the ramp started.
    ramp_cap
        Current ramp cap in °C.
    ramp_restarts
        Restarts of the ramp's hold phase in the current run (frequency-based restart).
    pump_duty
        Last desired max pump duty.
    quiet_level
        Last desired quiet level.
    crosscheck_offset_k
        Learned offset of the cross-check signal over the room value.
    crosscheck_since
        When the room value and the cross-check started to disagree.
    crosscheck_latched
        Room value at which the cross-check declared it implausible; the verdict
        holds until the room value changes.
    room_lost_at
        When the room value went stale or implausible (the held offset fades
        from then).
    room_untrusted_since
        Since when the room sensor has given no trusted value (tracked only with the
        room-sensor fallback; ``None`` while it is trusted).
    integral_at_life_k
        Integrator at the room sensor's last proof of life (``on_change``), kept
        while the value is lost; a device silent beyond ``alive_decay_start_s``,
        or whose value went stale or implausible, keeps no cooling integrated
        since then.
    stove_source
        Who started the active wood-stove episode (``None``: inactive).
    stove_trigger
        What started it.
    stove_since
        When it started.
    stove_entry_c
        Room value at the start (``None`` when unknown, e.g. a manual start).
    stove_integral_k
        Integrator at the start (held through the episode).
    stove_blocked
        The automatic detection waits until the room has cooled below the exit
        threshold (after a manual stop).
    stove_level_blocked
        The level trigger waits until the room has cooled below the exit threshold
        (after an episode reached ``max_active_s``); a new fast rise may still enter.
    stove_reentry_wait, stove_trusted_since
        After an episode ended because the room value lost its trust: no automatic
        entry until the value has been trusted again for ``reentry_hold_s``, and
        since when it is.
    stove_low_c, stove_low_at
        Lowest trusted room value of the fast-rise window and when it was seen.
    stove_high_c, stove_high_at
        Highest trusted room value of the fast-rise window and when it was seen.
    stove_predip_c
        Highest value of the window when its low was last set (the level before a
        dip); a fast rise must go above it.
    stove_step_low_c, stove_step_low_at
        Lowest plausible room value of the sensor-fault window and when it was seen.
    stove_fault
        A sensor-fault step was seen: the automatic detection waits until the room has
        cooled below the exit threshold.
    summer_mean_c, summer_mean_at
        Slow outside mean of the summer switch and when it last took a sample (``None``
        without the switch).
    summer_mean_from
        When the slow mean took its first sample (the switch waits one time constant).
    summer_active
        The summer switch is on.
    power_owner
        ovenbird switches (or has switched) the pump off for this cause; ``None``
        outside such an episode. Kept until the pump reports on again after ovenbird
        asked for it, or until the episode ends after a wall override.
    power_sent
        The off intent of the episode was issued in a sending mode (not in shadow):
        ovenbird asks the pump off. This alone claims nothing.
    power_verified
        The command adapter verified ovenbird's own ``SetHeatpump 0`` of the episode
        (the pump read back off after it): from here on the off is ovenbird's.
    power_off_seen
        The pump reported off as ovenbird's own off during the episode.
    power_wall_override
        The pump was switched on at the panel during the episode; ovenbird leaves it on
        until the episode ends.
    power_on_wanted
        The episode is over and ovenbird asks the pump on again.
    power_off_at
        When ovenbird decided to switch the pump off, and once verified, when the pump
        confirmed it (the minimum off time counts from there).
    power_on_at
        When the pump was last seen switching on (the minimum on time counts from here).
    power_panel_off
        The pump was off at the panel at the last tick.
    schedule_met
        The time schedule's latched condition verdicts (bit ``i``: the conditions of
        entry ``i`` held at the last check).
    schedule_checked_at
        When the schedule's conditions were last checked (``None``: not yet, or the
        schedule has no conditions).
    schedule_sig
        Signature of the schedule the verdicts belong to (``None`` without a schedule).
    uncontrolled_since
        Since when another controller may have acted on the pump: the first tick of
        this gap in control that was ``shadow``, ``off``, ``paused``, ``foreign_writer``
        or ``no_adapter`` (``None`` while ovenbird controls, and through a gap of only
        refusals, adapter holds or a spent budget: those freeze the integrator but
        never reset it).
    uncontrolled_resets
        The configured mode was ``shadow`` or ``off`` during that gap: the go-live resets
        the integrator whatever the gap's length.
    house_flow_lpm, house_flow_at
        The house curve's live flow (``Pump_Flow`` filtered over compressor runs) and when
        it last took a sample (``None`` while the house curve is ``off`` or none was seen).
    house_target_c, house_target_at
        The rate-limited room target the house curve follows and the controlled tick it
        was set at (``None`` while the house curve is ``off``).
    house_target_pi
        Whether the room PI worked on a room value at that tick (``None`` while the house
        curve is ``off``): when it flips, the house curve's target is taken as it is, not
        ramped, because the room-target offsets then move between the target and the
        curve's slope.
    room_fast_c, room_slow_c, room_trend_at
        The room trend term's fast and slow filters of the measured room value and when
        they last advanced (``None`` while the term is off, or reset without a room
        value; see :mod:`ovenbird_core.control.trend`).
    freq_regime, floor_since
        The compressor's frequency regime after this tick's tracking and since when it
        runs at a frequency floor (``None`` while the floor-stop rule is ``off``, and
        ``floor_since`` also while it is not at a floor; see
        :func:`~ovenbird_core.pumpmodel.frequency_regime`; the late raise of the
        cycling floor tracks them as well).
    floor_window_at
        With the late raise of the cycling floor: when the current minimum-run window
        started (the compressor start, or a later flip from the mild to the cold
        frequency floor); ``None`` while the compressor is off, once the stepped
        release after the window has ended, and always with the late raise off.
    floor_flipped
        With the late raise: a flip to the cold frequency floor opened a window in the
        current run (a run gets one such window); ``False`` while the compressor is off.
    floor_warm
        With the late raise: the room was above its target (beyond one sensor step)
        during the current stepped release, which then steps without the outlet guard
        for the rest of it; ``False`` outside a release.
    floor_step_at
        With the late raise: when the current stepped release last lowered the setpoint
        (a release raise waits ``ramp_dwell_s`` after it); ``None`` outside a release.
    """

    setpoint: int | None = None
    last_change_at: float | None = None
    integral_k: float = 0.0
    outside_filtered: float | None = None
    outside_at: float | None = None
    last_tick_at: float | None = None
    running: bool | None = None
    run_started_at: float | None = None
    stopped_at: float | None = None
    ramp_phase: RampPhase = RampPhase.IDLE
    ramp_elapsed_s: float = 0.0
    ramp_cap: float | None = None
    ramp_restarts: int = 0
    pump_duty: int | None = None
    quiet_level: int | None = None
    crosscheck_offset_k: float | None = None
    crosscheck_since: float | None = None
    crosscheck_latched: float | None = None
    room_lost_at: float | None = None
    room_untrusted_since: float | None = None
    integral_at_life_k: float | None = None
    stove_source: StoveSource | None = None
    stove_trigger: StoveTrigger | None = None
    stove_since: float | None = None
    stove_entry_c: float | None = None
    stove_integral_k: float | None = None
    stove_blocked: bool = False
    stove_level_blocked: bool = False
    stove_reentry_wait: bool = False
    stove_trusted_since: float | None = None
    stove_low_c: float | None = None
    stove_low_at: float | None = None
    stove_high_c: float | None = None
    stove_high_at: float | None = None
    stove_predip_c: float | None = None
    stove_step_low_c: float | None = None
    stove_step_low_at: float | None = None
    stove_fault: bool = False
    summer_mean_c: float | None = None
    summer_mean_at: float | None = None
    summer_mean_from: float | None = None
    summer_active: bool = False
    power_owner: PowerCause | None = None
    power_sent: bool = False
    power_verified: bool = False
    power_off_seen: bool = False
    power_wall_override: bool = False
    power_on_wanted: bool = False
    power_off_at: float | None = None
    power_on_at: float | None = None
    power_panel_off: bool = False
    schedule_met: int = 0
    schedule_checked_at: float | None = None
    schedule_sig: int | None = None
    uncontrolled_since: float | None = None
    uncontrolled_resets: bool = False
    house_flow_lpm: float | None = None
    house_flow_at: float | None = None
    house_target_c: float | None = None
    house_target_at: float | None = None
    house_target_pi: bool | None = None
    room_fast_c: float | None = None
    room_slow_c: float | None = None
    room_trend_at: float | None = None
    freq_regime: FrequencyRegime | None = None
    floor_since: float | None = None
    floor_window_at: float | None = None
    floor_flipped: bool = False
    floor_warm: bool = False
    floor_step_at: float | None = None

    @property
    def stove_active(self) -> bool:
        """Whether a wood-stove episode is active."""
        return self.stove_source is not None

    @property
    def power_tracked(self) -> bool:
        """Whether any pump power entry differs from its default."""
        return (
            self.power_owner is not None
            or self.power_sent
            or self.power_verified
            or self.power_off_seen
            or self.power_wall_override
            or self.power_on_wanted
            or self.power_off_at is not None
            or self.power_on_at is not None
            or self.power_panel_off
        )

    @property
    def at_floor_s(self) -> float | None:
        """Seconds the compressor has run at a frequency floor up to the last tick."""
        if self.floor_since is None or self.last_tick_at is None:
            return None
        return max(0.0, self.last_tick_at - self.floor_since)

    @property
    def held_integral_k(self) -> float:
        """Integrator kept when the room value is not trusted (its positive part)."""
        return max(0.0, self.integral_k)

    def as_flat(self) -> dict[str, StateValue]:
        """Return the state as a flat, JSON-friendly mapping.

        The ramp's restart count is present only while it is above zero, the room
        sensor's untrusted time only while the fallback tracks it, the summer switch's
        entries only once its slow mean has a value,
        and the pump power entries only once one of them left its default
        (``power_verified`` only during an episode of ovenbird's), the time schedule's
        only with a schedule, the gap in control only while ovenbird does not control, and
        the house curve's live flow and target only while it tracks them, and the room
        trend's filters only while the trend term holds them, and the frequency regime
        (with ``at_floor_s``, the time at the floor up to this tick) only while the
        floor-stop rule or the late raise tracks it, and the late raise's window start, flip mark,
        warm latch and last release step only while it holds them,
        so a configuration without these features records exactly what it did before.
        """
        flat: dict[str, StateValue] = {
            "setpoint": self.setpoint,
            "last_change_at": self.last_change_at,
            "integral_k": self.integral_k,
            "outside_filtered_c": self.outside_filtered,
            "outside_at": self.outside_at,
            "last_tick_at": self.last_tick_at,
            "running": self.running,
            "run_started_at": self.run_started_at,
            "stopped_at": self.stopped_at,
            "ramp_phase": self.ramp_phase.value,
            "ramp_elapsed_s": self.ramp_elapsed_s,
            "ramp_cap_c": self.ramp_cap,
            "pump_duty": self.pump_duty,
            "quiet_level": self.quiet_level,
            "crosscheck_offset_k": self.crosscheck_offset_k,
            "crosscheck_since": self.crosscheck_since,
            "crosscheck_latched_c": self.crosscheck_latched,
            "room_lost_at": self.room_lost_at,
            "integral_at_life_k": self.integral_at_life_k,
            "stove_source": None if self.stove_source is None else self.stove_source.value,
            "stove_trigger": None if self.stove_trigger is None else self.stove_trigger.value,
            "stove_since": self.stove_since,
            "stove_entry_c": self.stove_entry_c,
            "stove_integral_k": self.stove_integral_k,
            "stove_blocked": self.stove_blocked,
            "stove_level_blocked": self.stove_level_blocked,
            "stove_reentry_wait": self.stove_reentry_wait,
            "stove_trusted_since": self.stove_trusted_since,
            "stove_low_c": self.stove_low_c,
            "stove_low_at": self.stove_low_at,
            "stove_high_c": self.stove_high_c,
            "stove_high_at": self.stove_high_at,
            "stove_predip_c": self.stove_predip_c,
            "stove_step_low_c": self.stove_step_low_c,
            "stove_step_low_at": self.stove_step_low_at,
            "stove_fault": self.stove_fault,
        }
        if self.ramp_restarts:
            flat["ramp_restarts"] = self.ramp_restarts
        if self.room_untrusted_since is not None:
            flat["room_untrusted_since"] = self.room_untrusted_since
        if self.summer_mean_c is not None or self.summer_active:
            flat |= {
                "summer_mean_c": self.summer_mean_c,
                "summer_mean_at": self.summer_mean_at,
                "summer_mean_from": self.summer_mean_from,
                "summer_active": self.summer_active,
            }
        if self.power_tracked:
            flat |= {
                "power_owner": None if self.power_owner is None else self.power_owner.value,
                "power_sent": self.power_sent,
                "power_off_seen": self.power_off_seen,
                "power_wall_override": self.power_wall_override,
                "power_on_wanted": self.power_on_wanted,
                "power_off_at": self.power_off_at,
                "power_on_at": self.power_on_at,
                "power_panel_off": self.power_panel_off,
            }
            if self.power_owner is not None or self.power_verified:
                flat["power_verified"] = self.power_verified
        if self.schedule_sig is not None:
            flat |= {
                "schedule_met": self.schedule_met,
                "schedule_checked_at": self.schedule_checked_at,
                "schedule_sig": self.schedule_sig,
            }
        if self.uncontrolled_since is not None:
            flat |= {
                "uncontrolled_since": self.uncontrolled_since,
                "uncontrolled_resets": self.uncontrolled_resets,
            }
        if self.house_flow_lpm is not None or self.house_target_c is not None:
            flat |= {
                "house_flow_lpm": self.house_flow_lpm,
                "house_flow_at": self.house_flow_at,
                "house_target_c": self.house_target_c,
                "house_target_at": self.house_target_at,
                "house_target_pi": self.house_target_pi,
            }
        if self.room_trend_at is not None:
            flat |= {
                "room_fast_c": self.room_fast_c,
                "room_slow_c": self.room_slow_c,
                "room_trend_at": self.room_trend_at,
            }
        if self.freq_regime is not None:
            flat |= {
                "freq_regime": self.freq_regime.value,
                "floor_since": self.floor_since,
                "at_floor_s": self.at_floor_s,
            }
        if self.floor_window_at is not None:
            flat["floor_window_at"] = self.floor_window_at
        if self.floor_flipped:
            flat["floor_flipped"] = self.floor_flipped
        if self.floor_warm:
            flat["floor_warm"] = self.floor_warm
        if self.floor_step_at is not None:
            flat["floor_step_at"] = self.floor_step_at
        return flat
