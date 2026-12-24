# House curve: evaluation

Status: method of the calibration analysis (WS1). The simulator evaluation (WS8) adds its
results below. Nothing on this page switches the house curve on.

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
recorded data. House-specific numbers stay in the local report next to the recordings.
Ranges are given here only as generic orders of magnitude.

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
  milder days were also the sunnier ones. The fit without irradiance then reads `H` about
  10-15 % too high and `G` several times too high. The two lines agree inside the data,
  but they part when extrapolated to the design temperature. With the sun term, `H` and
  `G0` stay stable when the window moves. The sun coefficient `a` is significant
  (|t| of 3 to 5) only while the window holds days with real sun. In a December-only
  window it cannot be identified.
- **Stability:**
  - refits over rolling 14-day windows scatter by tens of percent, because the span of
    outside temperatures is too narrow;
  - 60-day windows stay within about ±10 %.

## Emitter: `K`

`K` is fitted through the origin, on run hours: the compressor ran through the hour and
through the hour before, with no defrost and no hot water. The fit is the loop heat
against the mean water temperature minus the room. The standard error is clustered by day.

`K_s = K / (1 + K / 2W)` converts it to the supply temperature, where `W` is the loop's
flow capacity. `K` drifted by about 10 % over three months (operating range, flow). The
learner therefore uses the `K` of its own window.

## The cycling calibration `c(Q)`

On days with low load the pump cycles. The time-mean heat at a given setpoint then falls
below `K_s x (setpoint - room)`. The run-hours figure alone therefore asks too little water
temperature.

Per qualifying day, the excess is `delta = mean setpoint - mean room - Q / K_s`, where
`Q` is the day's mean loop heat. Plotted against `Q`, this excess has a hinge shape:

- it is roughly constant (a few tenths of a kelvin) above the load at which the pump runs
  most of the time;
- below that load it rises steeply, to about 2.5-3 K extra near zero load.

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

- **naive:** a systematic bias of about -1 K, and about -2 K at low load. This is the
  first live night's failure.
- **linear:** almost as good as the hinge in error. But its two parameters move strongly
  with the season (`c0` halved between autumn and winter), which makes a poor candidate to
  approve.
- **hinge:** the lowest error (RMSE about 0.5 K, 95th percentile about 1 K). Its two
  parameters stay put across windows.

The result is flat in `Q_full` between about 4 and 5 kW for the recorded heat pump. It is
a setting, not a learned value.

## Forecast lead

- **Lag analysis:** a distributed-lag regression of the hourly room change on the hourly
  loop heat and the outside temperature.
  - The delivered heat acts on the room sensor within roughly 0-3 h.
  - The outside temperature acts within roughly 1-4 h.
  - The loss responds about as fast as the heat arrives, so the ideal `T_eff` is the
    outside temperature of the next few hours. A long lead is not needed.
- **The measured filter's lag:** the measured outside temperature passes a 4 h
  exponential filter, so `T_eff` today lags by hours.
- **Forecast bias:** the pump's outside sensor reads differently from the forecast by
  about a kelvin, with a bias that changes from week to week. The forecast is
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
  the RMSE by about a third at `L` = 2-4 h, and it was equal at `L` = 0. The perfect
  forecast shows there is room for about the same gain again.
- **Size of the effect:** an error of 1 K in `T_eff` moves the setpoint by `H / K_s`,
  about 0.6 K. So the forecast is a small gain next to the calibration.

## Backtest

For each qualifying day, the curve's setpoint (target = the day's mean room, `T_eff` = the
day's mean outside) was compared with the day's mean setpoint that was in force. That
setpoint held the room within ±0.3 K on most days. The error distribution and the per-day
series are in the local report. The first live night was replayed hour by hour with the
real forecasts.

## Defaults derived

| Setting | Default | Reason |
|---|---|---|
| `max_deviation_k` | 3 K | the curve stayed within about 1-2 K of a well-set fixed curve; a 3 K limit leaves room for that and caps a wrong-parameter error |
| `integral_limit_with_house_k` | 1.5 K | covers the curve's 95th-percentile daily error (about 1 K) plus margin |
| `lead_h` | 6 h | forecast weight 0.7, measured weight 0.3; bias-corrected, fallback after 3 K disagreement |
| `cycling_full_load_w` (`Q_full`) | 4 kW | flat optimum 4-5 kW for the recorded heat pump |
| learner window | 60 days | 14 and 30 day windows were not stable |

A candidate needs at least:

- 10 windows of 48 h (20 qualifying days), spanning at least 6 K of room minus outside;
- a credible `K`: at least 100 run hours on at least 7 days;
- at least 14 calibration days.

Parameters the window cannot identify fall back to a prior and are marked as such:

- `c_cycle` when fewer than 3 calibration days lie below `Q_full`;
- the sun coefficient when the window's daily irradiance hardly varies.

## Limits

- **Narrow span of outside temperatures:** the recorded outside temperatures cover
  roughly 0 to 16 °C. The design point (-10 °C) is an extrapolation, with a band of about
  ±1.5 K.
- **Room sensor resolution:** the room sensor's 0.2 K steps limit the dynamic (lag)
  analysis more than the daily balances.
- **Another controller's cycling:** the calibration describes the cycling under the
  controller that was in charge. Only one night of ovenbird's own cycling exists. It sat
  about 0.6 K above the fitted hinge, within the scatter.
