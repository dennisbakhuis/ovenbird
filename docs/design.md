# Heat-pump controller — clean-slate design (two review rounds merged)

## Context

A Panasonic Aquarea (heating only, via a HeishaMon board on MQTT) is controlled today by a
Node-RED flow. Goal: an **open-source** controller, designed
from scratch, that keeps running when Home Assistant restarts, has its own UI, shows up inside
HA, heats smartly (schedules, weather forecast, dynamic prices, solar pre-heat), and can be
**open-loop runs on recorded data** with every decision explainable. Everything except HeishaMon is
optional and configured in a setup wizard. Existing code in this repo is deleted; `capture/`
stays (recorder deployed; the recording is the modelling and open-loop dataset).

Reviews (2026-11-14): round 1 — security, control/HVAC, software architecture,
reliability/HA platform, energy optimisation/UX; round 2 — Aquarea/HeishaMon practitioner
(checked against HeishaMon's documented and observed behaviour), data scientist, open-source maintainer, red team.

Owner decisions: Python 3.14 + asyncio; Svelte 5 + TypeScript UI; this repository;
production = standalone container (optional HA app); full UI incl. history and house
insight; optional inputs from HA entities by default (MQTT alternative); emitter type is a
setting; rule planner live first, LP optimiser in shadow until it wins; goal is a *better*
controller, not a copy of the existing one. Round-2 decisions: **core control first** (smart features
right after cut-over); **supervised winter trials** this winter with the existing controller on standby;
HA write path via a **custom integration** (MQTT discovery entities stay read-only);
identification experiments **free-float night + setpoint steps** (no live A/B blocks).

## Example installation

The tracked tree describes an example installation, not a real one. The values of the
install a recording was made on stay next to the recording in the git-ignored local
settings (`capture/README.md`, "Local settings") and in a local note under `docs/local/`
(git-ignored).

- House and pump: the simulator's example house (`ovenbird_sim.heishamon.reference`), a
  130 m² semi-detached Dutch house to the building code of the 2000s (UA about 145 W/K,
  time constant about 50 h), underfloor heating downstairs and radiators upstairs, with a
  5 kW Panasonic Aquarea J monobloc (WH-MDC05J3E5).
- Room sensor: `sensor.living_room_temperature` (a Zigbee temperature and humidity sensor
  via HA), sensor profile **`on_change`**: step 0.1 K, no heartbeat, liveness from
  `sensor.living_room_humidity`, silence limit 24 h. With a fixed 1800 s staleness rule
  such a sensor looks stale most of the time; with this profile room feedback stays active.
- Comfort 21.0 °C on that sensor, acceptable down to 0.5 K lower; emitter preset `mixed`;
  minimum water setpoint 24 °C.
- Pump duty on: 159 heating / 102 idle (example values, 50 % and 20 % on the common
  dashboard scale `64 + 1.9 × %`; toggle and values configurable). **During a defrost no
  pump-duty command is sent**: the pump drives its
  own duty then and ignores the setting, and returns to the setting by itself within
  seconds after the defrost (verified on recorded data).
- Stuck-warm rule (phase-2 gate): the room feedback's cooling authority is the smaller of
  a ramp on the proof-of-life age (full to 3 h, zero from 8 h) and a ramp on the held time
  (full to 12 h, zero at the 24 h silence limit); a stale room value keeps a positive
  integrator, fading over 24 h. The plausibility cross-check against
  `main/Room_Thermostat_Temp` is on (latched until the room value has changed and agrees
  with it again).
- **No outcome claims yet.** Counterfactual comparisons on recorded data do not support a
  claim on energy or compressor starts yet: held-out folds still fail, cycling fidelity is
  short and part of the simulated heat lies outside the COP map's joint support. Known events (wood-stove fires, `ovenbird_sim.data.events`) are
  left out of the fits and gates and reported.

## How the current system works (reference)

As seen in the recorded data:
- Pump in **Direct mode** (`Heating_Mode`=1). The existing controller computes the water
  setpoint and writes `SetCurves {"zone1":{"heat":{"target":{"high":N}}}}` (every recorded
  command); `Z1_Heat_Request_Temp` / `Z1_Water_Target_Temp` follow. The stored curve is
  unused.
- The setpoint follows the outside temperature with a correction on the room temperature;
  while the compressor runs most commands are small corrections of it.
- `SetMaxPumpDuty` with a running and an idle value, also sent during defrosts, without
  effect (the pump drives its own duty during a defrost).
- Absent: minimum run times, forecast, prices, PV.
- Pump's own start/stop rule: the flow's comment documents on at inlet ≤ SP − 4 and off at
  outlet ≥ SP + 2 for 3 min. The plant model fits its own start and stop margins per install;
  the example house uses generic inverter values (`ovenbird_sim.heishamon.reference`).

## Supported configurations (v1)

One heating zone, heating only, Direct mode, °C, no buffer tank or mixing valves; tested on
one Aquarea J monobloc first. Not supported in v1: zone 2, cooling, buffer tanks, bivalent/backup
heater logic, DHW optimisation. **DHW**: DHW control is out of scope for now and open for
contributions (the author does not use hot water). Today the controller never writes DHW
settings; DHW runs (`ThreeWay_Valve_State`) are treated like defrost (all feedback frozen). The wizard reads
`main/*` (`Heat_Pump_Model`, zones, operating mode, buffer) and refuses or warns on
unsupported topology. Capabilities per model are data-driven.

## Core design principles

1. **Direct mode; the controller owns the water setpoint**, as a sum of named terms.
   Register chosen by a phase-0 spike: in Direct mode write `SetZ1HeatRequestTemperature`
   and `SetCurves target.high` and see which `Z1_Water_Target_Temp` follows; prefer the heat
   request register (keeps the stored curve intact). Every write gated on a fresh
   `Heating_Mode` (a "30" in compensation mode means +30 K shift); mode change → hold + alarm.
   HeishaMon does no range check (a `SetCurves` value goes to the pump unchecked), so the adapter sends only
   clamped integers. Write budget per day is a KPI with an alarm (EEPROM wear is unproven
   but cheap to bound).
2. **Fallback = stateless envelope rule on HeishaMon** (rules cannot see MQTT, so no
   heartbeat): a `setTimer` loop computes a conservative curve from `@Outside_Temp` and
   rewrites the setpoint only when it is outside [curve − X, curve + Y] or above the hard
   maximum. Works with WiFi/broker/service down. The core clamps to the same envelope; the
   controller recognises rule corrections via `Z1_Water_Target_Temp` (not a foreign writer).
   The service renders the rule text from its safety limits and the owner pastes it on the
   board ([deploy.md](deploy.md#envelope-rule)); the service cannot see or install the
   rule, so each installation proves it in the trial by stopping the service.
3. **Single writer**: foreign-writer detection by read-back mismatch (covers another
   controller such as a Node-RED flow, the Panasonic remote, a CZ-TAW1) → hold + alarm;
   broker ACLs as documented hardening. In shadow, the existing controller is the expected
   writer (no alarm).
4. **Pure core, async shell**: `step(state, inputs, now) → (state, commands, decisions)`;
   live, shadow, open-loop run, counterfactual replay and simulation run the same core.
5. **Every decision is explainable** (see Decision record).
6. **Degradation ladder**: optimiser plan → rule plan → schedule + curve + room feedback →
   curve only (room temp stale, e.g. HA restarting) → HeishaMon envelope (service down).
7. **Features follow inputs**: each optional input unlocks features; missing ones degrade.

## Safety limits (emitter-aware)

- Hard max supply temperature per emitter type: screed default 40 °C, wizard warns > 45 °C;
  alarm on `Main_Outlet_Temp` overshoot as well as on the setpoint; docs recommend a
  mechanical floor limit thermostat.
- Flow: alarm on `Pump_Flow` below a model-dependent minimum while the compressor runs;
  docs require at least one always-open loop (closed radiator valves → H62).
- Pump power (owner decisions 2026-12-19): the wall panel is the general override. A
  pump switched off at the panel (`Heatpump_State` 0 that ovenbird did not cause) turns
  the whole system off: the controller refuses (`pump_off_panel`), sends nothing, holds
  its integrator and the stove detection, the comfort-floor alarm is suspended and the
  info alarm `pump_off_panel` shows; switched on again, control resumes (start ramp,
  integrator kept). ovenbird itself switches the pump off (`SetHeatpump 0`) only through
  the opt-in power-off rule below; otherwise "off" is a low setpoint. Frost protection
  is no reason against it: the pump runs its own frost protection while it has mains
  power, switched off or not.
- Defrost and DHW: freeze PI, start ramp and setpoint decreases; exclude from COP and
  energy-signature fits. Pump duty: during a defrost the pump sets its own duty and ignores
  the setting, so no pump-duty command is sent at all (neither direction; the desired duty
  is kept and applies again after the defrost); a DHW run counts as running (the heat duty
  stays, never lowered to idle).
- Monitor `Error`, `Room_Heater_State`, `Internal_Heater_State` (alarm + cost the backup
  heater), surface `Heating_Off_Outdoor_Temp` (pump summer cut-off).
- Refuse control when `Operating_Mode_State` is not heat.

## Control design (real-time loop, every 60 s)

Setpoint = **curve(outside, time-filtered)** + **room feedback** + **plan term** + **start
ramp**, then clamps, rounding with hysteresis, deadband ≥ 1 K and dwell.
- Curve: piecewise-linear, user-editable; initial points imported from the pump's stored
  curve.
- Room feedback: PI on room error (target = the room target in effect, comfort or a
  scheduled target, + plan room offset), clamped
  ±3 K water (opt-in: a separate upper limit up to +15 K, like HeishaMoNR's incremental
  setpoints, with the integrator's upper clamp scaled with it), anti-windup, frozen during defrost/DHW and when room temp is stale or
  implausible: the held offset (positive integrator plus the P part of one sensor step,
  at most 0.4 K) then stays applied, fading to zero over 24 h, and cooling integrated
  since the sensor's last proof of life is undone. Integer output with rounding
  hysteresis to avoid limit cycles. Opt-in room-sensor fallback (HeishaMoNR's room input
  selector): after 5 h without a trusted room value the pump's
  `main/Room_Thermostat_Temp` drives the PI while it is fresh, plausible (5–35 °C, not a
  constant default) and moving, minus the cross-check's learned offset; reduced trust, so
  the wood-stove detection, the pump power-off and plan slices never act on it.
- Room trend (opt-in, `control_feedback_trend_*`, off by default): a derivative on the
  measured room, not on the error, so a target step (schedule, plan, boost, away) never
  kicks it. A screed floor answers hours after a setpoint change, and a PI that sees only
  the current error pushes late when the room starts to fall and backs off late when it
  rises fast. Two first-order filters of the room value (30 and 90 min) give the slope as
  `(fast − slow) / (τ_slow − τ_fast)` (each filter lags a ramp by its own time constant);
  the term is `trend_k = clamp(−Td · slope, ±0.3 K room)` and the PI works on
  `kp · (error + trend_k) + I`, while the integrator still integrates only the error. The
  filters advance with the tick's time and hold the room value between reports, so an
  `on_change` sensor's 0.05 K staircase gives a slope that ripples around the ramp rate
  rather than jumping per report. The term is 0 and both filters start again from the
  room value while the room value is not trusted or the pump's thermostat stands in for
  it, during a wood-stove episode and its tail, while the summer switch is on, at the
  go-live after a gap in control and after a gap in ticks longer than
  `max_integration_step_s`. The room feedback's note says, for example, "trend −0.08 K/h
  → +0.30 K"; the record carries `room_slope_k_per_h`, `trend_k` and `trend_frozen_by`.
  With `Td` 0 nothing is recorded and the decisions are those without the term.
- Plan term: planner works in **room-temperature offsets**; with a room sensor they shift
  the PI target, without one they map to water via the curve's sensitivity.
- Start ramp (on by default for high-mass emitters): setpoint tracks just under outlet for
  the first N min after a compressor start, bounded at curve − N K, defrost-aware,
  model-specific (T-CAP vs others). It waits `settle_s` (2 min) of run time before the
  first cap, because the outlet first reads the cold loop and then surges several K within
  a minute: a cap taken from the cold reading lands far under the surge and the pump stops
  the compressor at once (seen live: 9 of 32 starts stopped within a minute). The cap is
  the outlet rounded up minus 1 K, as HeishaMoNR does, and a stop under the cap restores
  the setpoint without waiting for the dwell. Opt-in frequency-based restart (HeishaMoNR's
  SoftStart v2): when the hold ends while the compressor still runs above 21 Hz (a T-CAP
  unit 36 Hz below 5 °C outside), the hold starts again, at most 7 times per run.
- Cycling: never let the setpoint trigger the pump's stop rule inside a minimum-run window;
  prefer fewer, longer runs. KPI: share of runs < 20 min.
- Late raise (opt-in, `control_cycling_raise` `legacy|late`, `legacy` by default). Above
  its floor a Panasonic unit holds its frequency while the outlet lies within about
  −0.5 to +1.5 K of the setpoint, lowers it by about 5 Hz/min from +1.5 K, faster from
  +2 K, where the stop rule's three minutes start. The legacy floor (setpoint ≥ outlet −
  1.5 K, rounded up) raises at the first 0.25 K outlet step above +1.5 K and so puts the
  pump back into its hold band each time it would slow down: after a start or a defrost
  the setpoint ratchets up by 1 K per kelvin of outlet rise, the compressor stays well
  above its floor, and when the window ends the setpoint falls back 2–4 K at once and the
  pump stops a few minutes later (the release cliff). With `late` the floor keeps the
  setpoint at or above `outlet − late_raise_at_k` (1.75 K, at least 1.5 K and below 2 K):
  the pump's own frequency cut acts first, and on the 0.25 K outlet grid the first raise
  comes at +2.0 K, one control tick into the stop rule's three minutes. A raise then goes
  to at least `outlet − stop_delta_k + margin_k` in one write, back into the hold band,
  never more than `max_raise_k` above the unconstrained value. A flip from the mild to the
  cold frequency floor while the compressor runs (the pump's outside reading falling from
  5 to 4 °C steps the frequency from about 20 to 35 Hz and overshoots the outlet) opens a
  new window, once per run: a compressor that follows a 4/5 °C toggle would otherwise get
  a window at every flip and a write at every other. After the window the setpoint comes
  down at most 1 K per `ramp_dwell_s` (the stage-5 dwell is that short while the release
  holds the setpoint up, and the step has no deadband). For `release_max_s` (30 min) it
  does not go below `outlet − stop_delta_k + margin_k` unless the room has been above its
  target, by more than one sensor step, during this release: that latches for the rest of
  it, so a room hovering at its target cannot switch the guard on and off at every tick.
  With the room not warm an outlet more than `late_raise_at_k` above the setpoint still
  raises it as in the window (a cool room still needs the run at the cold floor), but not
  within `ramp_dwell_s` of a release step unless the outlet already meets the pump's stop
  rule. Past `release_max_s` the steps go on without
  the guard and without a raise, so the rest takes at most the raise's size times
  `ramp_dwell_s` instead of one drop; the release ends once its next step reaches the
  calculated setpoint (the last kelvin is the controller's own) or the safety minimum, or at a wood-stove
  episode or its tail or the summer switch. While restart memory supplies inputs (the
  service writes nothing) the release holds the setpoint, so the first real write is at
  most one step.
  Defrost, DHW, a manual setpoint and the safety clamp act as with the legacy floor: no
  floor in a defrost or DHW run, the manual value and the safety bounds win. The binding
  stays `cycling_floor`; the term's note says what the mode did ("late raise: outlet
  36 ≥ sp 34 + 1.75 → keep ≥ 34.50 °C", "stepped release 37 → 36 °C"), the record carries
  `cycling_phase` (`window`, `release` or `null`) and the state `floor_window_at`,
  `floor_flipped`, `floor_warm` and `floor_step_at`, only with `late` and only while set.
  With the floor stop on as well, a release step that would stop the compressor at a
  floor is held (`floor_hold`); past `release_max_s` the check measures the controller's
  own value, so a step is a deliberate stop when that lies `floor_stop_k` below the
  setpoint. With `late`, `late_raise_at_k` must lie below `stop_delta_k`.
- Floor stop (opt-in, `control_cycling_floor_stop` `off|shadow|on`, off by default): a
  Panasonic unit cannot modulate below its minimum compressor frequency, and that floor
  follows the pump's own integer outside reading (a T-CAP unit: about 20 Hz at 5 °C and
  above, about 35 Hz at 4 °C and below, the values HeishaMoNR's soft start uses). At a
  floor the outlet floats 1–2 K above the setpoint, so the usual −1 K step of the integer
  setpoint can meet the pump's stop rule (outlet ≥ setpoint + 2 K) and stop the compressor:
  a start spent on a rounding step. `frequency_regime` (`ovenbird_core.pumpmodel`) labels
  each tick `off`, `mild_floor`, `cold_floor`, `modulating` or `unknown` (stale inputs)
  from the frequency (at or below 21 Hz, or at or below 36 Hz on the cold side) and the
  pump's outside reading (cold at or below 4 °C, mild at or above 5 °C, the previous side in
  between). When stage 5 lowers the setpoint at a floor and the outlet lies at least
  `stop_delta_k − margin_k` (1.5 K) above the new setpoint (the outlet does not follow the
  setpoint down at a floor, and its jitter over the rule's three minutes is what the
  cycling floor's margin covers), the decrease is a stop decision: it
  goes through as `deliberate_stop` only when the continuous setpoint lies at least
  `floor_stop_k` (1.5 K) below the current setpoint, or when the room is above its target
  and the room trend sees it rising or steady (without a working trend term only the first
  case counts); otherwise the current setpoint holds with `floor_hold`. The integrator
  keeps integrating through the hold, as through the deadband, so a room that stays warm
  eventually asks for the 1.5 K drop. The cycling floor and the safety envelope apply
  after it as always: no stop inside the minimum-run window, never above the safety
  maximum. A manual setpoint, a wood-stove episode or its tail and the summer switch are
  never checked (their own setpoint steps, not floor stops). `shadow` changes nothing and
  records `would_hold` or `would_stop`. The record
  carries `freq_regime`, `floor_since`, `at_floor_s` and `floor_stop`, only while the rule
  is not `off`.
- Optional: idle pump duty (never lowered while the compressor runs or a DHW run is active;
  no duty command during a defrost; idle
  circulation must continue); quiet mode by schedule and as a capacity cap above a
  configurable outside temperature.
- Startup sends nothing until fresh `main/*` data has arrived.
- Wood-stove mode (owner note): one heating loop and the room sensor in the
  living room, so a wood stove there drives the PI to −3 K and winds the integrator down
  while the hall and bedroom still need heat. Opt-in (`control_stove_*`): when the room
  sits ≥ 1.5 K above comfort (or rises ≥ 1 K within 30 min while above comfort), or on a
  manual request, the room PI pauses with its integrator held (it resumes from the same
  value), the cross-check is suspended (no `room_implausible`), and the setpoint is the
  curve lowered by a fixed back-off (3 K, or down to the safety minimum). Ramp, cycling,
  safety, defrost and DHW work as before. The pump stays on unless the power-off rule
  (`control_stove_power_off`, off by default) is on: then ovenbird switches it off
  while the room is at or above an off threshold and on again below an on threshold
  (see "Pump power-off rule" below). A reference
  room (the hall) below its floor shrinks the back-off. The episode lasts while the
  room stays above the exit threshold (1 K below the entry threshold, at least 60 min)
  with an 8 h hard cap, and ends at once when the room sensor stops being trusted.
  Owner decision (2026-11-18): after the cap only a new fast rise starts another episode
  until the room has cooled once; after a loss of trust the sensor must be trusted again
  for 15 min first. Plausibility (improvement-round gate, F-13 to F-15): a sensor that
  fails high is not taken for a stove: a rise of 2 K within 10 min is a sensor fault (a
  stove warms a room by about 1 K per 10 min at most), which ends an automatic episode
  and keeps the detection off until the room has cooled; with a reference room an
  automatic episode needs the living room at least 1 K above it; the cross-check keeps
  running during an episode with its threshold widened by 4 K, so a sensor far off is
  still flagged, and a manual request never clears its verdict or hands an implausible
  value to the detection; the fast rise is measured from the comfort target and must
  pass the level before a dip, so the rebound after airing is no stove. A configured
  reference room without a fresh temperature halves the back-off and raises
  `stove_reference_missing`. See `docs/control-interface.md` (Wood-stove mode).
- Boost and away (on request only): a manual room-target shift in its own input slot
  (`ControlInputs.room_override`, kinds `room_target` and `away`), so it coexists with a
  stove request. It runs through the room PI like a plan slice (without a trusted room it
  maps through the curve slope) and replaces the plan while it runs; every limit stays.
  A stove episode or the summer switch pauses it (its clock runs on); a manual stove
  start ends a boost; away ends a boost and refuses a new one, so the two never stack.
  Away returns to comfort a lead time before its end, and until the end the
  comfort-floor alarm follows the away target, the day shift pauses and the house basics
  skip the days.
- Summer switch (opt-in): a 24 h exponential mean of the curve's outside value (one full
  day and night, so a warm afternoon or a mild night does not toggle it; it waits one
  time constant of samples before it may switch) above 18 °C stops space heating the safe
  way: the setpoint goes to the safety minimum and the room PI is frozen, exactly as the
  stove's "to minimum"; no new command. With `control_summer_power_off` (off by
  default) ovenbird also switches the pump off while the switch is on and on again when
  it ends (no room threshold). Below 16 °C (2 K hysteresis) heating resumes. The pump's
  own `Heating_Off_Outdoor_Temp` stays reported only.
- Pump power-off rule (opt-in, owner decisions 2026-12-19): intent `pump_power` (0/1,
  HeishaMon `SetHeatpump`, verified against `Heatpump_State`). Causes: a stove episode
  with a trusted room at or above the off threshold, or the summer switch. Thresholds
  `absolute` (off at 23.0 °C, on below 22.5 °C) or `relative` to the room target in
  effect (comfort plus a boost or away: off at target + 2 K, on below target + 1.5 K);
  minimum off 20 min (from the verified off) and minimum on 30 min; no switch-off inside
  the compressor's minimum-run window after a start. The pump comes on again when the
  episode or summer ends, the room falls below the on threshold, the room loses trust,
  the rule is switched off or the mode becomes manual; a summer mean reset by a stale
  restart does not end a summer off while it warms up. **Ownership follows the
  adapter**: asking the pump off claims nothing; the off becomes ovenbird's only when
  the adapter verifies its own published `SetHeatpump 0` (the pump read back 0 after
  it; the loop hands the adapter's queued/sent/verified state to the controller as
  `ControlInputs.power_command`). An off seen while the switch-off is still unsent -
  queued behind the spacing, the budget or a defrost, held, refused, dropped or failed
  - is the panel's: the request is dropped and ovenbird never switches that pump on.
  An off while the switch-off is in flight counts as ovenbird's pending the
  verification; a wall "off" in those seconds is indistinguishable from ovenbird's own
  (accepted race), and a restart in that window counts the off as the panel's (the
  safe side). The adapter releases a switch-off only while the pump freshly reports
  on and drops it when the pump already reports off. Ownership (cause, asked,
  verified, seen off, wall override, times) lives in the controller state and survives
  a restart, also past the state's staleness limit. A switch-on at the panel during
  ovenbird's own off wins until that episode ends (the stove episode or the summer
  switch, or the rule removed); the room threshold, room trust and manual mode no
  longer end it. Off, paused or stopped while ovenbird has the pump off: no power
  command, the pump stays off. Shadow only records "would switch off/on" and never
  claims the off. No switch-off during a defrost or DHW run; the adapter allows only 0
  and 1, 0 only with the rule configured, never during any hold; duty and quiet
  commands wait while the pump is off; a power change ovenbird did not make is never a
  foreign writer. The journal's `pump_power` `started` event marks the verified off.
