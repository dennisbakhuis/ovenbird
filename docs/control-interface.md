# Control interface (phase 2)

The contract between controllers, the evaluation harnesses (open-loop run, closed-loop
simulation) and the service. Everything here lives in `ovenbird_core.control` and is pure:
no I/O, no wall-clock reads, no randomness without an explicit seed.

The dataclass field lists and the enum values in the code blocks below are checked against
the code by `packages/core/tests/control/test_interface_doc.py`; a change to either side
fails the test until the other follows.

## Controller protocol

```python
class Controller(Protocol[S]):
    name: str
    def initial_state(self) -> S: ...
    def step(self, state: S, inputs: ControlInputs) -> StepResult[S]: ...
```

- `step` is called on a fixed tick (default 60 s) by whoever drives time. It never sleeps,
  never reads clocks, never mutates `inputs`; the returned state replaces the old one.
- Implementations: `OvenbirdController` (the controller) and, in the evaluation harness,
  `RecordedSetpoints` (the baseline: it writes the recorded applied water setpoint of every
  tick, whatever wrote it). Both are usable interchangeably by every harness.

## Inputs

```python
@dataclass(frozen=True)
class ControlInputs:
    now: Instant                     # ovenbird_core.instant.Instant
    snapshot: Snapshot               # ovenbird_core.store snapshot (values, ages, freshness, reasons)
    room: RoomInput | None           # chosen room-temperature signal resolved by the caller
    plan: PlanSlice | None           # planner output for `now` (None in phase 2 unless testing)
    mode: Mode                       # off | shadow | auto | manual
    override: Override | None        # manual setpoint/boost/stove request with expiry
    actual: PumpActual               # what the pump currently reports as applied (Z1 water target,
                                     # max pump duty, quiet mode, heating mode, Heatpump_State),
                                     # with freshness
    room_override: Override | None = None  # temporary room target (room_target or away),
                                     # next to `override` so a stove request can coexist
    power_command: PowerCommand = PowerCommand.NONE  # what became of ovenbird's own
                                     # SetHeatpump 0 of its power-off episode, as the command
                                     # adapter reports it: none | queued | sent | verified
    forecast: StoredForecast | None = None  # stored forecast hours and newest issue time,
                                     # read only by the forecast-effective outside
                                     # temperature (control_forecast_lead_*, off by default)
    uncontrolled_reason: ControlGap | None = None  # why ovenbird's setpoint does not
                                     # reach the pump, as the service knows it: paused (an
                                     # auto installation runs as shadow: pause, configuration
                                     # reset, release of control) | foreign_writer | hold |
                                     # budget | no_adapter (auto); the integrator holds
    outside_effective: EffectiveOutside | None = None  # a recorded forecast-effective
                                     # outside temperature (replay): used instead of
                                     # computing it from `forecast`
    restored: tuple[RestoredInput, ...] = ()  # pump values in `snapshot` the service took
                                     # from before its restart (signal, age_s); the note
                                     # names them
```

**After a restart** the broker replays HeishaMon's retained `main/*` topics, which are
not fresh (a retained delivery confirms nothing), and HeishaMon confirms unchanged ones
only in its next full dump (up to 300 s). The service bridges that wait with a
`RestartMemory` (`ovenbird_core.control.restart`) built from the latest journalled
decision: each fresh `main/*` input it used, with its value and the time HeishaMon last
confirmed it (`T` = decision time - recorded age). A replayed value is fresh at its real
age `now - T` only when it equals the remembered value, the signal had no live delivery
and no invalid payload since the start, `now - T` is at most 660 s (twice the 330 s
freshness limit), HeishaMon is alive with its `LWT` not `Offline`, its uptime is at least
`now - T` (no reboot since) and it has not dropped out since the service first saw it
(a reconnect does not republish). A differing replay is a newer value and waits for
HeishaMon. A signal leaves the memory once HeishaMon delivers it live; the memory ends
when none is left. Restored values reach the controller only: it decides on them and
the decision is recorded, but while any input is restored every `send` of the arbiter
becomes a `skip` with the reason "inputs from before the restart", so nothing is written
until HeishaMon has confirmed the inputs live (the arbiter compares with the live values
as always). Known limit: a HeishaMon dropout and reconnect, or a broker restarted from
older persistence, between the previous run's last decision and the new start leaves no
trace the service can see, so a value changed then can be bridged with the old one until
HeishaMon's next dump; as nothing is sent meanwhile, it can only colour the recorded
decision. `control_restart_memory_enabled` (on, advanced) switches the memory off: no
memory at the next start, and one still bridging is dropped when the setting is applied.
The note adds
"Heating_Mode and Operating_Mode_State from before the restart (up to 6 min old; ...)".

The caller resolves the room sensor into a `RoomInput`, so the controller does not need to
know which entity is the room sensor or how it reports:

```python
@dataclass(frozen=True)
class RoomInput:
    value: float                     # °C
    age: float | None                # s since the last proof of life: a report of the value or
                                     # of a liveness signal (alias property `alive_s`)
    fresh: bool                      # usable under the caller's staleness policy
    source: SignalId                 # signal id of the value
    reason: str | None               # why it is not usable, when the source invalidated it
    quantum_k: float                 # sensor step: the value is known to within this (0: unknown)
    held_s: float | None             # s since the value last changed
    alive_by: SignalId | None        # liveness signal that gave the last proof of life, if not
                                     # the value itself
    profile: RoomProfile             # periodic | on_change
```

### Outside temperature of the heating curve

By default the pump's `main/Outside_Temp` drives everything that depends on the outside
temperature. `OvenbirdConfig.outside` (`OutsideSource(signal, max_age_s, plausible_min_c,
plausible_max_c, max_deviation_k)`, service settings `control_outside_signal`,
`control_outside_max_age_s` (default 30 min, 5 min … 24 h),
`control_outside_plausible_min_c` (default −40 °C, −60 … 0 °C),
`control_outside_plausible_max_c` (default 50 °C, 20 … 70 °C) and
`control_outside_max_deviation_k` (default 10 K, 2 … 50 K)) names another thermometer
(`ha/<entity_id>` or an MQTT input's signal, in °C) for the weather-dependent base only:

- **Uses the chosen sensor:** the outside filter and with it the curve term (its note
  ends `… °C raw from ha/sensor.garden`), the plan's outside-dependent weight and
  `outside_filtered_c` (the filtered value on the curve and weather pages). The chosen
  signal is listed in `inputs_used`; `controller_state` carries `outside_source`,
  `outside_fallback` and `outside_reason` (null while the chosen sensor is used, otherwise
  `missing`, `stale`, `implausible` or `deviates`).
- **Keeps the pump's sensor:** the safety envelope (`SafetyLimits.bounds`, the
  HeishaMon fallback rule knows only that sensor), the held bounds while inputs are
  missing, the safety monitors, the measured outside line of the weather report and the
  trial summaries.
