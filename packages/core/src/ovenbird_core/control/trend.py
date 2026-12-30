"""The room trend term: derivative on the measured room value (part of ``room_feedback``).

Two first-order filters follow the trusted room value, a fast one (``trend_fast_s``,
30 min) and a slow one (``trend_slow_s``, 90 min). On a ramp of slope ``b`` each filter
settles ``b * tau`` behind the room, so their difference over the difference of the time
constants is the slope::

    slope = (fast - slow) / (tau_slow - tau_fast)
    trend_k = clamp(-trend_td_s * slope, ±trend_limit_k)

and the feedback works on ``kp * (error + trend_k) + I``. The integrator still sees only
the error. The filters advance with the tick's time, holding the room value between
reports (an ``on_change`` sensor's 0.05 K steps are a staircase, not a sample per
report), so a held value decays the trend towards 0 at the filters' own pace.

The term works on the measured room only: a step of the target (schedule, plan, a manual
room target, away, the house curve's target) does not move it.

**Frozen** (term 0, both filters reset to the trusted room value, or cleared without
one) while no trusted room value exists (none, stale or implausible), while the pump's
thermostat stands in for it (fallback), during a wood-stove episode and its tail, while
the summer switch is on, at the go-live after a gap in control, and when the filters
have not advanced for longer than ``max_integration_step_s`` (a gap in ticks or a
restart). A configuration with another room sensor, or a room profile of another kind
or step, clears the filters (:func:`~ovenbird_core.control.carry_state`). The first
tick after a reset only takes the sample (``start``).

With ``trend_td_s`` 0 (the default) nothing of this runs: no state, no record entries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Final

from ovenbird_core.control.config import RoomFeedbackConfig
from ovenbird_core.control.record import StateValue
from ovenbird_core.control.state import OvenbirdState

SECONDS_PER_HOUR: Final = 3600.0


class TrendFreeze(StrEnum):
    """Why the room trend term is 0 this tick (its filters reset)."""

    NO_ROOM = "no_room"
    UNTRUSTED = "room_untrusted"
    FALLBACK = "fallback"
    STOVE = "stove"
    STOVE_TAIL = "stove_tail"
    SUMMER = "summer"
    GO_LIVE = "go_live"
    GAP = "gap"
    START = "start"


TREND_FREEZE_NOTES: Final = {
    TrendFreeze.NO_ROOM: "no room value",
    TrendFreeze.UNTRUSTED: "room value not trusted",
    TrendFreeze.FALLBACK: "fallback room input",
    TrendFreeze.STOVE: "wood-stove mode",
    TrendFreeze.STOVE_TAIL: "after a wood-stove episode",
    TrendFreeze.SUMMER: "summer switch",
    TrendFreeze.GO_LIVE: "go-live",
    TrendFreeze.GAP: "gap in ticks",
    TrendFreeze.START: "first sample",
}


@dataclass(frozen=True, slots=True)
class RoomTrend:
    """The room trend term of one tick.

    Parameters
    ----------
    fast_c, slow_c
        Fast and slow filter of the room value after this tick, in °C (``None``: reset
        without a room value).
    at
        When the filters took this tick's sample (``None`` with them).
    slope_k_per_s
        Estimated room slope, in K/s (0 while frozen).
    raw_k
        ``-trend_td_s * slope`` before the clamp, in K room.
    trend_k
        The term after its clamp, in K room (0 while frozen).
    frozen
        Why the term is 0 this tick, ``None`` while it works.
    """

    fast_c: float | None
    slow_c: float | None
    at: float | None
    slope_k_per_s: float = 0.0
    raw_k: float = 0.0
    trend_k: float = 0.0
    frozen: TrendFreeze | None = None

    @property
    def slope_k_per_h(self) -> float:
        """Estimated room slope, in K/h."""
        return self.slope_k_per_s * SECONDS_PER_HOUR

    @property
    def clamped(self) -> bool:
        """Whether the clamp limited the term."""
        return self.raw_k != self.trend_k

    def entries(self) -> dict[str, StateValue]:
        """Return the decision-record entries of the term."""
        return {
            "room_slope_k_per_h": self.slope_k_per_h,
            "trend_k": self.trend_k,
            "trend_frozen_by": None if self.frozen is None else self.frozen.value,
        }

    def clause(self) -> str:
        """Return the note's clause, e.g. ``trend -0.08 K/h → +0.30 K``."""
        if self.frozen is not None:
            return f"trend 0 K ({TREND_FREEZE_NOTES[self.frozen]})"
        limited = " (limited)" if self.clamped else ""
        return f"trend {self.slope_k_per_h + 0.0:+.2f} K/h → {self.trend_k + 0.0:+.2f} K{limited}"

    def state(self, state: OvenbirdState) -> OvenbirdState:
        """Return ``state`` carrying this tick's filters."""
        return replace(
            state, room_fast_c=self.fast_c, room_slow_c=self.slow_c, room_trend_at=self.at
        )