- Time schedule (opt-in, `control_schedule_*`; HeishaMoNR's "WP Scheduler"): up to 16
  weekly entries at local times that set the room target (comfort, a setback of
  comfort − 2 K, or a temperature), the quiet level, the pump's power (only with
  `control_schedule_power`, off by default) or switch the wood-stove detection, the
  summer switch or the day shift off and on. State-based, unlike HeishaMoNR's
  minute-edge scheduler: per slot the latest entry that has occurred is in effect, so a
  restart or an outage resumes the right state; times follow the zone across daylight
  saving time (a missing time fires at the next valid minute, a repeated one once).
  Conditions on the outside or room temperature are positive ("only while") and
  latched: checked when the entry takes effect and at most every 30 min after, with
  0.5 K hysteresis, so a value at the limit does not toggle the pump. Precedence: away >
  boost > schedule > comfort, with the plan offset on top and the stove's relative
  thresholds following the target in effect; the quiet level is the higher of the
  windows and the schedule. A scheduled off is a power-off cause like the stove and the
  summer switch (the panel stays in charge, ownership only after a verified off, dwell
  and minimum-run rules apply); causes hand the off over without switching the pump on.
  The comfort-floor alarm follows a scheduled setback for 6 h after it ends. See
  `docs/control-interface.md` (Time schedules).
