# The room trend term and the floor stop, rolled out stepwise

Date: 2026-12-30. Source: [design.md](../design.md), [control-interface.md](../control-interface.md).
Nothing is superseded.

## Context

The room spent too much time outside its band. Three causes were found:

- **House lag.** Underfloor heating answers hours late. A PI on the current error alone
  reacts to a dip or a rise that the floor is already about to correct, or it pushes on
  when the heat is already on its way, so it overshoots.
- **Daily gains with pump cycling.** Solar and internal gains swing through the day, and
  the pump meets them by switching, which the simulation underestimated.
- **Setpoint quantisation.** The setpoint moves in whole degrees. The pump's minimum
  compressor frequency depends on its own outside reading, and at that floor the outlet
  runs above the setpoint, so a 1 K lower setpoint often stops the compressor, a stop
  caused by rounding and not by a decision.

## Decision

1. **Trend term** (`control_feedback_trend_*`, off by default). A derivative on the
   measured room, not on the error: `kp * (error + trend) + I`, with
   `trend = clamp(-Td * slope, +-limit)`. The integrator still sees only the error, and a
   target step cannot kick the term. It is frozen when the room reading is untrusted or the
   fall-back sensor is in use, in stove mode and its tail, in summer, at go-live and after
   a gap.
2. **Floor stop** (`control_cycling_floor_stop` `off`, `shadow` or `on`, off by default).
   The controller knows the frequency regime from the compressor frequency and the pump's
   own outside reading. At a floor, a decrease that would stop the compressor is held
   unless the calculated setpoint is clearly lower or the room is above its target and not
   falling. Only then does ovenbird stop on purpose, and it says so. `shadow` records what
   it would have done. The check is skipped during a wood-stove episode and its tail and
   while the summer switch is on, so their own setpoint steps are not held or reported as
   floor stops.
3. **Staged rollout.** First the trend term at the gain in use (Td 4 h, limit 0.3 K). Then
   a gain one step higher with the trend. Then the floor stop in shadow, and on after the shadow run is checked.
   Each step is judged on the live record before the next.

## Evidence

From the simulator after it was calibrated against the live pump's cycling. Direction
only; the sizes are relative.

- The trend term with Td 4 h reduces the time outside the band by about a quarter.
- The higher gain together with the trend reduces it by about half.
- The floor stop removes the stops caused by rounding at the floors and slightly reduces
  the number of starts.
- Neither changes the energy use noticeably.

The fixed margin for the first step was missed: the first step alone did not reach the
target reduction. The owner accepted the stepwise rollout, because the second step closes
most of the gap and the simulation tends to underestimate the switching.

## Rejected

- **A smaller dead band at a floor.** It does not stop the rounding stop, because the
  step is the problem, not the band.
- **Continuous heat-delivery feedback.** It would need a measurement the pump does not give
  reliably, and it adds a second loop on top of the room loop.
- **Going back to a lower gain.** It reacts more weakly to a dip and does not address the
  lag.
- **Dither** (alternating setpoints to get half-degree steps). It adds writes and starts,
  which is what the controller tries to avoid.

## Consequences

- Both features are off by default; existing behaviour and the golden streams are
  unchanged.
- The ticks carry `room_slope_k_per_h`, `trend_k`, `trend_frozen_by`, `freq_regime` and
  `floor_stop` only while the feature is on or in shadow.
- A later price and solar planner (0.13) can build on the same trend term and regime
  knowledge.