- **Stale:** while the chosen signal is missing, not fresh or older than `max_age_s`,
  the curve uses the pump's value; the note then reads `… °C raw from the pump:
  ha/sensor.garden is stale, 42 min old` (`has no value`, or `has no usable value, unit:
  …` for a value the store refused) and the service raises `outside_sensor_stale`
  until the sensor reports again. The service's store judges the chosen signal by
  `control_outside_max_age_s` too, so a limit above the 30 min source default works (a
  signal that is also the room signal keeps the room profile's limit).
- **Implausible:** a fresh value that is no finite number or lies outside
  `plausible_min_c` … `plausible_max_c` (`… is implausible, 60 °C is outside -40…50 °C`),
  or that is more than `max_deviation_k` from the pump's fresh reading (`… is too far from
  the pump, 20 °C against 8 °C, more than 10 K apart`; without a pump reading only the
  range applies), is not used either: the curve takes the pump's value, so one bad sample
  never enters the outside filter, and the service raises `outside_sensor_implausible`
  (clearing `outside_sensor_stale`, and the other way round).

Without `outside` the decision record is byte-identical to before (no extra note,
reference or state keys).

### The house curve term

With `control_house_curve_mode` `advise` or `on` ([design](design.md#house-curve)) the controller
computes the house curve of every controlled tick with `house_curve_step` and the room PI's
integrator is limited to `control_house_curve_integral_limit_k` while the curve is applied. In
`on` with valid approved parameters its water temperature replaces the `curve` term's value
(the decision note then reads "the house curve's 30.2 °C at 4.0 °C outside"); in `advise` it is only
recorded and the decision is byte-identical to `off`. Mode `off` adds no key. The record keeps
every input at full precision, so a replay reproduces the term without the forecast feed.
All keys are in `controller_state`:

| Key | Meaning |
| --- | --- |
| `house_curve_mode` | `advise` or `on` |
| `house_curve_applied` | `true` when the house curve replaced the curve term's value this tick |
| `house_curve_fallback` | why the configured curve stays: `no_params`, `invalid_params`, `fixed_water`, `no_target`, `no_outside`; `null` when computed |
| `house_curve_c` | the house curve's water temperature after the deviation clamp, °C |
| `house_curve_water_c` | the same before that clamp |
| `house_curve_clamp` | `deviation_low` or `deviation_high`: which side of the configured curve ± `max_deviation_k` limited it; `null` when none |
| `house_curve_clamp_basis` | `effective` or `measured`: whether the configured curve at `T_eff` or at the measured, filtered outside temperature bound the clamp (the limit is the intersection of both bands); `null` without a clamp |
| `house_curve_configured_measured_c` | the configured curve at the measured, filtered outside temperature (the second band of the clamp) |
| `house_curve_configured_c` | the configured curve at the same outside temperature, °C |
| `house_curve_target_c` | the room target the formula used (after its rate limit of `target_rate_k_per_h`), °C |
| `house_curve_room_target_c` | the room target in effect, °C |
| `house_curve_outside_c` | `T_eff`, the outside temperature the formula used, °C |
| `house_curve_outside_source` | `forecast` (the forecast-effective value) or `measured` (the filtered one) |
| `house_curve_forecast_issued_ts` | issue time of the newest stored forecast, unix seconds |
| `house_curve_sun_wm2` | irradiance over the lead window, W/m²; `null` without |
| `house_curve_q_w` | the heat need `Q`, W |
| `house_curve_sun_w` | the sun's gain taken off `Q`, W (0 while `use_sun` is off) |
| `house_curve_flow_lpm` | the flow `K_s` was computed at, l/min |
| `house_curve_flow_source` | `live` (filtered `Pump_Flow`, clamped) or `reference` (the calibration's flow, before any live flow) |
| `house_curve_flow_w_per_k` | the flow's heat capacity `W`, W/K |
| `house_curve_k_s_w_per_k` | the emitter seen from the supply, W/K |
| `house_curve_floor_k` | the steady part `Q / K_s`, K |
| `house_curve_cycling_k` | the cycling calibration `c_full + c_cycle x max(0, 1 - Q / Q_full)`, K |
| `house_curve_candidate_id` | the approved candidate the parameters came from, if known |

Water temperature = target + `house_curve_floor_k` + `house_curve_cycling_k`.

**Effective outside temperature.** While `control_forecast_lead_enabled` is on, each record also
carries `outside_effective_c` (the value in use), `outside_effective_source` (`forecast` or
`measured`), `outside_effective_reason` (why it fell back: `measured_missing`, `no_forecast`,
`forecast_stale`, `bias_large`, `no_forecast_now`, `forecast_disagrees`, `forecast_short`,
`not_finite`; `null` with source `forecast`), `outside_effective_forecast_c` (the bias-corrected
window mean), `outside_effective_hours` (forecast hours used), `outside_effective_sun_wm2` and
`outside_effective_bias_k` (the correction added to the forecast). The house curve uses
`outside_effective_c` as `T_eff`; without the lead it uses the filtered outside temperature
(`house_curve_outside_source` `measured`).

**The integrator outside control.** The room PI integrator holds with `frozen_by`
`not_in_control` whenever ovenbird's setpoint does not reach the pump, and no silent-device
rollback is applied. A tick without control carries `control_gap`: `shadow`, `off`, `paused`,
`refused`, `foreign_writer`, `hold`, `budget` or `no_adapter` (the configured mode, an operator
pause or release, a refused gate, and in `auto` a foreign-writer hold, any other adapter hold,
the daily write budget used up, no adapter). The first controlled tick after a gap that reset
the integrator carries `integral_reset_k`, the value it had. The reset happens always after
`shadow` and `off`, and after `paused`, `foreign_writer` and `no_adapter` once the gap lasted
`control_feedback_go_live_reset_after_s` (6 h; 0 turns off only that length-based reset);
`refused`, `hold` and `budget` never reset it. Both keys are absent on a controlled tick that did
not reset.

**The room trend.** With `control_feedback_trend_td_s` above 0 (off by default; at most 8 h) the
room feedback adds a derivative on the measured room: `room_feedback` is
`kp · (error + trend_k) + I`, with `trend_k = clamp(−Td · slope, ±control_feedback_trend_limit_k)`
(0.3 K room, at most 1 K) and the slope from a fast and a slow room filter
(`control_feedback_trend_fast_s` 1800 s, `control_feedback_trend_slow_s` 5400 s; fast below slow).
A controlled tick then carries `room_slope_k_per_h`, `trend_k` and `trend_frozen_by` (`null`
while it works; else `no_room`, `room_untrusted`, `fallback`, `stove`, `stove_tail`, `summer`,
`go_live`, `gap` or `start`, with `trend_k` 0), and the state carries the filters `room_fast_c`,
`room_slow_c` and `room_trend_at`. With the term off none of these keys appears. Applying
another room sensor (`control_room_signal`) or a room profile of another kind or step clears
the filters, so the slope never compares two sensors.

**The floor stop.** With `control_cycling_floor_stop` `shadow` or `on` (off by default) every
decision carries `freq_regime` (`off`, `mild_floor`, `cold_floor`, `modulating` or `unknown`,
from `main/Compressor_Freq` and the pump's `main/Outside_Temp`, see
`ovenbird_core.pumpmodel.frequency_regime`), `floor_since` and `at_floor_s` (`null` off a
floor), and a controlled one `floor_stop`. A stage-5 decrease at a floor that meets the pump's
stop rule (outlet ≥ new setpoint + `stop_delta_k` − `margin_k`, 1.5 K: the outlet does not follow
the setpoint down at a floor, and it moves in 0.25 K steps and drifts over the rule's three minutes)
is a stop decision: with `on` it is held at the current setpoint (binding and reason `floor_hold`,
`floor_stop` `hold`) unless the continuous setpoint lies at least
`control_cycling_floor_stop_k` (1.5 K) below the current setpoint or the room is above its
target with a room trend ≥ 0 (binding and reason `deliberate_stop`, `floor_stop` `stop`); with
`shadow` the decision is unchanged and `floor_stop` says `would_hold` or `would_stop`. A verdict
the cycling floor or a safety bound overrides is not recorded (`floor_stop` `null`), and nothing
is checked (`floor_stop` `null`, no hold) during a manual setpoint, a wood-stove episode or
its tail, or while the summer switch is on: their setpoint steps are their own. The note
gives the clause, e.g. "lowering to 30 °C stops the compressor (20 Hz mild floor, outlet
32.4 °C): room +0.25 K, rising". The floors are expert settings
(`control_cycling_floor_mild_hz` 21 Hz, `_cold_hz` 36 Hz, `_cold_at_c` 4 °C, `_mild_at_c` 5 °C).

**The late raise.** With `control_cycling_raise` `late` (default `legacy`) the cycling floor
inside the minimum-run window is `outlet − control_cycling_late_raise_at_k` (1.75 K; 1.5 to
below 2 K) instead of `outlet − stop_delta_k + margin_k`, so it raises only once the outlet lies
more than that above the current setpoint, and then to at least `outlet − stop_delta_k +
margin_k` (at most `max_raise_k` above the unconstrained value). The window opens at a
compressor start and again at the run's first flip of the compressor from the mild to the cold
frequency floor (later flips of the same run open none). After the window a stepped release
follows: the setpoint comes down at most 1 K per `ramp_dwell_s` (the step has no deadband).
For `control_cycling_release_max_s` (30 min) it does not go below `outlet − stop_delta_k +
margin_k` unless the room has been above its target, by more than one sensor step, during this
release (the release then steps without that guard to its end), and an outlet more than the
margin above the setpoint raises it as in the window, but not within `ramp_dwell_s` of a release
step unless the outlet already meets the pump's stop rule (`stop_delta_k` above the setpoint).
Past that bound the steps go on without the guard and without a raise, so the rest of the
release takes at most the raise's size times `ramp_dwell_s`. It ends once its next step reaches
the calculated setpoint or the safety minimum (the last kelvin is the controller's own, with its dwell and deadband), and
at a wood-stove episode or its tail or the summer switch; while some inputs come from before a
restart (nothing is written) it holds the setpoint. No floor in a defrost or DHW run and none for a
manual setpoint; the safety clamp has the last word. The binding and reason stay `cycling_floor`
and `cycling_protect`; the `cycling_floor` term's note names the step ("late raise: outlet 36 ≥ sp
34 + 1.75 → keep ≥ 34.50 °C", "stepped release 37 → 36 °C", "stepped release holds 37 °C"). A
controlled decision carries `cycling_phase` (`window`, `release` or `null`) and the state
`floor_window_at` while a window or its release is open, `floor_flipped` once the run's flip
opened a window, `floor_warm` once the room was warm in the release and `floor_step_at` after a
release step, each only with `late` and only while set; the state keeps the frequency regime
(`freq_regime`, `floor_since`, `at_floor_s`) with `late` or the floor stop. With `late`,
`control_cycling_late_raise_at_k` must lie below `control_cycling_stop_delta_k`
(`late_raise_not_below_stop`).

## Outputs

```python
@dataclass(frozen=True)
class StepResult(Generic[S]):
    state: S
    intents: tuple[CommandIntent, ...]   # desired pump settings this tick (may be empty)
    decision: DecisionRecord