- Quiet around a start (opt-in): many units run the compressor fast for the first minutes
  of a run whatever the setpoint, and only settle later; quiet mode caps that. The start level (3 by
  default) applies for the first minutes after a detected start, the quieter of it and a
  window, through the same quiet-mode intent. Armed by default: the level is already
  requested while the compressor is off, so the next run starts quiet instead of being
  capped a tick or more into its burst. Not used below a filtered outside temperature (−5 °C by default), so a cold
  restart keeps full power, nor during hot water; held through a defrost, or (opt-in
  `default_level`, as HeishaMoNR) dropped to the scheduled level while the pump defrosts,
  sent at the defrost start. It costs two quiet-mode commands per run (four with a
  defrost and `default_level`).
- Compressor starts are counted from `Compressor_Freq` (a restart around a defrost is no
  start) and warn (`compressor_starts`) above 4 per hour in two consecutive hours or 30
  per day.

## Planner

- **Rule planner** (**not built**; permanent fallback): price rank + forecast PV surplus + comfort band →
  room offsets; anticipates solar gain.
- **Sun day shift** (built in 0.6.0, `off` by default, `shadow` available, `on` an
  experimental opt-in after the evaluation did not pass; see [the decision](decisions/2026-11-28-sun-day-shift-after-evaluation.md)
  and [the evaluation](evaluation/dayshift.md)): a rule that raises the room target a little
  on a sunny, mild day and lowers it in the night after, through the plan hook.
