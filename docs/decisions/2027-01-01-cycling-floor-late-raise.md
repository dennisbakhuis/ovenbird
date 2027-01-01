# The cycling floor's late raise and stepped release

Date: 2027-01-01. Source: [design.md](../design.md), [control-interface.md](../control-interface.md).
Nothing is superseded; the legacy floor stays the default.

## Context

Above its lowest frequency a Panasonic unit modulates on its outlet reading, which moves in
0.25 K steps against an integer setpoint. It holds its frequency from about 0.5 K below to
1.5 K above the setpoint, lowers it by about 5 Hz a minute from +1.5 K, faster from +2 K,
and stops after about three minutes at +2 K.

The legacy cycling floor keeps the setpoint at or above `outlet − 1.5 K` inside the
minimum-run window, rounded up. On the 0.25 K grid it raises at +1.75 K, the first reading
at which the pump would start to slow down, and so puts the pump back into its hold band at
every step. After a start or a defrost the setpoint ratchets up by 1 K per kelvin of outlet
rise, up to the 3 K cap, and the compressor stays well above its lowest frequency for the
whole window. When the window ends the setpoint falls back 2–4 K at once and the pump stops
a few minutes later: the release cliff. A second trigger: when the pump's own outside
reading falls from 5 to 4 °C during a run, its lowest frequency steps from about 20 to
35 Hz, the outlet overshoots, and the run had no window left to protect it.

## Decision

`control_cycling_raise` (`legacy` by default, `late`). With `late`:

1. **Raise late.** In the window the floor is `outlet − late_raise_at_k` (1.75 K), so the
   pump's own frequency cut acts first; on the grid the first raise comes at +2.0 K, one
   control tick into the stop rule's three minutes. A raise goes to at least
   `outlet − stop_delta_k + margin_k` in one write, within `max_raise_k` of the controller's
   value, so it does not chase every 0.25 K step.
2. **Release in steps.** After the window the setpoint comes down at most 1 K per
   `ramp_dwell_s`; the step has no deadband (a deadband above 1 K would hold every step).
   For `release_max_s` (30 min) it does not go below `outlet − stop_delta_k + margin_k`
   unless the room is warm, and an outlet more than `late_raise_at_k` above the setpoint
   still raises it as in the window, but not within `ramp_dwell_s` of a release step
   unless the outlet already lies more than `stop_delta_k` above the setpoint (the pump
   would stop). The release also ends once its next step would reach the safety minimum.
   "Warm" is the room above its target by more than one sensor step, and it latches for
   the rest of the release (`floor_warm`), so a room at its target cannot switch the
   guard on and off at every tick. Past `release_max_s` the steps go on without the guard
   and without a raise, so the rest of the release takes at most the raise's size times
   `ramp_dwell_s` rather than one drop. The release ends for good once its next step
   reaches the calculated setpoint (the last kelvin is the controller's own, with its
   dwell and deadband), and at a wood-stove episode or its tail or the summer switch;
   while restart memory supplies inputs (nothing is written) it holds the setpoint.
3. **Flip window.** The run's first flip from the mild to the cold frequency floor while
   the compressor runs opens a new window; later flips of the same run open none
   (`floor_flipped`). The window start (`floor_window_at`), the flip mark, the warm latch
   and the last release step (`floor_step_at`) are persisted and kept across a restart.
4. **Consistent margins.** With `late`, `late_raise_at_k` must lie below `stop_delta_k`
   (`late_raise_not_below_stop`); the legacy floor does not use it and has no such check.

Defrost, DHW, manual setpoints and the safety clamp act as before. The binding stays
`cycling_floor`; notes name the step ("late raise: outlet 36 ≥ sp 34 + 1.75 → keep ≥
34.50 °C", "stepped release 37 → 36 °C"). With the floor stop on as well, a release step
that would stop the compressor at a floor is held; past the bound the check measures the
controller's own value, so a step is a deliberate stop when that lies `floor_stop_k`
below the setpoint. The rollout is a live trial: switch it on, compare starts, the room band
and writes per day against the legacy days at similar weather.

## Evidence

From the simulator with a new, optional frequency hold band in the pump model
(`band_hold_k`; off by default, so no earlier result changes), 16 paired-seed replicas per
arm, margins fixed before the run: no added starts, the room not worse beyond noise, at
most 10 % more writes.

- At an outside mean of 2 °C: about 6 % fewer thermostatic starts, the room band and the
  morning room unchanged, about 9 % fewer writes, energy within 1 %.
- At about 4 °C and about 5 °C: starts, room and energy unchanged within noise; writes
  within 5 %.
- The first version ended the release without a raise. At about 5 °C that lost runs where
  the room was still cool and the outlet crept up at the cold floor after the window, and
  added about 5 % starts. The raise in the release (point 2) removed that.
- The compressor frequency in the first 30 min after a start falls only slightly in the
  simulator. A closed-loop toy pump that reproduces the live ratchet shows the legacy floor
  climbing to +3 K and stopping at the window's end, and the late raise staying at +2 K or
  less and running on. The simulator's start ramp and calibration hide most of that, so
  the live trial decides.

## Rejected

- **An inclusive trigger at +1.75 K.** On the 0.25 K grid it raises at exactly the reading
  the legacy floor does, so it would change nothing. The trigger is strict.
- **Raising to `outlet − late_raise_at_k` only.** That leaves the outlet 1.75 K above the
  setpoint after each raise, at the edge of the pump's frequency cut, and the next 0.25 K
  step would trigger again.
- **A release without a time bound.** It would turn the minimum-run window into a
  permanent floor. The bound ends the outlet guard; the steps after it are bounded by the
  raise's size.
- **Ending the release at its bound in one drop.** With no room value, an untrusted one
  or a room not above its target and the outlet high, the guard holds to the bound, and
  one drop of up to `max_raise_k` there is the cliff the release exists to avoid.
- **The raw room error for "warm".** A room alternating 0.05 K around its target switched
  the guard at every tick: a step down, a raise at once (the floor bypasses the dwell),
  16 writes in one release in a test. The sensor-step deadband and the latch remove it.
- **A new window at every flip.** A compressor that follows a toggling 4/5 °C reading
  (20 ↔ 35 Hz every few minutes) would never leave the window: 46 windows and 23 writes
  in three hours in a test, against 4 writes with one flip window per run. A bound by
  window age instead still let a window open every 30 min once the release ended early.
