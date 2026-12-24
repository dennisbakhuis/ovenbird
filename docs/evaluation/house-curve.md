# House curve: evaluation

Status: method of the calibration analysis (WS1) and the results of the simulator
evaluation (WS8, "Simulator evaluation" below). The evaluation did not pass mode `on`, so
the release locks it and ships the house curve as advice only.

The house curve computes the water setpoint from what the house loses and what the floor
delivers, instead of a fixed heating curve:

```
Q     = max(0, H x (target - T_eff) - G)
water = target + Q / K_s + c(Q)
c(Q)  = c_full + c_cycle x max(0, 1 - Q / Q_full)
```

- `H` is the heat loss per kelvin (W/K) and `G` the free heat (W), from the daily heat
  balance.
- `K_s` is the emitter figure on the supply temperature (W/K), from the hours in which the
  compressor ran throughout.
- `c(Q)` is the cycling calibration. It is learned from the days themselves: the setpoint
  that was in force, against the heat that the floor actually took in on that day.
- `T_eff` is the effective outside temperature: the measured value blended with the
  forecast (see "Forecast lead").

It is a steady-state model with a handful of parameters. Dynamics stay with the room
feedback (PI). This page describes how the parameters and the defaults were chosen from
recorded data. House-specific numbers stay in the local report next to the recordings;
this page gives only what was found, and the simulator's own numbers.

## Data

- Two spans of recorded data: an autumn span controlled by another controller, and a
  winter span in Shadow (the other controller still in charge), plus the first night under
  ovenbird's own control.
- Signals:
  - the room sensor (0.2 K steps, reported on change);
  - the pump's own outside sensor (integer, toggling);
  - inlet, outlet, flow, compressor frequency, water target, defrost and three-way valve
    state;
  - irradiance (an archive for the autumn span; for the winter span the stored forecast
    hour closest to its issue time);
  - the stored hourly forecasts (temperature and irradiance, issued every hour, about
    52 h ahead).
- Exclusions, as in `insight/basics.py`:
  - wood-stove episodes plus a 12 h tail;
  - away periods;
  - days with less than 80 % coverage;
  - days without real heating (below 250 W, or less than 4 K between room and outside).
- Heat into the loop is `derived/heat_delivered_w` (flow x spread, zero while the
  compressor stops), as the service computes it. The analysis checked how much the
  outlet-inlet sensor offset matters. It shifts `H` and `K` together, by a similar share.
  The setpoint the curve gives is insensitive to it, as long as `H`, `G`, `K_s` and `c`
  come from the same heat signal. Never mix parameters fitted on different heat
  definitions.

## Heat loss: `H`, `G` and the sun

- **Basic fit:** least squares of the mean loop heat against room minus outside, over
  non-overlapping 48 h windows of qualifying days. This is the same fit as basics:
  - one robust pass that drops points beyond 3.5 robust standard deviations;
  - near-balance windows dropped.
- **Sun term:** the same fit with the mean irradiance as a second regressor,
  `P = H dT - G0 - a x GHI`.
- **What the sun term changes:** over a window that runs from autumn into winter, the
  milder days were also the sunnier ones. The fit without irradiance then reads `H` too
  high and `G` far too high. The two lines agree inside the data,
  but they part when extrapolated to the design temperature. With the sun term, `H` and
  `G0` stay stable when the window moves. The sun coefficient `a` is significant
  only while the window holds days with real sun. In a December-only
  window it cannot be identified.
- **Stability:**
  - refits over short rolling windows (14 or 30 days) scatter widely, because the span of
    outside temperatures is too narrow;
  - 60-day windows stay stable.

## Emitter: `K`

`K` is fitted through the origin, on run hours: the compressor ran through the hour and
through the hour before, with no defrost and no hot water. The fit is the loop heat
against the mean water temperature minus the room. The standard error is clustered by day.

`K_s = K / (1 + K / 2W)` converts it to the supply temperature, where `W` is the loop's
flow capacity. `K` drifted over the months (operating range, flow). The
learner therefore uses the `K` of its own window.

## The cycling calibration `c(Q)`