- **Model plan** (removed in 0.6.0): a planner on a learned house model never passed its
  evaluation. See the [note](notes/house-model-attempt.md) and
  [the decision](decisions/2026-11-28-house-model-removed.md). The plan hook (`PlanSlice`)
  and the evaluation harness stay.
- **LP optimiser** (**not built**; experimental, shadow until it wins): HiGHS via scipy; 15-min steps to
  end of published prices; uses the fitted model (below); COP per step incl. defrost
  penalty; separate import/export; terminal constraint; start penalty.
- Tariff model (**not built**) generic (markup, tax, VAT, fixed/dynamic) with an NL post-saldering preset.
  Prices default from an HA price entity; ENTSO-E (needs a personal token) optional (**not built**).
- Reason codes as plan data, incl. "why not heating". Forecasts used in open-loop runs must be
  **lead-time correct** (as issued at decision time) — no peeking at the future.

## House curve

Added in 0.11.0. It replaces the *value* of the heating-curve term with the water temperature
the house itself asks for, learned from its own days. It is off by default
(`control_house_curve_mode`), and `on` is the owner's switch after an approved candidate
and a period in `advise`. Decision: [the house curve](decisions/2026-12-24-house-curve.md);
evaluation: [evaluation/house-curve.md](evaluation/house-curve.md); record keys:
[control-interface.md](control-interface.md#the-house-curve-term).

### The formula

Steady state only, one pure implementation (`ovenbird_core.control.housecurve`) used by the
controller, the API's curves and the forecast table, so they cannot disagree:

```text
Q     = max(0, H x (target - T_eff) - G - (use_sun ? a x sun : 0))
water = target + Q / K_s + c_full + c_cycle x max(0, 1 - Q / Q_full)
```

- `H` (W/K) is the heat loss per kelvin between the room target and the outside, `G` (W) the free
  heat (people, appliances, the average sun), `a` (W per W/m²) the sun's gain.
- `K_s` is the floor seen from the **supply** setpoint. The emitter figure `K` is defined on the
  mean water temperature, the floor is fed from the supply: `K_s = K / (1 + K / (2 W))` with
  `W = flow x c_p`. ovenbird sets its own pump duty, so `W` comes from the **live flow**
  (`Pump_Flow`, filtered over compressor-run time, clamped to `control_house_curve_flow_min_lpm`
  … `_max_lpm`); until a flow was seen it uses the calibration's flow
  (`control_house_curve_flow_lpm`, `flow_source` `reference`).
- **Hinge cycling calibration.** `K` is fitted on compressor-on hours. At a low load the pump
  cycles and the mean heat at a setpoint is lower than `K_s x (setpoint - room)` says. The
  calibration adds `c_full` at and above `Q_full` (default 4 kW) and rises linearly to
  `c_full + c_cycle` at no load. Without it the curve runs too cold at low load,
  where the pump cycles most.
- The result is clamped to the **intersection** of the configured curve at `T_eff` ± `max_deviation_k`
  (3 K) and the configured curve at the measured, filtered outside temperature ± `max_deviation_k`,
  so the house curve never sits more than `max_deviation_k` from the configured curve the owner
  sees, even when the forecast lead moves `T_eff` away from the measurement. Then the safety
  stage's limits apply as always. The clamp is recorded (`deviation_low|high`, with
  `house_curve_clamp_basis` `effective|measured` saying which curve bound it; `safety_low|high`
  in the API).