@dataclass(frozen=True)
class CommandIntent:
    kind: IntentKind                 # see IntentKind below
    value: int                       # integer as HeishaMon expects
    reason: ReasonCode
```

Intents are **desired states, not commands**: the harness or the live arbiter compares them
with `actual` and decides what (if anything) to send, applying rate limits and verification.
Which HeishaMon command carries a `water_setpoint` (SetCurves `target.high` vs
`SetZ1HeatRequestTemperature`) is the adapter's concern, decided by the phase-3 spike.

An intent kind that is absent asks for nothing: during a defrost the pump drives its own
duty and ignores `Max_Pump_Duty` (`Pump_Duty` sits at a high value of the pump's own while
`Max_Pump_Duty` keeps the setting), so the ovenbird controller issues no `max_pump_duty`
intent then and keeps its desired duty for after the defrost; the adapter drops a queued
duty while `Defrosting_State` reads 1.

## Decision record

```python
@dataclass(frozen=True)
class DecisionRecord:
    at: Instant
    controller: str
    mode: Mode
    ladder: LadderLevel              # see LadderLevel below
    terms: tuple[Term, ...]          # named contributions, e.g. curve, room_feedback, plan,
                                     # start_ramp, stove — each with value before
                                     # and after its own clamp and a short note
    pre_round: float | None          # setpoint before rounding/deadband/dwell
    setpoint: int | None             # resulting desired water setpoint
    binding: str | None              # the constraint that determined the result, if any
    flip_distance: float | None      # how far an input must move to change the decision
    inputs_used: tuple[InputRef, ...]  # signal id, value, age, source (incl. forecast issue time)
    controller_state: Mapping[str, float | int | str | bool | None]  # integrator, ramp phase,
                                     # timers — flat, JSON-friendly
    reason: ReasonCode
    note: str                        # one human sentence, e.g. "Room 0.4 K below target;
                                     # PI adds +1.2 K to the curve's 31.0 °C"
    flip_input: str | None           # the input `flip_distance` is measured in
    intents: tuple[CommandIntent, ...]  # the step's intents, stored with the decision
    actor: str | None                # who set an active override
    schema: int                      # schema version of the stored form