On days with low load the pump cycles. The time-mean heat at a given setpoint then falls
below `K_s x (setpoint - room)`. The run-hours figure alone therefore asks too little water
temperature.

Per qualifying day, the excess is `delta = mean setpoint - mean room - Q / K_s`, where
`Q` is the day's mean loop heat. Plotted against `Q`, this excess has a hinge shape:

- it is small and roughly constant above the load at which the pump runs most of the
  time;
- below that load it rises steeply, to a few kelvin extra near zero load.

Five calibration variants were compared on the error of the predicted daily mean setpoint
against the setpoint that was in force:

| Variant | Form |
|---|---|
| naive | `Q / K_s` (what basics' emitter table implies) |
| constant | `Q / K_s + c` |
| linear | `c0 + Q / K_eff` (one regression of setpoint minus room on heat) |
| outside | `Q / K_s + c(outside)` |
| **hinge** | `Q / K_s + c_full + c_cycle x max(0, 1 - Q / Q_full)` |

Each variant was scored two ways:

- leave one week out (every parameter refitted without that week);
- forward in time, fitted only on the 60 days before each day.

The results:

- **naive:** asks systematically too little water, most of all at low load. This is the
  first live night's failure.
- **linear:** almost as good as the hinge in error. But its two parameters move strongly
  with the season (`c0` moved a lot between autumn and winter), which makes a poor candidate to
  approve.
- **hinge:** the lowest error, both on average and in the tail. Its two parameters stay
  put across windows.

The result is flat in `Q_full` around the default of 4 kW. It is a setting, not a learned
value.

## Forecast lead

- **Lag analysis:** a distributed-lag regression of the hourly room change on the hourly
  loop heat and the outside temperature.
  - The delivered heat acts on the room sensor within a few hours.
  - The outside temperature acts within a few hours too.
  - The loss responds about as fast as the heat arrives, so the ideal `T_eff` is the
    outside temperature of the next few hours. A long lead is not needed.
- **The measured filter's lag:** the measured outside temperature passes a 4 h
  exponential filter, so `T_eff` today lags by hours.
- **Forecast bias:** the pump's outside sensor reads differently from the forecast, with
  a bias that changes from week to week. The forecast is
  bias-corrected with the 24 h running mean of (measured - forecast at lead 0). The
  3 K disagreement check is applied after that correction.
- **Comparison:** the candidates were compared with the measured outside temperature at
  `t + L`, for `L` from 0 to 6 h:
  - the filtered measured value;
  - forecast means over the next 3, 6, 9 and 12 h;
  - blends of the two;
  - a perfect forecast, the measured future, as an upper bound.
- **Result:** the blend of 0.7 x (bias-corrected forecast mean over the next 6 h) with
  0.3 x the filtered measured value beat the filtered value for every `L >= 1 h`. It cut
  the error clearly at a lead of a few hours, and it was equal at `L` = 0. The perfect
  forecast shows there is room for about the same gain again.
- **Size of the effect:** an error of 1 K in `T_eff` moves the setpoint by `H / K_s`,
  a fraction of a kelvin for a floor-heated house. So the forecast is a small gain next to the calibration.

## Backtest

For each qualifying day, the curve's setpoint (target = the day's mean room, `T_eff` = the
day's mean outside) was compared with the day's mean setpoint that was in force. That
setpoint held the room close to its target on most days. The error distribution and the per-day
series are in the local report. The first live night was replayed hour by hour with the
real forecasts.

## Defaults derived

| Setting | Default | Reason |
|---|---|---|
| `max_deviation_k` | 3 K | the curve stayed close to a well-set fixed curve; a 3 K limit leaves room for that and caps a wrong-parameter error |
| `integral_limit_with_house_k` | 1.5 K | covers the curve's 95th-percentile daily error plus margin |
| `lead_h` | 6 h | forecast weight 0.7, measured weight 0.3; bias-corrected, fallback after 3 K disagreement |
| `cycling_full_load_w` (`Q_full`) | 4 kW | the result is flat around this value |
| learner window | 60 days | 14 and 30 day windows were not stable |

A candidate needs at least:

- 10 windows of 48 h (20 qualifying days), spanning at least 6 K of room minus outside;
- a credible `K`: at least 100 run hours on at least 7 days;
- at least 14 calibration days.

Parameters the window cannot identify fall back to a prior and are marked as such:

- `c_cycle` when fewer than 3 calibration days lie below `Q_full`;
- the sun coefficient when the window's daily irradiance hardly varies.

## Limits

- **Narrow span of outside temperatures:** the recorded outside temperatures cover only
  a mild autumn and early winter. The design point (-10 °C) is an extrapolation, with a
  wider band.
- **Room sensor resolution:** the room sensor's 0.2 K steps limit the dynamic (lag)
  analysis more than the daily balances.
- **Another controller's cycling:** the calibration describes the cycling under the
  controller that was in charge. Only one night of ovenbird's own cycling exists. It sat
  a little above the fitted hinge, within the scatter.

## Simulator evaluation (WS8)

The question: may the house curve drive the water (`control_house_curve_mode` `on`), with
or without the forecast lead and the sun? The simulator evaluation compares each arm with
the configured curve on the same weather, the same sensor noise and the same plant. It
uses the closed-loop harness and the three-valued gate of the
[model-plan evaluation](model-plan.md). Run it with `make evaluate-house-curve` (about
35 minutes on 11 cores). The outputs land in the git-ignored
`capture/captures/evaluations/house-curve/`. Add `HC_EVAL_ARGS="--arms C D"` to rerun
only some arms.

### Method

- **Plant:** the reference plant of the closed-loop harness (3-node building, mixed
  floor, heat loss 145 W/K, internal gains 325 W, a solar aperture of 3.5 m²). The pump's
  outside sensor reads 1 K low while the compressor runs and is rounded to whole degrees.
- **Controller:** the core controller in `auto`, with the mixed preset curve
  ((-10, 39), (0, 34), (15, 25)) and the same room PI defaults in every arm (kp 2, ti 6 h,
  comfort 21 °C). Each run lasts 8 days and the first day is not counted.
- **Arms:**
  - A: the configured curve with the room PI. This is the baseline.
  - B: house curve `on` with the room PI, its integral capped at 1.5 K.
  - C: B with the forecast lead (realistic forecast).
  - D: C with the sun feed-forward, unlocked only inside the evaluation.
  - `noise`: A with another sensor-noise seed. It calibrates the gate.
- **Parameters:** the real learner (`ovenbird.housecurve.learner.learn`) runs on
  60 simulated warm-up days (December weather, the configured curve in charge). Its
  credible fit on warm-up seed 0 drives the arms. Two more seeds show the spread. The
  plant's true values (the "oracle") run as a second set in B and D.
- **Forecast:** the harness builds a stored forecast from the simulated weather, on the
  same path the service uses. Two error models:
  - perfect;
  - realistic: a bias that drifts about ±1.5 K over days, noise that grows with the lead,
    and a daily irradiance error of about 40 %.
- **Faults (stress):**
  - no forecast at all;
  - a stale forecast (an outage over 35 to 70 % of the run);
  - a forecast 3 K too warm ahead;
  - a cold snap the forecast does not know (`unforecast_snap`);
  - a clear-sky forecast on overcast days (`false_sun_cold`).
- **Wrong parameters (stress):** `H` ×0.7 and ×1.3, `K` ×0.7 and ×1.3, `c_cycle` ×0.5
  and ×1.5, in `cold` and `mild`.
- **Go-live:** 7 days of shadow mode under another controller, then `auto` with the
  curve. Only the 3 days after the switch are counted.
- **Cells:**
  - credible: the five core weathers `cold`, `mild`, `cold_front`, `warm_front` and
    `sunny_mild`, plus go-live;
  - stress: the faults, the forecast stress weathers and the wrong parameters.

  Each cell runs 24 paired replicas. A cell still inconclusive on starts gets 24 more.
- **Criteria and verdict:** the margins are those of the model plan.

  | Criterion | Margin per day |
  | --- | --- |
  | Kh below comfort - 0.5 K | 0.15 Kh |
  | Kh below comfort | 0.5 Kh |
  | compressor starts | 0.5 |
  | electricity | 2 % |
  | command writes | 20 % |

  The verdict rule was fixed before the run:
  - **FAIL** if any cell (credible or stress) FAILs, or a pooled cost criterion FAILs.
  - **PASS** if no cell FAILs, every credible cell PASSes both comfort criteria, and the
    pooled credible costs pass.
  - **INCONCLUSIVE** otherwise.

  The benefit (Δ Kh above + 2 × Δ Kh below, per day; negative is better) is reported. It
  is not required.
- **Clamp:** C and D were run with the released clamp: the intersection of
  configured(`T_eff`) ± 3 K and configured(filtered outside) ± 3 K.
  - B is the same under both clamps: without the forecast lead, `T_eff` is the filtered
    value.
  - A first run with the band centred on `T_eff` alone gave the same verdicts. C's
    pooled Δ below was then +0.17 Kh/day and D's -0.31.
  - In that run the setpoint left the measured band on 37 % of the ticks in `cold`,
    and on up to 45 % in `sunny_mild` with the sun.

### Learner against the plant

| | H (W/K) [band] | G (W) | K (W/K) | c_full (K) | c_cycle (K) | sun (W per W/m²) |
| --- | --- | --- | --- | --- | --- | --- |
| warm-up seed 0 (used) | 138 [125, 152] | 340 | 281 | -1.11 | 3.47 | prior |
| warm-up seed 1 | 147 [137, 157] | 539 | 281 | -0.15 | 1.05 | prior |
| warm-up seed 2 | 139 [124, 155] | 467 | 289 | -1.45 | 4.13 | prior |
| plant (oracle) | 145 | 399 | 285 | -0.63 | 1.50 | 3.5 |

- **`H` and `K`:** the learner recovers both within about 5 %. The true `H` lies inside
  the band on every seed.
- **Trade-off between `G` and `c`:** `G` and the two `c` values trade off against each
  other. The resulting setpoint agrees better than the single values do.
- **The sun:** a winter warm-up hardly varies the irradiance, so the sun coefficient
  stays at its prior (a generic starting value, not this plant's). It is several times
  the plant's value.
- **Learned curve against the configured one:** on this plant the learned curve sits
  about 1.5 to 2.7 K below the configured one. In A the room PI carries that difference
  as its integral.

### Verdicts

Pooled credible mean of arm minus A, per day, with 95 % intervals:

| Arm | Δ below (Kh) | Δ below -0.5 K (Kh) | Δ starts | Δ electricity | Δ writes | benefit | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| noise | -0.06 [-0.13, +0.01] | -0.02 [-0.05, -0.00] | -0.04 [-0.16, +0.08] | -0.1 % [-0.3, +0.1] | -2.2 % [-5.3, +1.2] | -0.14 | **PASS** |
| B | +1.43 [+1.31, +1.54] | +0.30 [+0.26, +0.33] | +0.33 [+0.20, +0.47] | -0.8 % [-1.0, -0.7] | +7.6 % [+3.7, +11.9] | +2.21 | **FAIL** |
| C | +0.20 [-0.04, +0.42] | +0.01 [-0.04, +0.06] | +0.08 [-0.14, +0.29] | -3.2 % [-3.4, -3.0] | -25.7 % [-29.7, -21.4] | -0.72 | **FAIL** |
| D | -0.13 [-0.31, +0.04] | +0.04 [-0.00, +0.08] | +0.22 [+0.04, +0.40] | -3.2 % [-3.4, -3.0] | -17.0 % [-19.9, -13.9] | -1.56 | **FAIL** |

- **`noise`:** the gate passes it in every cell, so the margins are not too tight.
- **B: house curve on, measured outside temperature.**
  - It FAILs 9 of 12 credible cells and the other 3 are inconclusive. The oracle
    parameters fail just as the learned ones do.
  - In `cold` its mean setpoint is within 0.1 K of A's. The loss is not in the level but
    in the dynamics and the integral cap. The room runs about 0.1 K lower on average and
    dips deeper on fronts and sunny days.
  - `below -0.5 K` rises by +0.31 Kh/day on `cold_front` and by +0.76 on `sunny_mild`.
    Without the sun feed-forward the free heat holds the mean sun, so the curve
    under-heats on dull days and on the evenings after sun.
  - Go-live adds 1.5 starts per day.
  - Wrong parameters fail in 8 of 12 stress cells. Too low an estimate under-heats
    against the 1.5 K integral cap. Too high an estimate costs +4 to +8 % electricity.
  - A 3 K integral cap (screened) does not rescue B: the credible cells still FAIL in
    `cold`, `cold_front`, `warm_front` and `sunny_mild`.
- **C: with the forecast lead.**
  - Its pooled credible mean passes every criterion and beats A on electricity (-3.2 %)
    and writes (-26 %). It is clearly better in `mild` (-1.0 Kh below per day).
  - The credible cells: 3 PASS, 7 INCONCLUSIVE and 1 FAIL. The FAIL is `sunny_mild`
    with the realistic forecast: +1.0 Kh below and +0.23 below -0.5 K per day. Fronts
    and `cold` with a perfect forecast are inconclusive.
  - In stress it FAILs on a cold snap the forecast does not know (+1.6 Kh below per
    day). It also FAILs without a forecast: it then falls back to B.
  - A forecast 3 K too warm ahead stays inconclusive. Over-estimating `H` or `K` costs
    +3.5 to +8 % electricity.
  - The forecast lead acts only through the house curve, so with mode `on` locked it
    changes nothing in the controller.
- **D: with the sun feed-forward.**
  - Its pooled comfort is about equal to A's (-0.13 Kh below per day). The `cold`,
    `mild` and `cold_front` cells pass.
  - It FAILs `sunny_mild`, the case it is meant for, with the learned (prior)
    coefficient: +1.1 starts/day and +0.16 below -0.5 K.
  - It also FAILs `sunny_mild` with the plant's true coefficient: +1.6 Kh below and
    +0.51 below -0.5 K per day.

### What was locked

- **Mode `on` is locked** (`HOUSE_CURVE_ON_LOCKED`, validation code
  `house_curve_on_locked`). The service refuses a change to `on` (validate, apply, import,
  quick save). A configuration that still holds it, stored or in the environment, loads with
  a warning and runs as `advise`; nothing else in it is dropped. `advise` and `off` are
  unchanged. The release ships advise only.
- **The forecast lead is left as is:** it only feeds the advised curve while `on` is
  locked. Its numbers make it the first candidate for a next evaluation, together with a
  fix for sunny days and for the fallback without a forecast.
- **The sun stays locked** (`SUN_LOCKED`): D failed on sunny days even with the true
  coefficient.

### Limits

- One reference plant and one configured curve. The curve here sits about 2.5 K too warm
  for the plant. A curve already close to the house leaves the PI less to correct and
  may change B's relative result.
- The gate measures against A, whose room runs about 0.1 K above comfort on this plant.
  Part of B's comfort loss is the room held closer to the target. A room-target shift of
  -0.3 K fails the same gate with +1.87 Kh/day, so B's +1.43 is of that order.
- The warm-up is winter weather only, so the sun coefficient is a prior.
- The forecast error model is synthetic. The recorded forecasts were analysed in
  "Forecast lead" above, not replayed in closed loop.
- 24 replicas per cell (48 on starts). The cost criteria have wide intervals in single
  cells.
- The owner's recorded weeks were replayed only open-loop (curve setpoints against the
  setpoints that held the room). Those numbers stay in the local report.

### What this means for the owner

- The house curve can run in `advise` and show its numbers next to the configured
  curve: the heat-loss line against the outside temperature and the forecast correction.
  It does not drive the water in this release, and `on` is refused.
- In the simulator, the plain house curve (B) kept the room slightly cooler than the
  configured curve with the PI, even with perfect parameters, while saving almost no
  electricity. That is why it stays off.
- The forecast lead (C) is the promising part: in the simulator it used about 3 %
  less electricity and wrote the setpoint a quarter less often, at the same comfort on
  average. But it failed on bright spring days and on cold snaps the forecast missed.
  It also fails whenever the forecast is missing.
- Before `on` is unlocked, a next evaluation should:
  - fix the sunny-day dip;
  - keep the PI's full integral as the fallback when the forecast is missing;
  - be checked against the owner's own weeks.