- **Target steps.** The house curve follows the room target the room PI works on, but its own
  copy of the target moves at most `control_house_curve_target_rate_k_per_h` (1 K/h) towards the
  target in effect, because a target step would otherwise move the water by about 1.6 times the
  step at once on top of the PI's answer. The PI answers a step immediately; the house
  curve's share arrives over hours, as a floor needs anyway. A room-sensor flip (stale, then back)
  snaps the house curve's target to the target in effect instead of ramping.
- **Fallbacks.** When the house curve cannot be computed the configured curve stays and the
  record says why: `no_params`, `invalid_params` (a value outside its range or a partial set),
  `fixed_water` (weather-dependent control off), `no_target`, `no_outside`.

### Modes

`off` computes nothing (decisions byte-identical to 0.10.1). `advise` computes the house curve
and records it next to every decision ("the house curve would ask 30.2 °C"); the decision itself
is byte-identical to `off` and a golden test enforces that. `on` replaces the curve term's
value when the approved parameters are valid. The mode is an ordinary setting (audit, config
versions); switching it is the owner's decision.

### The forecast lead

A floor answers in hours, so the water it needs follows the weather ahead more than the weather
now. With `control_forecast_lead_enabled` the outside temperature the house curve uses is

```text
T_eff = weight_now x measured + (1 - weight_now) x (mean forecast over the next lead_h h + bias)
```

with `lead_h` 6 h and `weight_now` 0.3 by default (`control_forecast_lead_*`). The **bias** is the
mean of measured minus forecast over the last 24 h (`bias_window_h`): the house's thermometer
reads about a kelvin or more away from the weather service and the offset drifts, so the
forecast is shifted before it is blended. The result falls back to the measured, filtered
outside temperature (`outside_effective_source` `measured`, with the reason) when:

| Reason | Meaning |
| --- | --- |
| `measured_missing` | no measured value (the effective value is then unknown too) |
| `no_forecast` | no forecast hour has a temperature |
| `forecast_stale` | the newest issue is unknown or older than `max_age_s` (6 h): the **measured** value is used, nothing else |
| `bias_large` | the bias exceeds `max_bias_k` (3 K): a broken sensor or forecast, not an offset |
| `no_forecast_now` | no forecast value at this hour |
| `forecast_disagrees` | after the bias correction the forecast for now is more than `max_disagreement_k` (3 K) from the measured value |
| `forecast_short` | less than 75 % of the lead window is covered |
| `not_finite` | the result is not a finite number |

Without the lead the house curve uses the filtered measured outside temperature: the lead is a
separate switch with its own evaluation arm. Times are unix seconds, so a daylight-saving change
does not alter the window.

**The sun.** Irradiance is **always** a regressor of the learner's heat-loss fit: without it `H`
and `G` both read too high, `G` by a lot, because the sunny days look like days with a lot of
free heat. Feeding the sun *forward* into the water temperature
(`control_house_curve_use_sun`, `a x sun` taken off `Q`) is **locked** in the code
(`house_curve_sun_locked`, `ovenbird.config.validation.housecurve.SUN_LOCKED`) until the
forecast irradiance has been evaluated against the room; unlocking is a code change in a release,
never a setting. While it is off the learner puts the mean sun of the last 14 days into
`G`, so the sun is never counted twice.

### The learner

`ovenbird.housecurve`, a nightly job at 03:30 local time (`control_timezone`) and on request
(`POST control/house-curve/refit`, at most once per 10 minutes). A missed night is made up at start.
It reads the last **60 days** of `history.db` and stores a *candidate* in `config.db`
(table `house_curve_candidate`, created idempotently: the store is "schema 4 + table
`house_curve_candidate`", `user_version` stays 4 so 0.10.1 still starts). It never changes control by itself. `GET insight/house-curve` never runs the learner: before the
first run it answers status `collecting` with the reason `learner_not_run` (`learner_failed` after a
failed run); the API answers `503` while the candidate store is unavailable.

- **Days.** The house basics' qualifying days, **Shadow days included**: they describe the house
  (how much heat it needed), not the controller. Each day carries an **era** tag from the decision
  journal: `shadow` (ovenbird decided, another controller wrote), `ovenbird` (ovenbird wrote) or
  `other`. Excluded: wood-stove days and their tail, away days, days with too little data, mild
  days, days with more than 25 % of the run time on hot water, and today. The loss fit is the
  basics' robust line `P + a x GHI = H x dT - G0` over 48 h windows; `a` is kept only when the
  irradiance varies and its t value is at least 3, otherwise it is a prior.
- **Floor figure.** `K` from the basics' emitter fit over the run hours of the window (stove
  hours left out), `K_s` at the mean flow of those hours; no flow, no candidate
  (`emitter_no_flow`).
