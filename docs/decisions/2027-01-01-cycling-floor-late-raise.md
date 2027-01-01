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
2. **Release in steps.** After the window, for at most `release_max_s` (30 min), the
   setpoint comes down at most 1 K per `ramp_dwell_s`; while the room is not above its
   target it does not go below `outlet − stop_delta_k + margin_k`, and an outlet more than
   `late_raise_at_k` above the setpoint still raises it as in the window. The release ends
   for good once the calculated setpoint needs no floor, at its time bound, and at a
   wood-stove episode or its tail or the summer switch.
3. **Flip window.** A flip from the mild to the cold frequency floor while the compressor
   runs opens a new window. The window start is persisted (`floor_window_at`) and kept
   across a restart.

Defrost, DHW, manual setpoints and the safety clamp act as before. The binding stays
`cycling_floor`; notes name the step ("late raise: outlet 36 ≥ sp 34 + 1.75 → keep ≥
34.50 °C", "stepped release 37 → 36 °C"). With the floor stop on as well, a release step
that would stop the compressor at a floor is held, and the drop at the bound is a
deliberate stop. The rollout is a live trial: switch it on, compare starts, the room band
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
  permanent floor.
