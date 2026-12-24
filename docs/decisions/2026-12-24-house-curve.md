# The house curve: learned from the house, approved by the owner

Date: 2026-12-24. Source: [design.md](../design.md#house-curve),
[house-curve.md](../evaluation/house-curve.md).
Amends: [The learner proposes, the owner approves](2026-11-14-learning-proposes-owner-approves.md)
(2026-11-14), which stays in force. Relates to: [The house model is removed](2026-11-28-house-model-removed.md)
(2026-11-28) and [The model plan after the evaluation](2026-11-28-model-plan-after-evaluation.md).
Nothing is superseded or removed.

## Decision

1. **What is learned.** Three figures of the house and one of its floor, from the last 60
   days, nightly at 03:30: the heat loss per kelvin `H`, the free heat `G` (with the sun's
   gain `a` as a regressor), the floor's output `K` seen from the supply, and a cycling
   calibration (`c_full`, `c_cycle`, `Q_full`) for a pump that runs on and off at low load.
   Steady state only: the water temperature is `target + Q / K_s + calibration`, with
   `Q = H x (target - T_eff) - G`. Days in Shadow count, because they describe the house and
   not the controller.
2. **Learning proposes, the owner approves.** The learner stores a *candidate* and never
   changes control. An admin approves it (compare-and-set on the candidate id), which writes the
   approved parameters as ordinary settings through the normal configuration apply: a config
   version, an audit row, a rollback. The parameters are advanced settings that can be edited by
   hand. `auto_approve` does not exist in this release.
3. **Three modes, off by default.** `off` is byte-identical to 0.10.1. `advise` computes the house
   curve next to every decision and changes nothing (also byte-identical). `on` lets the
   approved curve replace the curve term's value, bounded to the configured curve ± 3 K and
   inside the safety limits. The owner switches the modes.
4. **Locks.** `on` is meant to be used only after the paired evaluation permits it
   ([house-curve.md](../evaluation/house-curve.md) records the verdict and what it unlocks); the
   release ships `off`. The evaluation did not pass `on` (B, C and D FAIL), so `on` is
   **locked in the code** (`house_curve_on_locked`: a change to `on` is refused; a stored or
   environment `on` loads with a warning and runs as `advise`, keeping the rest of the
   configuration) and the
   release ships advice only. The forecast lead is its own switch with its own evaluation arm. The
   **sun's feed-forward** (`control_house_curve_use_sun`) is **locked in the code**
   (`house_curve_sun_locked`) until the forecast irradiance is evaluated against the room;
   unlocking is a code change in a release. The sun is learned always, because without it the
   heat-loss figure is wrong (too high, and the free heat far too high).
5. **The integrator fix applies always.** The room PI's integrator freezes while ovenbird's
   setpoint does not reach the pump, and starts at 0 at go-live after a gap in which
   another controller may have steered the room. It is a bug fix independent of the house
   curve (`control_gap`, `integral_reset_k`, `control_feedback_go_live_reset_after_s`).
6. **The room PI stays**, with an integral limited to 1.5 K while the house curve is applied.

## Why

- The first night of a live trial showed the room PI cannot be the only teacher: its integral
  had wound to its negative limit during Shadow, where ovenbird's setpoint never reached the
  pump, and unwound slowly after go-live. The correction a house needs depends on the
  outside temperature, the house's characteristics and the weather ahead, not on an integral
  that changes slowly.
- The simple parts are identifiable from days the house has already lived: heat loss and the
  floor from the basics' daily fits, the calibration from days the room held its target.
- The cycling calibration is needed because the floor figure is fitted on compressor-on
  hours: at low load the mean heat at a setpoint is lower than that figure says, and a curve
  without the calibration is too cold.

## Alternatives rejected

- **Reset only the integral at go-live.** Fixes the first night, not the dependence on the
  weather. Kept as the integrator fix.
- **Auto-approval.** The candidate's band at -10 °C is wider than a threshold that would let the
  system change itself, and the 2026-11-14 rule is the owner's. A later release can add it
  with limits.
- **The learned dynamic model again.** See the next section.

## Why this is not the removed house model

The three-node model of 0.5.0 and its sun water feed-forward failed their evaluation on
comfort and compressor starts. The house curve asks less: steady-state daily balances, three
to five readable parameters each with a band, a bound of 3 K on the configured curve and the
safety limits in front, the PI kept for what the curve cannot know, and the paired evaluation of
the model plan as the gate. Dynamics stay with the PI and the simple forecast lead. The
removed model's code, learner and file format do not come back.

## Consequences

- New settings `control_house_curve_*` and `control_forecast_lead_*`, and the table
  `house_curve_candidate` in `config.db` (created idempotently; `user_version` stays 4, so
  0.10.1 starts on the same file; the live check reads "schema 4 + table `house_curve_candidate`").
- New endpoints `GET insight/house-curve` and `/forecast`, `POST control/house-curve/approve`,
  `rollback` and `refit`, the MCP tool `get_house_curve`, the Insights page and the
  Settings → Heating card.
- Every decision record can carry the `house_curve_*`, `outside_effective_*`, `control_gap`
  and `integral_reset_k` keys.
- The day shift, the stove mode and the safety stage are unchanged.
- Rollback: set the mode to `off` (instant), roll back to the previous approved parameters, or
  redeploy 0.10.1.