```

Every record is serialisable to JSON with a stable schema (the open-loop result DB and the
live decision log store exactly this). The note names what shaped the decision: an active
defrost or DHW run ("defrost in progress: integrator frozen, no decrease"), the skipped duty
command in a defrost, whether the cycling floor raised the setpoint or limited a decrease,
an integer safety clamp ("safety bound envelope_max clamps 32 → 31 °C"), and, for an
`on_change` room sensor, the held value with its last proof of life ("device alive
(humidity 4 min ago)" only when a liveness signal reported; "last report 2 h ago"
otherwise) and the cooling authority when it is reduced or the feedback cools. When the
room value is stale or implausible the `room_feedback` term keeps the held offset
`H = min(output_limit_k, max(0, I) + min(held_step_max_k, kp·step))` (the positive
integrator plus the P part of one sensor step, bounded to 0.4 K by default), fading to zero
over 24 h, and its note says so ("keeps the held offset +0.8 K (positive integrator plus
one sensor step), fading to 0 over 24 h (stale for 2 h 10 m)"); at reduced cooling
authority `a` the term is `u_lim·a + (1−a)·H`, so it meets that value as the authority
reaches zero. Cooling the integrator did since the sensor's last proof of life is undone
when the device has been silent past the alive-decay start or its value goes stale or
implausible (`frozen_by` `room_silent_rollback` or `room_lost_rollback`; defrost, DHW and a
wood-stove episode defer it).

## Wood-stove mode

Optional (`OvenbirdConfig.stove`, a `StoveConfig`; `None` disables it, manual requests
included). A wood stove in the room the sensor is in heats that room far above the rest of
the house on the same heating loop; the room PI would saturate, wind its integrator down
and leave the house cold for hours afterwards. Wood-stove mode backs off instead and keeps
the integrator for afterwards.

- **Entry** (automatic, `auto`): the room value is fresh, plausible and trusted with full
  cooling authority (alive, not held too long), no sensor fault is pending (below), with
  a fresh reference room the room is at least `reference_gap_k` (1 K) above it, and it
  reaches `comfort + enter_above_k` (1.5 K, trigger `level`), or it rose by `rise_k`
  (1 K) within `rise_window_s` (30 min) (trigger `rise`; optional). The rise is measured
  from the comfort target or the window's lowest value, whichever is higher, and the
  room must be above the window's highest value at the time that low was set (the level
  before a dip): the rebound after airing (22 → 19 → 22 °C) is no stove. **Manual**: an
  `Override` of kind `stove` with value 1 and its own `until` (trigger `manual`).
- **Sensor fault, not a stove**: a stove warms a room by about 1 K per 10 min at most. A
  plausible room value that rose by `fault_step_k` (2 K) or more within
  `fault_step_window_s` (10 min), counted from that window's lowest value or from the
  level before a dip when that is higher, is a sensor fault (`stove_fault`,
  `stove_jump_k`): it ends an automatic episode (`room_jump`), and the automatic
  detection (also the hand-over) stays off until the trusted room value has been below
  the exit threshold. A manual episode continues. The cross-check (below) then flags
  the value as usual.
- **While active**: the room PI is frozen and its integrator held at its value from before
  the episode (`frozen_by` contains `stove`; no wind-down, no silent-device rollback); a
  plan is paused. The plausibility cross-check keeps running in stove mode: its
  threshold is widened by `crosscheck_allow_k` (4 K, so 5.5 K by default;
  `room_crosscheck_threshold_k` in the record), the offset is not learned, its timer
  restarts at the entry, and a verdict latched before or during the episode holds until
  room and cross-check agree again (a changing room value does not clear it, unlike
  outside an episode). A stove therefore raises no `room_implausible`, a sensor stuck far
  above the house still does (and ends an automatic episode as `room_untrusted`), and a
  manual request never clears a latched `room_implausible`. The `stove` term lowers the
  curve:
  `stove = −backoff · share`, with `backoff = backoff_k` (3 K) or, with `to_minimum`,
  `curve − safety low` (down to the safety minimum), and
  `share = clamp((reference − (floor − band)) / band, 0, 1)` while the optional reference
  room (e.g. the hall, `reference`) is below its floor (`reference_floor_c`, band
  `reference_band_k` 1 K), else 1; a configured reference without a fresh temperature
  (stale, unknown, not °C or outside −40…60 °C) keeps half (`share = 0.5`: fail safe,
  neither the full back-off nor none; the service raises `stove_reference_missing`).
  Start ramp, cycling
  floor, rounding/deadband/dwell, the defrost and DHW rules and the safety clamps apply as
  always: by default the pump stays on and "off" is the low setpoint; only with
  the opt-in power-off rule (below) ovenbird switches the pump off. The reason is `stove`
  unless a binding (a hold, the start ramp, the cycling floor, a safety clamp) decides.
- **Exit** (automatic): an automatic episode stays active while the trusted room value is
  above the exit threshold `comfort + enter_above_k − exit_hysteresis_k`. It ends below
  it once `min_active_s` (60 min) has passed (`cooled`), at the hard cap `max_active_s`
  (8 h, `max_active`), at once when the room value loses that trust (`room_untrusted`,
  also when the stove-mode cross-check latches) or jumps (`room_jump`), or, with a fresh
  reference room, once `min_active_s` has passed and the room is less than half of
  `reference_gap_k` above it (`reference_warm`: the whole house is warm, the room PI
  handles that). A manual episode ends with its override (`manual_ended`), unless the
  room is still above the exit threshold: then the automatic detection takes it over
  (trigger `handover`), but only with a trusted room value that was also trusted when the
  manual episode began, no pending sensor fault and the reference gap met. An override
  of kind `stove` with value 0 stops any episode (`manual_stop`).
- **Re-arming**: after `max_active` the level trigger waits until the room has been below
  the exit threshold once (`stove_level_blocked`), but a new fast rise (its window
  restarts at the exit) starts a new episode. After `room_untrusted` the room value must
  be trusted again without a break for `reentry_hold_s` (15 min; 0: at once) before an
  automatic entry (`stove_reentry_wait`, `stove_trusted_since`). After a manual stop the
  detection re-arms only once the room has cooled below the exit threshold
  (`stove_blocked`). A manual request is never held back.
- **Record**: the state lives in `OvenbirdState` (`stove_source`, `stove_trigger`,
  `stove_since`, `stove_entry_c`, `stove_integral_k`, `stove_blocked`,
  `stove_level_blocked`, `stove_reentry_wait`, `stove_trusted_since`, the fast-rise
  window `stove_low_c`/`stove_low_at`/`stove_high_c`/`stove_high_at`/`stove_predip_c`,
  the sensor-fault window `stove_step_low_c`/`stove_step_low_at` and `stove_fault`),
  carried over configuration changes (a
  configuration without stove mode ends the episode). With stove mode configured every
  decision adds `stove_state` (`active` | `inactive`), `stove_event` (`entered` | `exited`
  on the tick it happened), `stove_exit`, `stove_started` (ISO time), `stove_active_s`,
  `stove_until` (manual), `stove_enter_c`, `stove_exit_c`, `stove_rise_k`,
  `stove_jump_k`, `stove_fault`, `stove_backoff_k` (effective), `stove_reference_c`,
  `stove_reference_floor_c`, `stove_reference_gap_k` (room minus reference) and
  `stove_reference_share`, plus the
  `stove` term with a note; the decision note starts with "Wood-stove mode (auto, level at
  23.4 °C, 1 h 20 m): room PI paused with the integrator held at +0.4 K; …".

## Pump power

`PumpActual.heatpump_state` carries `main/Heatpump_State` (1 on, 0 off).

- **Wall panel** (always): a pump that reports 0 while ovenbird did not switch it off
  refuses the tick with `pump_off_panel`: no intents at all, the integrator frozen
  (`frozen_by` `pump_off_panel`), the stove detection held, and an episode of ovenbird's
  whose switch-off was not verified yet is dropped (ovenbird never switches that pump
  on). Switched on again, control resumes with the start ramp and the kept integrator.
  While ovenbird has the pump off itself the controller keeps deciding (`frozen_by`
  `pump_off`).
- **Power-off rule** (opt-in, `OvenbirdConfig.power`, a `PowerConfig`; `None` or both
  causes off disables it): intent `pump_power` (0 off with reason `stove`, `summer` or
  `schedule`, 1 on with `pump_power_on`). Off during a stove episode with a trusted room
  at or above the off threshold (`stove`), while the summer switch is on (`summer`), or
  while a `pump_power` 0 entry of the time schedule is in effect (`schedule`, see Time
  schedules). Thresholds:
  `mode` `absolute` (`off_c` 23.0 °C, `on_c` 22.5 °C) or `relative` to the room target
  in effect, comfort plus a boost or away shift (`off_k` 2.0 K, `on_k` 1.5 K). Dwell:
  `min_off_s` 20 min from the verified switch-off (not for an immediate switch-on),
  `min_on_s` 30 min. The switch-off waits for a defrost, a DHW run, a known pump power
  and the compressor's minimum-run window (`CyclingConfig.min_run_s` after a start ovenbird
  saw). On again when the episode or summer ends, the room drops below the on threshold
  or loses trust; at once when the rule is removed or the mode is manual. A summer
  switch whose slow mean was reset (a stale restart) does not end a summer off while
  the mean warms up, unless the young mean already lies below the switch's on
  threshold. Shadow records "would switch …" and never claims ownership; in `off`
  (refused) and shadow no power intent goes out while ovenbird owns the off, so the
  pump stays off. A "would switch off" episode handed to a sending mode (Shadow to Auto,
  a resume) passes the same checks as a new switch-off first (defrost, DHW, known power,
  the compressor's minimum run, `min_on_s`): until then the note says "… asks the pump
  off, but not yet: …" and no intent goes out. A holding tick repeats ovenbird's
  switch-off only once a controlled tick in a sending mode asked it (`power_sent`), so a
  handed-over episode is never switched off by a hold, and only while the rule still
  allows its cause; once the cause was switched off it repeats nothing and the next
  controlled tick switches the pump on at once.
- **Ownership** (`OvenbirdState`): `power_owner` (`stove` | `summer` | `schedule`;
  set while ovenbird asks the pump off; it passes between causes without a switch-on,
  see Time schedules), `power_sent` (asked in a sending
  mode; claims nothing), `power_verified` (the adapter verified ovenbird's own
  `SetHeatpump 0`: only now is the off ovenbird's), `power_off_seen`,
  `power_wall_override` (switched on at the panel during ovenbird's own off: it stays on
  until no cause holds the episode any more (the stove episode, the summer switch and
  the scheduled off period ended) or the cause is no longer configured;
  room threshold, room trust and manual mode do not end it), `power_on_wanted`,
  `power_off_at` (the verification time once verified), `power_on_at`,
  `power_panel_off`. An off seen while ovenbird's switch-off is `sent` counts as
  ovenbird's pending the verification; an off seen while it is `none` or `queued` is
  the panel's. An episode that ends before the verification switches nothing on (one
  still `sent` is awaited first). Residual race: a wall "off" within the seconds
  between ovenbird's publish and the read-back is indistinguishable from ovenbird's own
  and counts as ovenbird's; a restart in that window loses the in-flight state and
  counts the off as the panel's. A hold repeats the episode's off intent, and its on
  intent only after a verified off.
- **Record**: with the rule configured, the pump reporting off or ownership kept, every
  decision adds `pump_power` (`on` | `off_ovenbird` | `off_panel` | `unknown`) and, with
  the rule or during an episode, `power_command`; with the rule also `power_mode`,
  `power_off_c`, `power_on_c`; the `power_*` state keys appear only while not at their
  defaults; the note ends with a "Pump power: …" sentence ("asking the pump off",
  "switching the pump off …: nothing sent yet / the command waits in the queue / sent,
  waiting for the pump to confirm", "off by ovenbird", "switching the pump on again").
  Records without the rule and with the pump on are unchanged.

## Time schedules

`OvenbirdConfig.schedule` (a `ScheduleConfig`, `ovenbird_core.control.schedule`; `None`
disables it, the service sets it from `control_schedule_*`) holds up to 16 weekly
entries: an id (1 to 99, unique), weekdays, a local time `HH:MM` in `timezone`
(`control_timezone`), an action with its value, optional conditions and an enabled flag.

| Action | Slot | Value |
|---|---|---|
| `room_comfort` | `room` | none: `comfort_room_c` |
| `room_setback` | `room` | none: comfort − `setback_k` (2 K; 0.5 to 6 K) |
| `room_target` | `room` | °C, 10 to 25 |
| `quiet` | `quiet` | level 0 to 3 |
| `pump_power` | `power` | 0 off, 1 on; only with `power` (`control_schedule_power`); an enabled 0 entry without an enabled 1 entry keeps the pump off until the schedule changes (warning `schedule_power_never_on`) |
| `stove_detection` | `stove` | 0 off, 1 on: the automatic wood-stove detection |
| `summer_switch` | `summer` | 0 off, 1 on: the summer switch may act |
| `day_shift` | `day_shift` | 0 off, 1 on: a `rule` plan slice (the sun day shift) applies |

- **State-based**: per slot the entry in effect is the one whose latest occurrence
  (looking back up to 8 days) is the most recent at or before now. Nothing fires on an
  edge: a restart, a configuration change or an outage lands in the state the schedule
  describes, and a slot without an entry leaves its feature as configured.
- **Clock**: an entry at a time that does not exist (daylight saving time starts)
  occurs at the next valid minute (02:30 becomes 03:00); a time that exists twice
  occurs once, at its first instance. Two entries of one slot at one instant: the later
  clock time wins, then the later one in the list (the service refuses two enabled
  entries of one slot at the same time on a common day, `schedule_clash`).
- **Conditions** (`outside_above_c`, `outside_below_c`, `room_above_c`, `room_below_c`):
  positive "applies only while" conditions on the curve's outside value and the trusted
  room value (HeishaMoNR's scheduler uses blocking conditions instead). An entry whose
  conditions fail is skipped: its slot falls back to the entry in effect before it.
  **Latched**: the verdict is taken when the entry takes effect (its occurrence passes,
  or the first tick after a start or a schedule change) and re-checked at most every
  `recheck_s` (30 min; 5 min to 2 h) with 0.5 K of hysteresis once it holds; a value
  unknown at a check keeps the previous verdict. Continuous conditions would flip the
  room target, the quiet level or the pump's power on a value hovering around the
  limit; a verdict latched for good would not follow a night that turned frosty or
  survive a restart. `OvenbirdState.schedule_met` (bit per entry position),
  `schedule_checked_at` and `schedule_sig` (the schedule's checksum; another one drops
  the verdicts) keep them; they appear in the flat state only with a schedule.
- **Precedence** per slot (higher rows win; "plan" is the plan slice, which always
  stays on top of the room target in effect):

| Slot | Order |
|---|---|
| room target | away > boost (`room_override`) > schedule > comfort; a stove episode or the summer switch pauses a scheduled target (`schedule_room_paused` `stove` / `summer` / `room_target`); the plan's room offset adds to the target in effect; the stove's relative thresholds (entry shift, `relative` power thresholds) use the target in effect |
| quiet level | the higher of the quiet windows' level and a `quiet` entry; the start level and the defrost choice act on that as before |
| pump power | the wall panel (off: refusal, nothing sent; on during ovenbird's off: wins until no cause holds) > the owner causes schedule > summer > stove; a `pump_power` 1 entry only ends the schedule's own off |
| stove detection | a manual stove request > the `stove_detection` entry > `StoveConfig.auto` (an entry 0 also ends an automatic episode) |
| summer switch | the `summer_switch` entry 0 keeps the switch from acting (no minimum, no summer power-off); the slow mean keeps running |
| day shift | the `day_shift` entry 0 pauses `rule` slices (`PlanPause` `schedule`); optimiser slices are not affected |

- **Power ownership**: a new episode takes the highest cause that asks the pump off
  (schedule, summer, stove). During an episode a higher cause that asks takes over, and
  when the owner's cause ends a lower one that still asks does, without switching the
  pump on in between: the off stays verified and ovenbird's, `power_off_at` (the
  minimum off time) keeps running from the first switch-off, a wall override stays, and
  the episode ends only when no cause holds. A scheduled off obeys the same rules as
  the others: the minimum on time and the compressor's minimum run before the
  switch-off, no switch-off in a defrost or a DHW run, the minimum off time before the
  switch-on, a panel off blocks it (ovenbird never switches a panel's off on), a wall
  on holds until the scheduled off period ends, and ovenbird owns the off only after
  its own `SetHeatpump 0` is verified. Without `ScheduleConfig.power` (and
  `PowerConfig.schedule`) a power entry is ignored and no power intent is ever made for
  the schedule.
- **Record**: reason `schedule` while the scheduled room target is not comfort and no
  stronger reason applies; term `schedule` (K; with a PI room the shift moves the room
  target and the term is 0, without one it maps to water through the curve slope,
  clamped to `plan_max_water_k`); per slot in effect `schedule_<slot>_entry` and
  `schedule_<slot>` (°C for the room, the level, 0/1 for a switch), and
  `schedule_room_paused`. The note gets a clause before the plan's
  ("schedule: setback 18.0 °C since 23:00 (Mon-Fri entry 3)") and a sentence for the
  other slots ("Schedule: quiet level 2 since 22:00 (daily entry 5)"). Shadow records
  what a scheduled power entry would do ("would switch …"); `off` and pause behave as
  for every other intent.

## HeishaMoNR control options

Four opt-in choices that HeishaMoNR makes differently. Each default keeps the behaviour
above, and a record made with the defaults is byte for byte the one made before they
existed.

- **Room correction cap** (`RoomFeedbackConfig.upper_limit_k`, unset by default, 0 to
  15 K). The room feedback is clamped to `[−output_limit_k, upper_limit_k]` instead of
  `±output_limit_k`: `output_limit_k` (0 to 5 K, 3 K) stays the cooling limit and the
  default of the heating one. HeishaMoNR's "incremental setpoints" raise the water by up
  to a custom maximum (around +15 K) when the room is far too cold. The integrator's
  upper clamp scales in the same ratio (`integral_limit_k · upper / output`), so the
  larger correction can also be held at rest; its lower clamp stays `integral_limit_k`,
  and anti-windup stops it at either limit. The held offset of a lost room value is at
  most the upper limit. The safety envelope and the maximum supply still clamp the sum
  afterwards. In the service a cap above 5 K needs pro mode (`pump_pro_enabled`): the
  validation error `upper_limit_needs_pro` refuses it without pro mode, and refuses
  switching pro mode off while the cap is above 5 K, so the cap in effect is always the
  one configured (never clamped behind the operator's back).
- **Frequency-based soft start** (`StartRampConfig.restart`, off). When the start ramp's
  hold phase ends (its non-defrost run time reaches `hold_s`) while the compressor still
  runs above its relaxed frequency, the hold starts again (`ramp_elapsed_s` back to 0,
  `ramp_restarts` + 1), at most `max_restarts` (7) times per run; a new run starts the
  count again. The relaxed frequency is `relaxed_hz` (21 Hz), or `tcap_hz` (36 Hz) for a
  T-CAP unit (`tcap`) below `tcap_below_c` (5 °C) of the pump's outside temperature or
  without one. The restart is checked once, at the end of each hold, as HeishaMoNR's
  SoftStart (v2) checks once when its phase 1 ends; the cap keeps tracking the outlet
  and never drops. The `start_ramp` note says "hold restarted 1 of 7 times"; the record
  adds `ramp_relaxed_hz` and, while above zero, `ramp_restarts`.
- **Quiet level during a defrost** (`QuietStartConfig.defrost`: `keep` | `default_level`,
  `keep`). With quiet mode around a start, `keep` repeats the level of the tick before the
  defrost. `default_level` asks for the scheduled level (level 0 outside the quiet
  windows) from the first tick that sees `Defrosting_State` 1, as HeishaMoNR's quiet-mode
  add-on and quiet mode manager send their default level at the defrost start; after the
  defrost the usual rule applies again (the start window if it still runs, the armed
  level while the compressor is off, else the schedule). The command adapter sends quiet
  commands during a defrost (it drops only the pump duty there), so the level goes out at
  the defrost start, spacing and budget permitting. The record adds `quiet_start_defrost`
  and the note "defrost: quiet level 0 (the scheduled level)".
- **Room-sensor fallback** (`OvenbirdConfig.room_fallback`, a `RoomFallbackConfig`;
  `None`, off). Once the room sensor has given no trusted value (fresh and plausible) for
  `after_s` (5 h; after a restart counted from its last proof of life), the room feedback
  uses `signal` (`main/Room_Thermostat_Temp`) while that value is fresh, a number inside
  `plausible_min_c` … `plausible_max_c` (5 … 35 °C: a zone without a thermostat reports
  a constant such as −128 or −78) and changed within `max_held_s` (24 h; a change time
  must be known). With the cross-check on the same signal its learned offset is taken
  off. The fallback input has the thermostat's step (`step_k`, 1 K) and drives the PI and
  its integrator like the room sensor: the lost sensor's rollback and its at-life mark do
  not apply while the fallback is used, so the integrator follows the thermostat and
  stays where the fallback left it when the fallback stops. It counts as reduced trust:
  the wood-stove detection, the stove term and the pump power-off still see no trusted
  room value, and a plan slice stays paused (`room_untrusted`). The room sensor takes
  over at its first trusted value. The reason is `room_fallback`; the record adds `room_fallback`
  (true while used), `room_fallback_signal`, `room_fallback_c`, `room_untrusted_s`,
  `room_fallback_reason` (why the thermostat is not used although due),
  `room_fallback_held_s` and `room_fallback_offset_k`, and the state
  `room_untrusted_since`; the `room_feedback` term and the note start with "fallback room
  input main/Room_Thermostat_Temp (no trusted room sensor value for 5.2 h)".

## Plan slices

A `PlanSlice` is the hook by which a planner reaches the controller: a room-temperature
offset (`room_offset_k`) with a reason (`plan_preheat` or `plan_setback`), a half-open
validity interval and its source (`PlanSource.RULE` or `PlanSource.OPTIMISER`). With an
active room feedback the slice shifts the room target; without one it maps to water through
the curve slope, clamped to `plan_max_water_k`. During a wood-stove episode the plan is paused
(the `plan` term reads "paused by wood-stove mode"). The ladder level follows the source
(`rule_plan` or `optimiser_plan`).

### The plan-slice contract

What a planner may rely on, and what it must do, when it hands the controller a slice:

- **Bound.** A `rule` slice is clamped to `±plan_rule_max_k` (setting
  `control_plan_rule_max_k`, default 1 K, at most 1.5 K; 0 disables rule slices) whatever
  the planner sent; the `plan` term and the decision note say when it was cut. An
  `optimiser` slice is not clamped.
- **Pauses.** A slice has no effect during a wood-stove episode, in its tail (the
  detection waits for the room to cool below the exit threshold) and while a room sensor
  exists but its value is not trusted (stale or implausible). A raised target lifts the
  stove's entry thresholds by the same bounded amount, so a room following a boost is not
  taken for a stove.
- **Everything after it still applies.** Start ramp, cycling floor, deadband and dwell,
  the defrost and hot-water freezes and the safety envelope act on the shifted sum as
  always; a set-back never lowers the water during a defrost or a hot-water run.
- **Validity.** The interval is half-open; an expired or future slice is ignored. A
  planner issues slices that expire by themselves shortly after its next evaluation is
  due, so a planner that stops leaves no offset behind.
- **One slot.** The service loop has one plan slot (`ControlLoop.plan_rule`). Its rule
  is asked for a slice before every controller step and told the decision afterwards; a
  rule that returns `None` (or fails, which is logged) leaves the controller's inputs
  exactly as without a rule, so `off` and `shadow` decide byte for byte like no rule.
- **Comfort floor.** The safety monitor's `room_below_floor` alarm follows the applied
  room-target shift downward (the effective target minus comfort), by at most
  `plan_rule_max_k`; a raised target never lifts the floor. It stays `ok` while the
  pump is off at the panel; while ovenbird has the pump off itself (verified; schedule,
  summer switch or wood stove) it still applies, and the alarm names the cause (message
  suffix, `detail` `pump_off_by`, cause-specific advice in the notification and the UI).

The sun day shift (the pure rule `ovenbird_core.control.dayshift`, re-exported by
`ovenbird.control.dayshift`; runner `ovenbird.control.dayshiftrun`; switch
`control_dayshift_use`) is the rule in the slot. Every window is a local time in
`control_timezone`, which defaults to UTC: set it to the house's zone before using the
shift. Every quarter hour it decides:

- **Boost** (`plan_preheat`, `+control_dayshift_boost_k`): inside the local day window
  when the forecast mean irradiance over the rest of the window is at least
  `control_dayshift_min_sun_wm2` and the filtered outside temperature and the forecast
  minimum over the rest of the window are at least `control_dayshift_min_outside_c`.
  While boosting the temperature limit is 1 K lower and the sun limit half, so the boost
  does not flicker around the limit nor end with the natural afternoon fall of the sun.
  The sun must also be there now: the forecast irradiance from an hour before to an hour
  after the evaluation must reach the same limit, so sun that the clouds overtake ends
  the boost.
- **Warm stop**: once the room reaches the boosted target, the boost ends for the rest of
  that day (`room_warm`). The sun then heats the room by itself; the day still counts as
  sunny.
- **Sunny day**: a day qualifies for a set-back in its night only after the boost
  conditions held with the offset at its full size for at least 2 h of its day window
  (with the boost at 0: the conditions alone). The time counts from one evaluation to
  the next, at most 15 minutes per interval, so one boosted quarter hour or a missed
  evaluation never qualifies a day.
- **Set-back** (`plan_setback`, `-control_dayshift_setback_k`): in the night after a
  sunny day, when the forecast minimum over the night is at least the outside limit
  (1 K lower once set back), and only while the room is at least 0.5 K above comfort
  when it starts (`room_below_target` otherwise): it spends heat the sun stored, not the
  next morning's comfort. It ends at `control_dayshift_night_end` or
  `control_dayshift_recovery_s` (default 4 h, about the recovery time of under-floor
  heating from a 0.5 to 1 K set-back) before `control_dayshift_comfort_at` (default
  07:00), whichever comes first, and starts back early enough that the offset is zero by
  then. With the defaults the set-back runs from 23:00 to 03:00 and the room has 4 h to
  return to comfort by 07:00.
- **Cancel**: a guard (forecast older than 3 h, room untrusted, wood stove, 12 h stove
  tail) ends the shift at once; a room more than 0.3 K below the lowered target ends the
  set-back for the rest of that night.
- **Steps**: planned moves change the offset by at most 0.25 K per quarter hour; each
  slice is valid for 20 minutes.
- **Replay**: a recorded tick that applied a day shift slice (ladder `rule_plan`) gets it
  back in an open-loop replay: its offset is the recorded `room_target_c` minus the
  comfort target the tick ran with (the value recorded as `derived/dayshift_offset_k`),
  or, without a room sensor, the `plan` term's water offset over the curve slope. The
  identity check therefore reproduces an `on` day. A candidate replays the shift the
  house had, not the one the rule would compute with the candidate's settings: the
  rule's own input, the stored forecast, is not replayed.

`on` is experimental: its simulator evaluation did not pass (see
[evaluation/dayshift.md](evaluation/dayshift.md)), so it is valid only together with
`control_dayshift_experimental_ok` (`dayshift_on_needs_ack` otherwise); see
`GET api/v1/control/dayshift` in `docs/api-v1.md` for the state, the recorded signals and
the journal entries.

## Vocabulary

`IntentKind`:

```text
water_setpoint, max_pump_duty, quiet_mode, pump_power
```

`LadderLevel`, from the richest to the most defensive behaviour:

```text
optimiser_plan, rule_plan, schedule_curve_feedback, curve_only, hold, refuse
```

`ReasonCode`, a closed `StrEnum`:

```text
curve, room_feedback, start_ramp, cycling_protect, defrost_freeze, dhw_freeze, room_stale,
room_implausible, heishamon_dead, mode_mismatch, mode_unknown, mode_off, inputs_missing,
safety_clamp, deadband_hold, dwell_hold, override, override_missing, plan_preheat,
plan_setback, pump_duty_heat, pump_duty_idle, quiet_schedule, quiet_start, stove,
room_target, away, summer, pump_off_panel, pump_power_on, room_fallback, schedule,
floor_hold, deliberate_stop
```

`RoomProfile`:

```text
periodic, on_change
```

## Operator settings and pro mode (outside the controller)

The controller's intents are its only output; pump settings an operator writes never
pass through it. The service's command adapter keeps a second closed allowlist for those
(`ovenbird_core.PumpSetting`, `PUMP_SETTINGS`): three always (`heat_delta`,
`pump_flowrate_mode`, `heating_off_outdoor`), seven more only in **pro mode**
(`pump_pro_enabled`, off by default; `PRO_SETTINGS`), and two pro one-shot actions
(`PumpAction`: `force_defrost` → `SetForceDefrost`, `error_reset` → `SetReset`). The
pump's power, the water setpoint, the maximum duty and the quiet level stay controller
intents and are never on that list.

| setting | command | range | read back on | HeishaMon source |
| --- | --- | --- | --- | --- |
| `quiet_mode_priority` | `SetQuietModePriority` | 0–1 | `Quiet_Mode_Priority` (TOP141) | `commands.cpp` `set_quiet_mode_priority`, byte 11 |
| `powerful_mode_time` | `SetPowerfulMode` | 0–3 (× 30 min) | `Powerful_Mode_Time` (TOP17) | `set_powerful_mode`, byte 7 |
| `holiday_mode` | `SetHolidayMode` | 0–1 | `Holiday_Mode_State` (TOP19; 1 and 2 = on) | `set_holiday_mode`, byte 5 |
| `heater_on_outdoor` | `SetHeaterOnOutdoorTemp` | −15 to 20 °C | `Heater_On_Outdoor_Temp` (TOP78) | `set_heater_on_outdoor_temp`, byte 85; `MQTT-Topics.md` SET46 |
| `heater_delay_time` | `SetHeaterDelayTime` | 0–60 min | `Heater_Delay_Time` (TOP96) | `set_heater_delay_time`, byte 104; range from HeishaMoNR |
| `heater_start_delta` | `SetHeaterStartDelta` | −10 to −2 K | `Heater_Start_Delta` (TOP97) | `set_heater_start_delta`, byte 105; range from HeishaMoNR |
| `heater_stop_delta` | `SetHeaterStopDelta` | −8 to 0 K | `Heater_Stop_Delta` (TOP98) | `set_heater_stop_delta`, byte 106; range from HeishaMoNR |

Every pro request follows the operator rules: refused (never clamped) outside its range,
compare-and-set on the fresh reported value, refused during a defrost, a DHW run or any
hold, one operator request at a time, verified on the read-back topic, journalled,
counted against the budget and the rate limits. An action is verified by its effect
(`Defrosting_State` 1 within 10 min, `Error` "No error" within 5 min) and never retried,
also not after a publish that raised (it may have reached the pump: `failed`, the budget
counts it once). An operator request not sent within `OPERATOR_EXPIRY_S` (2 min) of the
request is dropped as expired (`expired: ...`), also while the command link is down (the
control loop expires it then), so it never goes out after a broker outage.
The harness invariants (`pro_setting`) fail any pro topic, queue or publish while pro
mode is off.

## Safety envelope

`SafetyLimits` (max supply temperature per emitter, min setpoint, envelope band around a
conservative curve) is applied **inside** every controller's step as the last stage and
recorded as a term; harnesses assert it is never violated.

The envelope is the one the stateless fallback rule on HeishaMon enforces from the raw
`Outside_Temp`: `SafetyLimits.bounds(outside)` is the band the rule accepts, and
`SafetyLimits.fallback_setpoint(outside)` what it writes when the setpoint lies outside
it (the envelope curve at that temperature, within the band; `fallback_values` gives the
integers the rule's rounding may produce). Every decision with a fresh `Outside_Temp`
clamps with the same bounds at the same raw reading: a controlled one as its last
stage, a `hold` by clamping the repeated setpoint (the clamp is its `binding` and the
note says "safety bound envelope_max clamps the held 36 → 34 °C"; without a fresh
`Outside_Temp` the last setpoint is repeated as is). So a value of ovenbird's lies
outside the rule's band only when the outside temperature moved since it was decided,
or while `Outside_Temp` is stale. The service's command
adapter, when the owner declared the rule installed, recognises such a correction
(ovenbird's verified value outside the band at the current `Outside_Temp`, the pump now
reporting one of `fallback_values`) as the rule's, not a foreign writer: it journals an
`envelope_correction`, counts it and adopts the value; it raises `envelope_mismatch`
once when ovenbird's value already lay outside the band at the outside temperature it
was set at. Without the declaration every read-back difference stays a foreign
writer.