- **Cycling calibration.** Per calibration day `delta = mean setpoint - mean room - Q / K_s`
  with `Q` the **modelled** heat need of that day (the measured heat would make the fit depend on
  the controller's own output), least squares of `delta` on the hinge. A calibration day
  qualifies for the loss fit, has a setpoint, **held the room** (mean within 0.5 K of the
  comfort target, trend below 0.5 K per day) and is not the first day under ovenbird. A day the
  room did not hold says nothing about the water the room needed, so it is left out of the
  calibration. Once 14 such days were controlled by ovenbird, only those are used.
- **Priors.** A parameter the data cannot fit takes a *flagged prior*: a generic starting value
  for an underfloor-heated house with a heat pump, not a figure of any one house (`c_cycle`
  2.5 K, `c_full` 0.5 K, sun gain 10 W per W/m², `q_full` 4 kW, with wide bands). `sources` says per parameter `prior`,
  `fit_other_controller` or `fit_ovenbird`, and the UI shows them as badges. `c_cycle` needs at
  least three days below `Q_full` to be fitted.
- **Candidate rules.** At least 20 days in the loss fit spanning at least 6 K of room-minus-outside
  difference, a credible `K` (at least 100 run hours on 7 days) and at least 14 calibration
  days. A failing rule is a reason (`few_days`, `narrow_span`, `emitter_not_credible`,
  `few_calibration_days`, `emitter_no_flow`, `params_out_of_range`) and the candidate is
  not credible, so it cannot be approved. The API also gives the 95 % bands, the band at -10 °C,
  the measured range (the UI dashes the curve outside it) and a 7-day backtest (asked against
  held).

### Approval

*Learning proposes, the owner approves* ([2026-11-14](decisions/2026-11-14-learning-proposes-owner-approves.md)
stays in force). `POST control/house-curve/approve {candidate_id}` (admin) is compare-and-set on
the pending candidate and writes its parameters as the `control_house_curve_*` settings through
the normal configuration apply: a new config version, audited as `house_curve_approve`,
rate-limited like every apply, atomic with the candidate's status. `rollback` writes the previous
approved parameters back the same way. The approved parameters are ordinary **advanced
settings** an admin may also edit by hand (`control_house_curve_h_w_per_k`, `_g_w`, `_k_w_per_k`,
`_flow_lpm`, `_c_full_k`, `_c_cycle_k`, `_q_full_w`, `_sun_w_per_wm2`, `_candidate_id`); the
approval is the guided path. Once the active parameters were edited by hand the API
reports `edited: true` next to them, so a curve is never shown as the approved candidate when it is
not. `notify_house_curve_proposal` (off) sends "new house curve
proposed" through the notifier.

### The room PI with the house curve

The house curve carries the steady part of the water temperature, so the room PI only trims: while
the house curve drives the curve term, the integrator is clamped to
`control_house_curve_integral_limit_k` (1.5 K) instead of `control_feedback_integral_limit_k`
(at most the correction limit). The proportional part is unchanged.

### The integrator outside control and at go-live

Version 0.11.0 fixes a problem that is independent of the house curve: the integrator used to keep
integrating while ovenbird's setpoint never reached the pump (Shadow beside a warmer controller),
concluded that its curve was too warm, and wound to its negative limit. At go-live it kept that
value and unwound slowly, so the first night was cold. Now:

- **Freeze (`not_in_control`).** Whenever ovenbird's setpoint does not reach the pump the room says
  nothing about it, so the integrator holds and nothing is rolled back. The proportional part
  still acts, so a Shadow decision shows what ovenbird would ask with the held integrator. The
  record carries `control_gap`, why ovenbird does not control: `shadow`, `off` (the configured
  mode), `paused` (an operator pause, a configuration reset, a release of control),
  `refused` (a gate refused control: a dead HeishaMon, the pump off at the panel, stale inputs),
  and, in `auto`, the command adapter not delivering: `foreign_writer` (a hold after another
  writer changed a verified value), `hold` (any other adapter hold: a failed verification, a latch),
  `budget` (the daily write budget is used up), `no_adapter` (commands are not permitted).
- **Reset to 0 at go-live.** At the first controlled tick after a gap the integrator starts at 0
  **only when another controller may have steered the room meanwhile**: always after a configured
  `shadow` or `off`; after a `paused`, `foreign_writer` or `no_adapter` gap once it lasted
  `control_feedback_go_live_reset_after_s` (6 h). The reset tick records `integral_reset_k`, the value
  it had.
- **Freeze without reset.** `refused`, `hold` and `budget` freeze the integrator but never reset
  it: nobody else acted. Where a refusal sits inside a long pause the gap's length counts from its
  first tick.
- **`go_live_reset_after_s` = 0** turns off only the length-based reset after a pause or hold. The
  reset after a configured `shadow` or `off` is not a setting: a Shadow period is exactly when
  another controller held the room, so the integral is always stale.
- The "since when" of a gap is persisted in the state as ages, so a restart keeps the rule.

### Why this is not the removed house model

The learned three-node dynamic model of 0.5.0 and its water feed-forward failed their evaluation
on comfort and starts ([note](notes/house-model-attempt.md), [decision](decisions/2026-11-28-house-model-removed.md)).
The house curve differs in what it asks of the data and of the controller:

- **Steady state.** Daily balances, no dynamics; time behaviour stays with the PI and the
  simple forecast lead. Nothing in it needs a simulation of the house.
- **Three to five parameters** (`H`, `G`, `K`, plus the calibration `c_full`, `c_cycle` with the
  `Q_full` hinge), each readable ("your house loses 300 W per degree"), each with a band.
- **Bounded.** It never leaves the configured curve by more than 3 K and the safety limits stay
  in front of it, so a wrong parameter costs a few kelvin, not the house.
- **The PI stays**, with a smaller integral, as the one thing that sees the room.
- **Gated.** `on` and the forecast lead and sun are unlocked by the paired evaluation
  harness of the model plan, arm by arm.

## Evaluation modes

| Mode | Inputs | Sends | Legitimate claims |
|---|---|---|---|
| **Open-loop run** | recorded capture (+ as-issued prices/forecasts when available) | never | decision given recorded state, reasons, ladder levels, robustness to real data quirks, planner output — **no outcome claims** (open loop: integrator and ramp react to the recorded control's outcomes) |
| **Counterfactual replay** | fitted model driven by recorded weather, run twice: our controller vs the **recorded setpoints** | to the model | paired differences in energy, starts, comfort with intervals — only if the baseline gate passes |
| **Shadow** | live | never | what it would decide now, vs the existing controller live |
| **Live** | live | yes | before/after vs periods under the existing controller, normalised on degree-days and irradiance (weaker evidence than A/B; stated as such) |
| **Experiment** | live, scripted | yes, within safety limits and the envelope | identification data (free-float night, setpoint steps) |

- **Baseline** (controller-agnostic, not a target): the fitted plant driven by the recorded
  applied water setpoint of every tick, whatever wrote it
  (`ovenbird_sim.evaluate.closedloop.RecordedSetpoints`); compared with the measured room
  temperature, heat and starts.
- **Model, two layers**: pump + hydronics (water/emitter node, pump start/stop rule, minimum
  modulation, defrost, COP map over outside/outlet/Hz) and building (2-state room + mass,
  irradiance × fitted aperture, time-of-day gains). Integer outside temperature treated as a
  quantised measurement, cross-checked with the Open-Meteo archive. Identification with a
  continuous-discrete Kalman filter + prediction-error fit, physical priors.
- **Validation**: rolling origin (two 14-day test blocks tiling the end of the data, each
  fitted only on the days before it), 1/6/24 h free-run RMSE, daily heat error,
  starts/day error. Baseline gate: the plant on the recorded setpoints reproduces the
  recorded daily heat ±10 %, starts ±20 %, room RMSE bound, in-sample and on every fold —
  otherwise no claims.
- **Emitter and frost**: the emitter capacity is tied to the loop's recorded cooling in
  compressor-off periods (one time constant for all weather; the 5-min
  free-run fit alone left it free over two decades and made the plant stay off too
  long). Defrost follows frost deposition on the coil: coil temperature fitted on the
  outside-pipe sensor, deposition from humidity and the ice saturation pressure, one
  capacity per defrost; the old empirical rate could not be fitted on a block with one
  defrost.
- **Equal comfort**: ovenbird's target is chosen where the comfort check (mean ±0.05 K,
  occupied P10 ±0.1 K, degree-hours below the baseline P10) is best met. Matching the
  mean alone left ovenbird's tail colder: it holds the room flatter, about 0.15 K colder
  in the early morning and 0.2 K warmer in the afternoon than the recorded control, under
  which the room rises in cold weather.
- **Uncertainty**: day-block bootstrap ensemble; paired differences with 90 % intervals;
  "equal comfort" = matched degree-hours below band. **Refuse to claim** when the interval
  spans zero, the controller leaves the recorded envelope, or the claim needs data that was
  not recorded (PV/P1 cost claims for this period).
- **Attribution**: setpoint waterfall per decision; outcome attribution by term ablation
  (16 on/off combinations) in counterfactual replay.
- Open-loop CLI: `ovenbird open-loop --capture … --config my.toml [--from --to]` →
  result DB (same schema as live) + HTML report; reproducible (config hash, version, range).

### Shadow mode and the supervised trial (service)
- **Divergence**: per minute, ovenbird's would-be setpoint (decision journal) against the
  pump's `Z1_Water_Target_Temp` (1 min rollups); gaps stay gaps, episodes above 1 K carry
  ovenbird's reason, the writer is ovenbird only when the value equals its last verified
  command (`api/v1/shadow/divergence`).
- **Go-live checklist** from live facts (`api/v1/trial/status`): 14 shadow days, divergence
  reviewed, envelope rule declared and seen acting, notifications tested (a dead-man ping
  is optional and recommended; when set it must be live), a rehearsed release within 5 min, no open critical alarm, a trusted
  room value, a go-live snapshot. The trial summary compares the trial period with an
  equal baseline period on the cut-over criteria (room mean ±0.5 K, short-run share not
  worse, no pump errors, writes per day within the budget).
- **Release control**: at go-live (the first publishing `auto` tick, before the arbiter)
  the pump state is recorded; `control/release` stores the pause first, restores the
  snapshot through the normal adapter (allowlist, clamps, budget, verification; nothing
  else is ever written) and then pauses, so the previous controller takes over. A rehearsal is the same
  release, recorded for the checklist.
- **Safety net visibility**: the envelope rule cannot be observed directly; it is
  declared by the owner, recorded by recognising its correction (a change from outside
  the band to inside it that ovenbird did not send), e.g. in the stop-the-service test, and
  proven once an admin confirmed the recorded correction (broker readings alone can be
  forged by any client of the broker).
- **Notifications**: ntfy, Telegram or a Home Assistant notify service for alarms
  (rate-limited, de-duplicated) and an optional (recommended) external dead-man ping only
  while the control loop is healthy; secrets only from env/options or, for the channels
  set in the app, the store's connection table.

### Decision record
Inputs (value, age, source, forecast issue time), ladder level, controller state
(integrator, ramp phase, timers), each term before and after clamps, pre-rounding setpoint,
binding constraint, distance to the nearest threshold that would flip the decision, command
or "no change, because …", reason code, actor (planner/user/token).

## Inputs (all optional except HeishaMon)

| Signal | Typical source | Unlocks |
|---|---|---|
| HeishaMon `main/*` (required) | MQTT | control, monitoring, heat delivered |
| Room temperature | HA entity | room feedback, comfort band, pre-heat, heat-loss fit |
| Grid power (P1) and import/export counters | HA entity (optional `grid_*` settings; kW and Wh become W and kWh) | live `derived/grid_surplus_w` (stored, not yet used by control); daily import/export insights later |
| PV power and energy | HA entity (optional `pv_*` settings) | surplus estimate, irradiance proxy, PV-forecast calibration |
| Heat-pump electricity | HA entity / HeishaMon s0 | real COP and cost (pump estimates flagged) |
| Prices (**not built**) | HA price entity / ENTSO-E | price-aware planning, cost |
| Weather forecast | built-in Open-Meteo | forecast-aware planning |

HA connection: one read-only WebSocket client; `last_updated`/`last_reported` give age.
HeishaMon liveness from the 5 s `stats` cadence, not `LWT`.

## House insight

House basics (0.6.0, `GET api/v1/insight/basics`, [contract](api-v1.md)): two plain estimates in
pure Python from the daily and 15 min aggregates, no learning step. The *heat loss*
is a least-squares fit of the mean heating power against the room-minus-outside difference,
`P = H x dT - G`, over 48 h windows of qualifying days (wood-stove and away days left out),
shown with its 95 % band, the balance temperature and the loss now, tonight and on the
design day. The *heat pump* part shows the heat delivered now and over 24 h and what the
floor can give at each water temperature. Heat delivered is flow x (outlet - inlet) x
`c_p`, with the inlet/outlet offset calibrated on pump-on/compressor-off periods. Limits: with
one room sensor the figure is **apparent** (ventilation and infiltration included, the house as
that sensor sees it) and no sun is modelled. No number is shown before about 10 qualifying
heating days.

Periods (`GET api/v1/insight/periods`, [contract](api-v1.md)): heat, electricity, COP, degree days,
grid and solar per month, year and heating season (August to July, whose COP is the SCOP). They are
summed from the `daily` table, which keeps one row per completed local day forever. **Degree days** are
`max(0, base - daily mean outside)` (base 18 °C, `insight_hdd_base_c`; the optional Dutch weighting
`insight_hdd_weighted` takes 0.8 from April to September, 1.0 in March and October, 1.1 from November
to February). They are computed when read, never stored, so a changed base applies to the whole
history at once. The **history** before ovenbird's first day and the **30-year normals** (1991-2020,
monthly mean of each month's total) come from Open-Meteo's archive: with the weather switch on and a
location known, the weather component fetches the daily means in requests of at most five years
(two per minute, oldest first, then once a day) into the table `weather_day` of `history.db`; a day
with a measurement of the pump's own sensor always wins over its archive day, and `archive_days` of a
period says how many days came from the archive. Without the switch nothing leaves the house.
**Grid and solar per day** (`grid_*`, `pv_*` signals) fill the `daily` columns: meter counters first
(tariffs summed before the increments; a negative increment is a reset, not consumption; the baseline is
the last value before local midnight, so a silent gap lands on the day the data resumes and is never
zero), integrated power only without a counter (the day is then flagged estimated). The heat pump's
solar share reads the 15 min rollups: per quarter the load is solar + import - export, solar covers
`min(solar, load) / load` of it, and the pump's electricity is assumed to share that proportion; it
needs solar power and grid power, and is empty with counters only.

The learned three-node house model, its learner, the insulation score and the curve
proposal of 0.5.0 were removed in 0.6.0: see the [note](notes/house-model-attempt.md).

## Security, reliability, HA presence

- Security: allowlist + integer clamps in the adapter (the controller's four intents; an
  operator's three pump settings; in **pro mode**, off by default and admin-only, seven
  more pump settings and the one-shot actions force defrost and error reset, each refused
  outside its clamp, compare-and-set, refused in a defrost, DHW run or hold, verified,
  journalled and budgeted, see `docs/control-interface.md`); API auth (v1: one admin login +
  ingress trust in app mode + an operate-scoped token for the HA integration; finer roles later); secrets outside versioned config; hardened
  container; audit trail; ACLs as hardening guide.
- Reliability: config.db / history.db separate, WAL, integrity checks; TaskGroup
  supervision; liveness vs readiness; ntfy + external dead-man ping; MQTT discovery hygiene.
- Restart: the controller state, the adapter's budget and holds and a **restart memory**
  come back. HeishaMon publishes on change and in a full dump every 300 s, and a retained
  replay confirms nothing, so after a restart the unchanged pump values (the heating and
  operating mode, the outside temperature, defrost and DHW) stayed stale for up to 5 min
  and the controller refused with `mode_unknown` for up to 5 min after every restart. The
  memory, built from the latest journalled
  decision, lets a replayed value that equals the value the previous run used count as
  confirmed when the previous run saw it, up to 660 s old, while HeishaMon is alive, has
  not rebooted (uptime) and has not dropped out since; a different replay waits for
  HeishaMon. Only the controller sees the restored values: it decides and records, but
  nothing is sent while any input is restored (a `skip`, "inputs from before the
  restart"), and writes are arbitrated on live values (`docs/control-interface.md`,
  [decision](decisions/2026-12-30-restart-memory.md)).
- HA presence: MQTT discovery entities are **read-only** — Energy-dashboard-ready sensors
  (electricity in, heat out with correct `device_class`/`state_class`), status/reason/plan
  sensors, problem binary sensors. **Writes go through the custom integration** (HACS, in its own repository
  [ovenbird-ha-integration](https://github.com/dennisbakhuis/ovenbird-ha-integration) with its own version and tests):
  climate entity with presets (comfort/eco/away/boost), override/boost/away services,
  repairs for problems, sidebar link to the UI; talks to the API with an operate-scoped
  token; checks `api_version`. Manual URL + token config; Supervisor discovery when installed
  as app.

## Open-source project

Name without "Panasonic"/"Aquarea"; Apache-2.0 (no code copied from other projects); SemVer 0.x
until cut-over proven; stable/beta channels; changelog; mkdocs site with a **safety page**
(what it can write, limit layers, failure behaviour) and a migration guide;
wizard import of the pump's stored curve; three config tiers (wizard,
advanced UI, file/env for secrets) with versioned export/import; one-click redacted
diagnostics bundle required by issue templates; no telemetry; EN + NL from day one.
New installs start in **shadow** (24–48 h) → "what I would have done" report → explicit
go-live checklist → "Release control" restores the pre-go-live pump state snapshot.

## Data worth collecting

1. Keep the recorder running into the heating season.
2. Add PV and P1 to the recording.
3. Snapshot prices and forecasts **as issued** (hourly) — not reconstructable later.
4. Room temperature on a fixed cadence (periodic republish), extra rooms if available.
5. A real electricity meter on the heat pump if possible.

Winter-only window (Dec–Feb), agreed by the owner: **free-float night** (setpoint at the
envelope minimum — never off — for 6–12 h on a cold, overcast night) and **setpoint steps**
(randomised ±3 K water-setpoint blocks of a few hours over a few days). Run by the service's
scripted *experiment mode* while the existing controller is paused, inside the safety limits and envelope,
with abort on comfort floor (room below a set minimum) or any alarm.

## Phases

**Simulation first (owner decision, 2026-11-14):** the complete system must run fully
simulated on the recorded dataset before anything touches the live setup. No live-pump
spikes, experiments or deployments until that simulated run is successful. Production
then runs in the owner's cluster (not on the NAS; the NAS only hosts the recorder).

0. Workspace, CI, image; project basics. Start collecting the data above (recorder only).
1. Read-only slice: adapter + state + history + one live page; compose + HA app packaging
   (read-only, safe for early testers); HA entity inputs.
2. **Fully simulated system on the recorded dataset**: core control + safety limits +
   **open-loop** CLI and report; model fitting and counterfactual replay;
   a simulated HeishaMon (plant model) so the whole service — control, UI, history — runs
   end to end in the dev stack against simulated data. Gate: a successful, explainable
   simulated run on the captured weeks. **Closed 2026-11-15** (gate review and re-check:
   close with notes; a dwell edge case fixed): the stepped
   full-span run over the recording has zero invariant violations, 14 fault
   scenarios pass, B2 replays decision for decision on the MQTT and HA paths. Carried to
   phase 3: one fallback when the room value is not trusted (blend the held offset, since
   2026-11-20 the positive integrator plus one sensor step of P, at reduced authority and
   when implausible), a held-phase comfort check and an early
   warning after 8 h without proof of life, and the counterfactual work before any outcome
   claim (held-out gate, per-replicate plant resampling, steady-start sensitivity, joint
   COP support, idle circulation convention). Done 2026-11-18: rolling-origin held-out
   gate, building and heat-pump layers resampled on the same days per replicate,
   steady-start variants in the sensitivity, COP joint-support refusal, idle draw
   reported as a convention (10 W of idle draw moves the electricity difference by
   0.01 kWh/day); the cycling calibration stays at the point estimate per replicate.
   **Fault sweep (2026-11-15):** every fault scenario now also runs alone at 8 (and 12)
   start times over the span (`fullrun --sweep 8`, spread over the day and the span's
   weather); before the fixes a minority of the runs failed, none of them a regression. Done: the untrusted-room
   fallback (cooling feedback at authority `a` is `u_lim·a + (1−a)·H` with the held offset
   `H`; an implausible value keeps `H`, fading over 24 h like a stale one); cooling the
   integrator did since the last proof of life is undone once the device has been silent
   past the alive-decay start or its value goes stale or implausible (a stuck-warm reading
   no longer winds down the learned offset, also when the cross-check flags it first); the early warning `room_sensor_quiet` at 8 h without proof of life;
   held-phase checks (comfort floor, no cooling once the authority is gone); the adapter verifies a write whose value the pump already
   reported when no change follows within the verify timeout (HeishaMon publishes only
   changes; this made `mode_change` fail with `verification_failed`); the plant-duty rule
   waits out a defrost that follows a start; scenarios no longer depend on their slot
   (`command_lost` arms on the first queued command, nudged by an operator comfort
   change on a steady night; the restart and pump-setting checks are midnight-safe), so
   `Scenario.follows` is gone. **Held offset (2026-11-20):** on days where the room sits
   a few tenths of a kelvin below comfort with the integrator near zero (the P part carries it inside the
   integrator dead zone), a curve-only fallback ran the house clearly below comfort until
   the sensor reported again (after a sunny day the integrator is even negative and the
   fallback was the bare curve). The fallback now holds
   `H = min(output_limit, max(0, I) + min(held_step_max_k, kp·step))`: the warm edge of the
   dead zone, since an open loop cannot see the room drifting low; `held_step_max_k`
   (0.4 K, controller-only) keeps a coarse sensor's step from becoming a large bias (the
   mean P part inside the dead zone stays within about one sensor step). The mark at the last
   proof of life is kept while the value is lost and carried over a configuration change
   like the integrator. On `room_sensor_dies_warm` over many start times the hours below the comfort
   band fell markedly while the warmest room barely rose; every scenario passes the
   8-point sweep. Still open: no
   constant estimate predicts the need well (every estimator tried, including long-run
   means of the feedback, missed it by a wide margin because it swings with sun and
   weather), and a stuck reading less than 1.5 K above the real room cools at full
   authority for up to 3 h before the cross-check or the alive ramp acts; the fault
   checks keep asserting what the design guarantees under a fallback (no cooling once
   the authority is gone, the held offset once stale, the comfort floor, the early
   warning, a stuck-warm loss of at most 0.8 K from the room at the start, a 2 h HA
   outage within one sensor step of the band or the starting room) and report the hours
   below the band.
3. **Live preparation** (only after phase 2 passes, each step with the owner's go): live
   spikes (setpoint register, HeishaMon envelope rule, foreign-writer read-back);
   deployment to the owner's cluster in shadow next to the existing controller (≥ 14 days); experiment
   mode for the two identification experiments.
4. **Supervised winter trials** with the existing controller on standby (4 h daytime → 24 h → 1 week)
   → cut-over.
5. Custom HA integration (climate entity, presets, services) + schedules + rule planner
   (prices, forecast, solar; **not built**) + Plan / Comfort / House insight pages → **v1**.
6. LP optimiser (experimental; **not built**), HA app polish, docs for other users, public release.

## Definition of done

**Cut-over**: open-loop run clean on the full recording; counterfactual gate passed; ≥ 14 days
shadow incl. defrosts without unexplained divergence; envelope fallback proven by killing
the service at night-time load; rollback rehearsed < 5 min; alerts live (and the dead-man ping, when one is set);
7 live days incl. frost: room within ±0.5 K of the existing controller's baseline, share of
runs < 20 min not worse, no pump errors. The existing controller then disabled (kept
installed 30 days).

**v1**: cut-over done + custom HA integration + schedules and rule planner live, decision
log, open-loop CLI, status UI, setup reproducible by a second user from the docs.

## Verification

- Core unit + property tests (limits, envelope, dwell, arbiter idempotence); simulation KPI
  gates; nightly open-loop run of the full recording (report artefact); 1–2 day fixture per PR.
- Adapter contract tests against Mosquitto with the capture replayer; spike results recorded.
- Chaos (v1 set): `kill -9`, broker loss, HA restart.
- Integration: pytest-homeassistant-custom-component in the integration's own repository;
  HA restart in the dev stack does not interrupt control.
- Live: supervised trials and the cut-over criteria in the definition of done.