def freeze_reason(
    *,
    room: float | None,
    seen: bool,
    fallback: bool,
    stove: bool,
    stove_tail: bool,
    summer: bool,
    go_live: bool,
) -> TrendFreeze | None:
    """Return why the trend term is frozen this tick before its own checks, if it is.

    Parameters
    ----------
    room
        Trusted room value of the room sensor, ``None`` when unusable.
    seen
        A room input was received (stale or implausible when ``room`` is ``None``).
    fallback
        The pump's thermostat stands in for the room sensor.
    stove
        A wood-stove episode is active.
    stove_tail
        The stove's automatic detection waits for the room to cool below its exit
        threshold (after the cap or a manual stop).
    summer
        The summer switch is on.
    go_live
        This tick ends a gap in control.
    """
    if room is None:
        if fallback:
            return TrendFreeze.FALLBACK
        return TrendFreeze.UNTRUSTED if seen else TrendFreeze.NO_ROOM
    if stove:
        return TrendFreeze.STOVE
    if stove_tail:
        return TrendFreeze.STOVE_TAIL
    if summer:
        return TrendFreeze.SUMMER
    if go_live:
        return TrendFreeze.GO_LIVE
    return None


def _follow(previous: float, sample: float, dt: float, tau: float) -> float:
    """Advance a first-order filter by ``dt`` with ``sample`` held over the interval.

    Parameters
    ----------
    previous
        Filter value at the start of the interval, in °C.
    sample
        Room value held over the interval, in °C.
    dt
        Length of the interval, in s.
    tau
        Time constant of the filter, in s.

    Returns
    -------
    float
        Filter value at the end of the interval, in °C.
    """
    return sample + (previous - sample) * math.exp(-dt / tau)


def room_trend(
    fb: RoomFeedbackConfig,
    state: OvenbirdState,
    room: float | None,
    now: float,
    frozen: TrendFreeze | None,
) -> RoomTrend | None:
    """Return the room trend term of one tick, ``None`` while it is off.

    Parameters
    ----------
    fb
        Room feedback settings (the trend's derivative time, filters and clamp).
    state
        Controller state before this tick's trend (its filters).
    room
        Trusted room value of the room sensor, in °C (``None`` when unusable).
    now
        Monotonic time of this tick, in s.
    frozen
        Why the term is frozen before its own checks (:func:`freeze_reason`).
    """
    if not fb.trend_on:
        return None
    fast, slow, at = state.room_fast_c, state.room_slow_c, state.room_trend_at
    if frozen is None and (room is None or fast is None or slow is None or at is None):
        frozen = TrendFreeze.START
    elif frozen is None and at is not None and now - at > fb.max_integration_step_s:
        frozen = TrendFreeze.GAP
    if frozen is not None or room is None or fast is None or slow is None or at is None:
        sample_at = None if room is None else now
        return RoomTrend(room, room, sample_at, frozen=frozen or TrendFreeze.START)
    dt = max(0.0, now - at)
    fast = _follow(fast, room, dt, fb.trend_fast_s)
    slow = _follow(slow, room, dt, fb.trend_slow_s)
    slope = (fast - slow) / (fb.trend_slow_s - fb.trend_fast_s)
    raw = -fb.trend_td_s * slope
    limit = fb.trend_limit_k
    value = min(max(raw, -limit), limit)
    return RoomTrend(fast, slow, now, slope, raw, value)
