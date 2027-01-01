export const fields = {
  'cfg.control_curve.label': 'Heating curve',
  'cfg.control_curve.help':
    'The water setpoint for each outside temperature. Between 2 and 6 points; the water temperature never rises when it gets warmer outside.',
  'cfg.control_outside_filter_s.label': 'Outside temperature smoothing',
  'cfg.control_outside_filter_s.help':
    'Time constant of the filter on the outside temperature. The pump reports whole degrees, so this smooths the jumps. Below 30 minutes is not recommended.',
  'cfg.control_room_signal.label': 'Room sensor',
  'cfg.control_room_signal.help':
    'The temperature sensor that tells the controller how warm the room is. Leave empty to run on the heating curve alone.',
  'cfg.control_room_profile.label': 'Sensor type',
  'cfg.control_room_profile.help':
    'Periodic sensors report on a fixed interval. On-change sensors only report when the value moves, so silence is normal.',
  'cfg.control_room_profile.opt.periodic': 'Periodic',
  'cfg.control_room_profile.opt.on_change': 'On change',
  'cfg.control_room_step_k.label': 'Sensor step size',
  'cfg.control_room_step_k.help':
    'The smallest change the sensor reports. Used to judge whether a held value is still believable.',
  'cfg.control_room_report_interval_s.label': 'Report interval',
  'cfg.control_room_report_interval_s.help':
    'How often a periodic sensor reports. A value older than a few intervals is treated as stale.',
  'cfg.control_room_alive_decay_start_s.label': 'Normal silence',
  'cfg.control_room_alive_decay_start_s.help':
    'How long this sensor is normally silent when the room is steady. Up to this time its value counts in full. Beyond it ovenbird gradually stops lowering the water temperature on this value, and the go-live checklist shows a warning.',
  'cfg.control_room_alive_decay_end_s.label': 'Silence that is not normal',
  'cfg.control_room_alive_decay_end_s.help':
    'From this silence on ovenbird no longer lowers the water temperature on this value and raises the warning that the room sensor is quiet. Raising the water temperature for a cold room always keeps working.',
  'cfg.control_room_silence_limit_s.label': 'Silence limit',
  'cfg.control_room_silence_limit_s.help':
    'How long an on-change sensor may stay silent before its value is no longer trusted.',
  'cfg.control_room_liveness_signals.label': 'Liveness signals',
  'cfg.control_room_liveness_signals.help':
    'Other signals from the same device (humidity, battery). While they keep arriving, a silent temperature is still trusted.',
  'cfg.control_room_crosscheck_signal.label': 'Cross-check sensor',
  'cfg.control_room_crosscheck_signal.help':
    'A second temperature that must roughly agree with the room sensor. If it does not, room correction is paused.',
  'cfg.control_room_fallback_enabled.label': 'Fall back to the pump thermostat',
  'cfg.control_room_fallback_enabled.help':
    "When the room sensor has given no trusted value for hours, use the heat pump's own room thermostat (the remote control's temperature) for room correction, as HeishaMoNR does. Only while the thermostat reports a plausible value that changes, and never to detect the wood stove or to switch the pump off. The room sensor takes over again as soon as it reports.",
  'cfg.control_room_fallback_after_s.label': 'Fall back after',
  'cfg.control_room_fallback_after_s.help':
    'How long the room sensor must have been silent or untrusted before the thermostat is used.',
  'cfg.control_room_fallback_min_c.label': 'Thermostat lowest plausible',
  'cfg.control_room_fallback_min_c.help':
    'A thermostat value below this is not used. A zone without a thermostat reports a fixed value such as −128.',
  'cfg.control_room_fallback_max_c.label': 'Thermostat highest plausible',
  'cfg.control_room_fallback_max_c.help': 'A thermostat value above this is not used.',
  'cfg.control_room_fallback_max_held_s.label': 'Thermostat may stay unchanged',
  'cfg.control_room_fallback_max_held_s.help':
    'A thermostat value that has not changed for longer than this is not used: it is probably a fixed default, not a measurement.',
  'cfg.control_comfort_c.label': 'Comfort target',
  'cfg.control_comfort_c.help': 'The room temperature the controller aims for.',
  'cfg.control_weather_compensation.label': 'Weather compensation',
  'cfg.control_weather_compensation.help':
    'On: the water temperature follows the heating curve, warmer when it is colder outside. Off: one fixed water temperature at any outside temperature. Room correction is a separate switch and works either way.',
  'cfg.control_fixed_water_c.label': 'Fixed water temperature',
  'cfg.control_fixed_water_c.help':
    'Water temperature while weather compensation is off. Room correction can still raise or lower it a little, and the safety band still lifts it when it is very cold outside.',
  'cfg.control_feedback_enabled.label': 'Room correction',
  'cfg.control_feedback_enabled.help':
    'When off, only the heating curve (or the fixed water temperature) is used: no proportional or integral correction from the room. Independent of weather compensation.',
  'cfg.control_feedback_kp.label': 'Proportional gain',
  'cfg.control_feedback_kp.help':
    'How many K the water setpoint changes per K of room error. Higher reacts faster but can overshoot.',
  'cfg.control_feedback_ti_s.label': 'Integral time',
  'cfg.control_feedback_ti_s.help':
    'How slowly the correction builds up to remove a lasting room error. 0 switches the integral part off.',
  'cfg.control_feedback_output_limit_k.label': 'Correction limit',
  'cfg.control_feedback_output_limit_k.help':
    'The most the room correction may take off the heating curve, in K, and also the most it may add unless an upward limit is set.',
  'cfg.control_feedback_upper_limit_k.label': 'Upward correction limit',
  'cfg.control_feedback_upper_limit_k.help':
    'The most the room correction may add to the heating curve when the room is too cold, in K (up to 15). Empty uses the correction limit. HeishaMoNR raises the water by up to about 15 K when a room is far too cold; above 5 K needs pro mode for pump settings (Settings → Pump protection) and you are asked to confirm. Pro mode cannot be switched off while this limit is above 5 K. The maximum supply temperature and the safety band still apply.',
  'cfg.control_feedback_integral_limit_k.label': 'Integral limit',
  'cfg.control_feedback_integral_limit_k.help':
    'The most the integral part may contribute, in K. It cannot exceed the correction limit.',
  'cfg.control_feedback_go_live_reset_after_s.label': 'Reset the integral after',
  'cfg.control_feedback_go_live_reset_after_s.help':
    'While ovenbird’s setpoint does not reach the pump (Shadow, paused, released, off, refused, a command hold, the daily write budget used up) the integral part holds: the room then follows another controller or the pump’s last value, not ovenbird. When ovenbird takes control again after Shadow or off, the integral always starts at 0. After a pause or a hold because someone else changed the setpoint, it starts at 0 only when that lasted at least this long; a shorter one keeps it. A refusal, a failed check of a command or a used-up budget never resets it. 0 turns off the reset after a long pause or hold, not the one after Shadow or off.',
  'cfg.control_feedback_trend_td_s.label': 'Room trend time',
  'cfg.control_feedback_trend_td_s.help':
    'Lets the room correction react to how fast the room is changing, not only to how far it is off. The room is cooling 0.1 K per hour and this is 4 h: the correction acts as if the room were 0.4 K colder (within the trend limit), so the floor gets heat before the room has dropped. A rising room lowers the water earlier in the same way. Only the measured room counts, so a schedule, plan, boost or away step does not trigger it. 0 switches the trend off.',
  'cfg.control_feedback_trend_fast_s.label': 'Room trend: fast filter',
  'cfg.control_feedback_trend_fast_s.help':
    'Smoothing time of the fast room average the trend is taken from. It must be shorter than the slow filter.',
  'cfg.control_feedback_trend_slow_s.label': 'Room trend: slow filter',
  'cfg.control_feedback_trend_slow_s.help':
    'Smoothing time of the slow room average. The trend is the difference between the two averages divided by the difference between their times.',
  'cfg.control_feedback_trend_limit_k.label': 'Room trend limit',
  'cfg.control_feedback_trend_limit_k.help':
    'The most the trend may add to or take off the room error, in K of room temperature (up to 1). The room correction multiplies it by the proportional gain.',
  'cfg.safety_room_floor_k.label': 'Room too cold margin',
  'cfg.safety_room_floor_k.help':
    'Raise a warning when the room stays this many K below the comfort target. Empty switches the monitor off.',
  'cfg.safety_room_floor_sustain_s.label': 'Room too cold duration',
  'cfg.safety_room_floor_sustain_s.help':
    'How long the room must stay too cold before the warning is raised.',
  'cfg.safety_defrost_low_flow.label': 'No flow during defrost',
  'cfg.safety_defrost_low_flow.help':
    'Some heat pumps stop their water pump while defrosting. For a pump model ovenbird knows from its service manual, it can tell when that is by design: the WH-MXC12J9E8 defrosts with hot gas below 27 °C return water and stops its water pump (deice mode 2). Automatic only logs that case and raises an alarm otherwise; Log only also only logs it for a pump model ovenbird does not know; Alarm always raises the warning. Logged means under Status → Alarms, without an active alarm or a notification. When the model says the pump should run, low flow is always an alarm.',
  'cfg.safety_defrost_low_flow.opt.auto':
    'Automatic (log only when the pump model does this by design)',
  'cfg.safety_defrost_low_flow.opt.alarm': 'Alarm',
  'cfg.safety_defrost_low_flow.opt.log': 'Log only (Status → Alarms)',
  'cfg.control_min_setpoint_c.label': 'Minimum water setpoint',
  'cfg.control_min_setpoint_c.help':
    'The controller never asks for water colder than this. Empty follows the emitter preset.',
  'cfg.control_max_supply_c.label': 'Maximum supply temperature',
  'cfg.control_max_supply_c.help':
    'The controller never asks for water hotter than this. It can only be lowered here; raising it needs the environment or options file.',
  'cfg.control_deadband_k.label': 'Dead band',
  'cfg.control_deadband_k.help':
    'The setpoint only changes when the calculated value differs by at least this much. Larger means fewer changes.',
  'cfg.control_dwell_s.label': 'Wait time between changes',
  'cfg.control_dwell_s.help':
    'Minimum time between two setpoint changes. It protects the daily write budget; below 10 minutes is not recommended.',
  'cfg.control_restart_memory_enabled.label': 'Bridge a restart with the last pump values',
  'cfg.control_restart_memory_enabled.help':
    'After ovenbird restarts, the heat pump’s values on the MQTT broker count as unconfirmed until HeishaMon sends them all again, which can take up to 5 minutes. With this on, values that have not changed since ovenbird’s last decision before the restart count as confirmed at their real age, so the controller can decide and record straight away. Nothing is sent to the pump until HeishaMon has confirmed the values itself. Off waits for HeishaMon as before; switching it off also stops a bridge that is running.',
  'cfg.control_ramp_enabled.label': 'Slow start',
  'cfg.control_ramp_enabled.help':
    'After the compressor starts, hold the water setpoint below the curve and release it slowly (soft start).',
  'cfg.control_ramp_hold_s.label': 'Slow start hold time',
  'cfg.control_ramp_hold_s.help': 'How long the setpoint stays low after a compressor start.',
  'cfg.control_ramp_max_below_curve_k.label': 'Slow start depth',
  'cfg.control_ramp_max_below_curve_k.help':
    'How far below the curve the setpoint may start, in K.',
  'cfg.control_ramp_release_k_per_h.label': 'Slow start release speed',
  'cfg.control_ramp_release_k_per_h.help':
    'How fast the setpoint climbs back to the curve, in K per hour.',
  'cfg.control_ramp_settle_s.label': 'Slow start settle time',
  'cfg.control_ramp_settle_s.help':
    'How long after a compressor start the setpoint stays untouched, in seconds. Right after a start the outlet still shows the cold loop and then jumps several degrees within a minute; lowering the setpoint to the cold reading makes the heat pump stop at once.',
  'cfg.control_ramp_restart.label': 'Wait until the compressor slows down',
  'cfg.control_ramp_restart.help':
    "When the hold time ends while the compressor still runs fast, start the hold again, as HeishaMoNR's soft start does. The water setpoint then stays just under the outlet until the compressor has settled.",
  'cfg.control_ramp_relaxed_hz.label': 'Settled below',
  'cfg.control_ramp_relaxed_hz.help':
    'The compressor counts as settled at or below this frequency (21 Hz for most units).',
  'cfg.control_ramp_tcap.label': 'T-CAP heat pump',
  'cfg.control_ramp_tcap.help':
    'A high-capacity T-CAP unit settles at a higher frequency when it is cold outside.',
  'cfg.control_ramp_tcap_hz.label': 'T-CAP settled below',
  'cfg.control_ramp_tcap_hz.help':
    'The settled frequency of a T-CAP unit below the T-CAP outside temperature (36 Hz).',
  'cfg.control_ramp_tcap_below_c.label': 'T-CAP below outside temperature',
  'cfg.control_ramp_tcap_below_c.help':
    'Below this outside temperature a T-CAP unit uses its own settled frequency.',
  'cfg.control_ramp_max_restarts.label': 'Most hold restarts',
  'cfg.control_ramp_max_restarts.help':
    'How often the hold may start again in one run before the setpoint is released anyway.',
  'cfg.control_cycling_enabled.label': 'Minimum run',
  'cfg.control_cycling_enabled.help':
    'Keeps the setpoint high enough early in a run so the pump does not stop and restart. Switching it off raises a warning.',
  'cfg.control_cycling_min_run_s.label': 'Minimum run window',
  'cfg.control_cycling_min_run_s.help': 'The minimum run time the protection tries to secure.',
  'cfg.control_cycling_floor_stop.label': 'Hold at the lowest frequency',
  'cfg.control_cycling_floor_stop.help':
    'At its lowest compressor frequency the pump cannot slow down, so the water runs warmer than the setpoint, and lowering the setpoint by one degree can make the pump stop itself. With this on, such a small step down is held; the setpoint still goes down when the calculated value is at least the stop distance lower, or when the room is above its target and still rising (needs the room trend). Shadow changes nothing and only records what it would have done.',
  'cfg.control_cycling_floor_stop.opt.off': 'Off',
  'cfg.control_cycling_floor_stop.opt.shadow': 'Shadow (record only)',
  'cfg.control_cycling_floor_stop.opt.on': 'On',
  'cfg.control_cycling_floor_stop_k.label': 'Stop distance at the lowest frequency',
  'cfg.control_cycling_floor_stop_k.help':
    'How far the calculated setpoint must lie below the current one before a step down that stops the compressor goes through anyway.',
  'cfg.control_cycling_raise.label': 'Raise late, release in steps',
  'cfg.control_cycling_raise.help':
    'How the minimum-run protection lifts the setpoint after a start or a defrost. Legacy lifts it as soon as the water runs more than 1.5 K above the setpoint, just where the pump would slow down by itself, so the compressor can stay fast for half an hour and then stop when the lift ends at once. Late lifts it only once the water runs more than the late margin above the setpoint, starts the protection once more the first time in a run the pump steps up to its cold-weather lowest frequency, and afterwards brings the setpoint down one degree at a time.',
  'cfg.control_cycling_raise.opt.legacy': 'Legacy',
  'cfg.control_cycling_raise.opt.late': 'Late',
  'cfg.control_cycling_late_raise_at_k.label': 'Late margin',
  'cfg.control_cycling_late_raise_at_k.help':
    'With the late raise, how far the water may run above the setpoint before the protection lifts it. The pump slows down from about 1.5 K and stops from 2 K.',
  'cfg.control_cycling_release_max_s.label': 'Stepped release, waiting for the water',
  'cfg.control_cycling_release_max_s.help':
    'With the late raise, how long after the minimum run each one-degree step waits until the water has come down with it. After that the steps go on without waiting, still one degree at a time. 0 ends the protection with the minimum run.',
  'cfg.control_cycling_floor_mild_hz.label': 'Lowest frequency, mild weather',
  'cfg.control_cycling_floor_mild_hz.help':
    'A compressor frequency at or below this counts as the pump’s lowest one in mild weather.',
  'cfg.control_cycling_floor_cold_hz.label': 'Lowest frequency, cold weather',
  'cfg.control_cycling_floor_cold_hz.help':
    'A compressor frequency at or below this counts as the pump’s lowest one in cold weather.',
  'cfg.control_cycling_floor_cold_at_c.label': 'Cold-weather minimum from',
  'cfg.control_cycling_floor_cold_at_c.help':
    'At or below this outside temperature (the pump’s own reading) the cold-weather lowest frequency applies.',
  'cfg.control_cycling_floor_mild_at_c.label': 'Mild-weather minimum from',
  'cfg.control_cycling_floor_mild_at_c.help':
    'At or above this outside temperature (the pump’s own reading) only the mild-weather lowest frequency applies; in between the previous one holds.',
  'cfg.control_pump_duty.label': 'Control pump duty',
  'cfg.control_pump_duty.help':
    "Let the controller set the maximum pump duty: higher while heating, lower when idle. Off by default: it replaces the pump's own setting, so enter values that suit your installation (ask your installer) before switching it on.",
  'cfg.control_pump_duty_heat.label': 'Duty while heating',
  'cfg.control_pump_duty_heat.help': 'Maximum pump duty while the compressor runs (64–254).',
  'cfg.control_pump_duty_idle.label': 'Duty when idle',
  'cfg.control_pump_duty_idle.help': 'Maximum pump duty while the compressor is off (64–254).',
  'cfg.control_pump_duty_idle_delay_s.label': 'Delay before idle duty',
  'cfg.control_pump_duty_idle_delay_s.help':
    'How long after the compressor stops before the idle duty is set.',
  'cfg.control_quiet_windows.label': 'Quiet mode windows',
  'cfg.control_quiet_windows.help':
    'Daily time windows in which the pump is switched to quiet mode at the chosen level. A window that ends before it starts runs past midnight.',
  'cfg.control_timezone.label': 'Time zone',
  'cfg.control_timezone.help': 'The time zone of the quiet windows, for example Europe/Amsterdam.',
  'cfg.control_emitter.label': 'Heating type',
  'cfg.control_emitter.help':
    'The kind of heat emitter. It sets the preset curve, safety envelope and tuning that every other setting starts from.',
  'cfg.control_emitter.opt.screed_floor': 'Floor heating in screed',
  'cfg.control_emitter.opt.mixed': 'Mixed (floor and low-temperature radiators)',
  'cfg.control_emitter.opt.radiators': 'Radiators',
  'cfg.weather_enabled.label': 'Weather forecast',
  'cfg.weather_enabled.help':
    'Fetch an outside temperature forecast for Insights → Weather. It is for your information and changes nothing in the control.',
  'cfg.weather_latitude.label': 'Latitude',
  'cfg.weather_latitude.help': 'Degrees north, rounded to 0.01°.',
  'cfg.weather_longitude.label': 'Longitude',
  'cfg.weather_longitude.help': 'Degrees east, rounded to 0.01°.',
  'cfg.weather_location_source.label': 'Location source',
  'cfg.weather_location_source.help': 'Where the forecast location comes from.',
  'cfg.weather_location_source.opt.ha_zone_home': 'Home Assistant home zone',
  'cfg.weather_location_source.opt.manual': 'Entered manually',
  'cfg.weather_location_source.opt.browser': 'This browser',
  'cfg.control_house_curve_mode.label': 'House curve',
  'cfg.control_house_curve_mode.help':
    'A water temperature worked out from what ovenbird learned about your house: its heat loss, free heat and floor. Off: not used. Advise: worked out and shown next to every decision, without any effect. On: it replaces the heating curve while approved figures are set, never more than the allowed distance from your curve.',
  'cfg.control_house_curve_mode.opt.off': 'Off',
  'cfg.control_house_curve_mode.opt.advise': 'Advise',
  'cfg.control_house_curve_mode.opt.on': 'On',
  'cfg.control_house_curve_h_w_per_k.label': 'Heat loss',
  'cfg.control_house_curve_h_w_per_k.help':
    'Heat the house loses per degree between the room target and outside. Set by approving a house-curve analysis.',
  'cfg.control_house_curve_g_w.label': 'Free heat',
  'cfg.control_house_curve_g_w.help':
    'Heat the house gets without the heating: people, appliances. Set by approving a house-curve analysis.',
  'cfg.control_house_curve_sun_w_per_wm2.label': 'Sun gain',
  'cfg.control_house_curve_sun_w_per_wm2.help':
    'Heat from the sun per W/m² of sunshine, like an effective window area. Only used with the sun switched on.',
  'cfg.control_house_curve_k_w_per_k.label': 'Floor output',
  'cfg.control_house_curve_k_w_per_k.help':
    'Heat the floor gives per degree of average water above the room. Set by approving a house-curve analysis.',
  'cfg.control_house_curve_flow_lpm.label': 'Analysis flow',
  'cfg.control_house_curve_flow_lpm.help':
    'The water flow of the analysis. Used until ovenbird has measured the flow during a run; after that the measured flow counts.',
  'cfg.control_house_curve_flow_min_lpm.label': 'Lowest flow used',
  'cfg.control_house_curve_flow_min_lpm.help':
    'A measured flow below this counts as this value when the floor output is worked out.',
  'cfg.control_house_curve_flow_max_lpm.label': 'Highest flow used',
  'cfg.control_house_curve_flow_max_lpm.help':
    'A measured flow above this counts as this value when the floor output is worked out.',
  'cfg.control_house_curve_c_full_k.label': 'Correction at full load',
  'cfg.control_house_curve_c_full_k.help':
    'Degrees added to the water when the house needs a lot of heat and the pump runs steadily.',
  'cfg.control_house_curve_c_cycle_k.label': 'Extra correction at low load',
  'cfg.control_house_curve_c_cycle_k.help':
    'Degrees added on top when the house needs little heat and the pump starts and stops; it fades out towards full load.',
  'cfg.control_house_curve_q_full_w.label': 'Full load from',
  'cfg.control_house_curve_q_full_w.help':
    'Heat demand from which the pump runs steadily and only the full-load correction applies.',
  'cfg.control_house_curve_candidate_id.label': 'Approved analysis',
  'cfg.control_house_curve_candidate_id.help':
    'Which house-curve analysis the figures came from. For information only.',
  'cfg.control_house_curve_max_deviation_k.label': 'Largest distance from the curve',
  'cfg.control_house_curve_max_deviation_k.help':
    'The house curve never asks more than this above or below your heating curve.',
  'cfg.control_house_curve_integral_limit_k.label': 'Room correction memory while on',
  'cfg.control_house_curve_integral_limit_k.help':
    'While the house curve sets the water, the slow part of the room correction stays within this many degrees. The house curve carries the rest.',
  'cfg.control_house_curve_target_rate_k_per_h.label': 'Target change speed',
  'cfg.control_house_curve_target_rate_k_per_h.help':
    'How fast a new room target reaches the house curve, in degrees per hour. The room correction reacts at once; the house curve follows gradually, as the floor does.',
  'cfg.control_house_curve_use_sun.label': 'Use the sun',
  'cfg.control_house_curve_use_sun.help':
    'Take the forecast sunshine off the heat loss. Locked until it has been evaluated.',
  'cfg.control_forecast_lead_enabled.label': 'Expected outside temperature',
  'cfg.control_forecast_lead_enabled.help':
    'Work out the outside temperature to expect over the next hours: the measured value blended with the forecast. While on, every decision records it with its source, and the house curve (when it is on or advising) uses it instead of the measured value. Off by default.',
  'cfg.control_forecast_lead_h.label': 'Look ahead',
  'cfg.control_forecast_lead_h.help':
    'How many hours of forecast are averaged, about the time the floor needs to answer (1 to 24 h, 6 h).',
  'cfg.control_forecast_lead_weight_now.label': 'Weight of the measured value',
  'cfg.control_forecast_lead_weight_now.help':
    'Share of the measured outside temperature in the blend; the rest is the forecast average. 0 uses the forecast only, 1 the measured value only (0.3).',
  'cfg.control_forecast_lead_max_disagreement_k.label': 'Largest forecast error now',
  'cfg.control_forecast_lead_max_disagreement_k.help':
    'When the forecast for this hour differs from the measured outside temperature by more than this, the measured value is used (0.5 to 10 K, 3 K).',
  'cfg.control_forecast_lead_max_age_s.label': 'Oldest usable forecast',
  'cfg.control_forecast_lead_max_age_s.help':
    'When the newest forecast is older than this, the measured outside temperature is used (1 to 48 h, 6 h).',
  'cfg.control_forecast_lead_bias_window_h.label': 'Forecast correction period',
  'cfg.control_forecast_lead_bias_window_h.help':
    'The forecast is shifted by its average difference from your outside thermometer over this many past hours, so a sensor that reads lower or higher than the forecast does not skew the blend. Needs at least half of these hours measured; 0 turns the correction off (0 to 24 h, 24 h).',
  'cfg.control_forecast_lead_max_bias_k.label': 'Largest forecast correction',
  'cfg.control_forecast_lead_max_bias_k.help':
    'When the forecast and your outside thermometer differ on average by more than this, the difference is no sensor offset but a fault in one of them: the measured value is used until they agree again (0.5 to 10 K, 3 K).',
  'cfg.control_cycling_stop_delta_k.label': 'Cycling model: stop delta',
  'cfg.control_cycling_stop_delta_k.help': 'Part of the model of the pump’s own stop rule.',
  'cfg.control_cycling_margin_k.label': 'Cycling model: margin',
  'cfg.control_cycling_margin_k.help': 'Safety margin added to the model of the pump’s stop rule.',
  'cfg.control_rounding_hysteresis_k.label': 'Rounding hysteresis',
  'cfg.control_rounding_hysteresis_k.help':
    'Hysteresis when rounding the setpoint to whole degrees.',
  'cfg.control_ramp_dwell_s.label': 'Slow start step time',
  'cfg.control_ramp_dwell_s.help': 'Time per step while the start ramp is released.',
  'cfg.control_interval_s.label': 'Decision interval',
  'cfg.control_interval_s.help': 'How often the controller makes a decision.',
  'cfg.control_envelope_curve.label': 'Safety envelope curve',
  'cfg.control_envelope_curve.help':
    'The preset curve the safety envelope is anchored to. A curve you edit must stay within the envelope around it.',
  'cfg.command_pump_duty_min.label': 'Lowest pump duty allowed',
  'cfg.command_pump_duty_min.help': 'Hard lower limit for commanded pump duty.',
  'cfg.command_pump_duty_max.label': 'Highest pump duty allowed',
  'cfg.command_pump_duty_max.help': 'Hard upper limit for commanded pump duty.',
  'cfg.pump_pro_enabled.label': 'Pro mode for pump settings',
  'cfg.pump_pro_enabled.help':
    'Allows changing quiet mode priority, powerful mode, holiday mode and the backup heater settings on the pump, and the one-time actions force defrost and error reset. Off by default.',
  'cfg.hot_water.label': 'Hot water',
  'cfg.hot_water.help':
    'Whether the app shows hot water, the pump heating a tank. Automatic follows what the pump reports. Hidden, a hot-water run still shows, as “Pump busy elsewhere”. It changes nothing in how ovenbird controls the pump.',
  'cfg.hot_water.opt.auto': 'Automatic (as the pump reports)',
  'cfg.hot_water.opt.on': 'Show',
  'cfg.hot_water.opt.off': 'Hide',
  'cfg.history_retention_days.label': 'History retention',
  'cfg.history_retention_days.help': 'How many days of history are kept.',
  'cfg.admin_password.label': 'Admin password',
  'cfg.admin_password.help':
    'The password of the admin login. Only whether it is set is shown, never the password itself. Use at least 12 characters.',
  'cfg.admin_username.label': 'Admin user name',
  'cfg.admin_username.help':
    'The user name of the admin login (HTTP Basic). The password goes with it.',
  'cfg.allow_commands.label': 'Send commands to the pump',
  'cfg.allow_commands.help':
    'One of the four conditions for sending anything to the pump. While this is off, ovenbird only computes and records its decisions. It can never be switched on from here, the UI or the API.',
  'cfg.clock_speed.label': 'Simulation clock speed',
  'cfg.clock_speed.help':
    'How many times faster than real time the simulated clock runs. Only used while the simulation is on.',
  'cfg.clock_start.label': 'Simulation clock start',
  'cfg.clock_start.help':
    'The date and time at which the simulated clock starts. Only used while the simulation is on.',
  'cfg.command_brokers.label': 'Command brokers',
  'cfg.command_brokers.help':
    'The MQTT brokers ovenbird may send commands to. A broker that is not listed here is never written to. Empty means none.',
  'cfg.command_daily_budget.label': 'Daily write budget',
  'cfg.command_escalation_factor.label': 'Retry escalation factor',
  'cfg.command_escalation_hours.label': 'Retry escalation window',
  'cfg.command_hold_s.label': 'Hold after a foreign write',
  'cfg.command_latch_after.label': 'Latch after failures',
  'cfg.command_max_retries.label': 'Maximum retries',
  'cfg.command_min_spacing_s.label': 'Minimum time between commands',
  'cfg.command_setpoint_register.label': 'Setpoint register',
  'cfg.command_verify_timeout_s.label': 'Verification timeout',
  'cfg.config_seed.label': 'Configuration seed file',
  'cfg.config_seed.help':
    'A settings file read once, on the very first start, to give the first version of the settings. After that it is ignored.',
  'cfg.control_cycling_decrease_headroom_k.label': 'Cycling model: decrease headroom',
  'cfg.control_cycling_max_raise_k.label': 'Cycling model: largest raise',
  'cfg.control_envelope_above_k.label': 'Safety envelope above the curve',
  'cfg.control_envelope_below_k.label': 'Safety envelope below the curve',
  'cfg.control_feedback_max_integration_step_s.label': 'Longest integration step',
  'cfg.control_mode.label': 'Control mode ceiling',
  'cfg.control_mode.help':
    'The highest control mode this installation allows: shadow (compute only) or auto. The UI and the API can switch down from it and back, never above it.',
  'cfg.control_ramp_below_outlet_k.label': 'Slow start: below outlet',
  'cfg.control_room_crosscheck_sustain_s.label': 'Cross-check duration',
  'cfg.control_room_crosscheck_tau_s.label': 'Cross-check smoothing',
  'cfg.control_room_crosscheck_threshold_k.label': 'Cross-check threshold',
  'cfg.control_room_decay_start_s.label': 'Room trust fades from',
  'cfg.control_state_max_age_s.label': 'Oldest controller state to restore',
  'cfg.data_dir.label': 'Data folder',
  'cfg.trusted_proxies.label': 'Trusted proxies',
  'cfg.trusted_proxies.help':
    'The addresses of your reverse proxy. Only for requests from these addresses the client address is read from X-Forwarded-For; without it the header is ignored. Needed for the login lockout and for auth off behind a proxy.',
  'cfg.auth.label': 'Login',
  'cfg.auth.help':
    'on asks for a login (the default). off switches every login off for a network that only you use; anyone who can reach the page can then control the pump. Never port-forward an installation with the login off.',
  'cfg.envelope_rule_installed.label': 'Safety band rule installed',
  'cfg.envelope_rule_installed.help':
    'Whether you declared that the safety band rule is installed on the pump side (HeishaMon or Node-RED). It only feeds the go-live checklist; it does not install anything.',
  'cfg.data_dir.help':
    'The folder where ovenbird keeps its database, history and journals. Back this folder up.',
  'cfg.ha_entities.label': 'Home Assistant entities',
  'cfg.ha_token.label': 'Home Assistant token',
  'cfg.ha_url.label': 'Home Assistant address',
  'cfg.ha_url.help':
    'Where ovenbird reads Home Assistant: http://<host>:8123 on your network or your https address. Set it in the Home Assistant section.',
  'cfg.ha_token.help':
    'Long-lived access token for reading Home Assistant. It is stored but never shown again.',
  'cfg.heishamon_base.label': 'HeishaMon topic base',
  'cfg.history_15m_days.label': 'Keep 15-minute history',
  'cfg.history_15m_days.help':
    'How long the 15-minute averages stay. They feed the long-range charts. 0 keeps them forever.',
  'cfg.history_1h_days.label': 'Keep hourly history',
  'cfg.history_1h_days.help':
    'How long the hourly averages stay. They are small; 0 keeps them forever.',
  'cfg.history_1m_days.label': 'Keep 1-minute history',
  'cfg.history_1m_days.help':
    'How long the 1-minute averages stay. They are the largest part of the database.',
  'cfg.history_archive_enabled.label': 'Yearly archive',
  'cfg.history_archive_enabled.help':
    'Freeze every finished month into a zip in the data directory, kept however short the history is kept. Download or delete months on Advanced → Data.',
  'cfg.history_decision_days.label': 'Keep decisions',
  'cfg.history_decision_days.help': 'How long decisions, commands, alarms and forecasts stay.',
  'cfg.history_min_free_mb.label': 'Minimum free disk space',
  'cfg.history_queue_size.label': 'History write queue',
  'cfg.history_raw_days.label': 'Keep raw history',
  'cfg.history_raw_days.help':
    'How long every raw sample stays, as it arrived. Older data stays as averages.',
  'cfg.history_snapshot_hours.label': 'History snapshot interval',
  'cfg.http_allowed_origins.label': 'Allowed web origins',
  'cfg.http_allowed_origins.help':
    'The web addresses (origins) from which a browser may use ovenbird, for example the public address behind a reverse proxy. Requests from other origins are refused.',
  'cfg.http_host.label': 'Web server address',
  'cfg.http_host.help':
    'The network address the web server listens on. 0.0.0.0 means every network interface; 127.0.0.1 only this machine.',
  'cfg.http_port.label': 'Web server port',
  'cfg.http_port.help': 'The port the web server listens on.',
  'cfg.ingress.label': 'Home Assistant ingress',
  'cfg.ingress.help':
    'Whether ovenbird runs behind the Home Assistant ingress (the app panel). Requests through the ingress count as admin.',
  'cfg.log_level.label': 'Log level',
  'cfg.log_level.help':
    'How much the service writes to its log: DEBUG is the most, ERROR the least. INFO suits normal use.',
  'cfg.mqtt_ca_file.label': 'MQTT CA certificate',
  'cfg.mqtt_client_id.label': 'MQTT client id',
  'cfg.mqtt_host.label': 'MQTT broker',
  'cfg.mqtt_inputs.label': 'Extra MQTT inputs',
  'cfg.mqtt_password.label': 'MQTT password',
  'cfg.mqtt_port.label': 'MQTT port',
  'cfg.mqtt_tls.label': 'MQTT over TLS',
  'cfg.mqtt_username.label': 'MQTT user name',
  'cfg.operate_token.label': 'Operate token',
  'cfg.operate_token.help':
    'The token of the fixed operate role, for scripts that may switch modes and send actions. Only whether it is set is shown. API keys made under Access are the better way.',
  'cfg.read_token.label': 'Read-only token',
  'cfg.read_token.help':
    'The token of the fixed read-only role, for scripts that only look. Only whether it is set is shown. API keys made under Access are the better way.',
  'cfg.safety_defrost_max_s.label': 'Longest defrost',
  'cfg.safety_flow_sustain_s.label': 'Low flow duration',
  'cfg.safety_interval_s.label': 'Safety check interval',
  'cfg.safety_min_flow_lpm.label': 'Minimum flow',
  'cfg.safety_outlet_margin_k.label': 'Outlet margin',
  'cfg.safety_outlet_sustain_s.label': 'Outlet too hot duration',
  'cfg.simulation.label': 'Simulation',
  'cfg.simulation.help':
    'Runs against a simulated clock and weather for development and tests. Never use it on a real installation; it only accepts a local or development broker.',
  'cfg.ui_dir.label': 'Web UI folder',
  'cfg.ui_dir.help':
    'The folder that holds the built web interface the service serves. Empty means the one that came with the install.',
  'cfg.weather_sim_file.label': 'Simulated weather file',
  'cfg.weather_sim_file.help':
    'The file with the simulated weather the simulation replays. Only used while the simulation is on.',
  'cfg.control_stove_enabled.label': 'Wood-stove mode',
  'cfg.control_stove_enabled.help':
    'When a wood stove heats the room with the sensor, ovenbird backs the heating off instead of letting the room correction cool the whole house.',
  'cfg.control_stove_auto.label': 'Detect the stove automatically',
  'cfg.control_stove_auto.help':
    'Start wood-stove mode by itself when the room gets clearly warmer than the comfort temperature. Off: only by hand (Stove on… on Home).',
  'cfg.control_stove_enter_above_k.label': 'Start above comfort',
  'cfg.control_stove_enter_above_k.help':
    'Wood-stove mode starts when the room is this much above the comfort temperature, in K.',
  'cfg.control_stove_exit_hysteresis_k.label': 'Stop this much lower',
  'cfg.control_stove_exit_hysteresis_k.help':
    'It ends once the room is this much below the start threshold, in K, so it does not switch on and off.',
  'cfg.control_stove_rise_enabled.label': 'Also start on a fast rise',
  'cfg.control_stove_rise_enabled.help':
    'Start early when the room warms quickly while it is already above the comfort temperature.',
  'cfg.control_stove_rise_k.label': 'Fast rise',
  'cfg.control_stove_rise_k.help':
    'How much the room must rise within the window to count as a fast rise, in K.',
  'cfg.control_stove_rise_window_s.label': 'Fast-rise window',
  'cfg.control_stove_rise_window_s.help': 'The time in which that rise must happen.',
  'cfg.control_stove_backoff_k.label': 'Back-off',
  'cfg.control_stove_backoff_k.help':
    'How far the heating curve is lowered while the stove burns, in K. The pump keeps running, so the rest of the house is still heated; a reference room makes sure it stays warm.',
  'cfg.control_stove_to_minimum.label': 'Back off to the minimum',
  'cfg.control_stove_to_minimum.help':
    'Lower the water temperature all the way to the safety minimum instead of by the back-off.',
  'cfg.control_stove_min_active_s.label': 'Shortest episode',
  'cfg.control_stove_min_active_s.help':
    'Wood-stove mode stays on at least this long once it started automatically.',
  'cfg.control_stove_max_active_s.label': 'Longest episode',
  'cfg.control_stove_max_active_s.help':
    'It ends after this long at the latest, also when the room is still warm.',
  'cfg.control_stove_reentry_hold_s.label': 'Wait after an untrusted room value',
  'cfg.control_stove_reentry_hold_s.help':
    'After the room value lost trust, it must be trusted this long again before the stove can be detected.',
  'cfg.control_stove_reference_signal.label': 'Reference room',
  'cfg.control_stove_reference_signal.help':
    'Optional: a sensor in another room, such as the hall. When it gets too cold there, the back-off shrinks.',
  'cfg.control_stove_reference_floor_c.label': 'Reference room at least',
  'cfg.control_stove_reference_floor_c.help':
    'Below this temperature in the reference room the back-off starts to shrink.',
  'cfg.control_stove_reference_band_k.label': 'Reference band',
  'cfg.control_stove_reference_band_k.help':
    'Over this many K below the floor the back-off shrinks to zero.',
  'cfg.house_basics_enabled.label': 'Collect the heat-loss estimate',
  'cfg.house_basics_enabled.help':
    'Let ovenbird collect the data for the heat-loss estimate on Insights → House. It changes nothing in the control.',
  'cfg.house_floor_area_m2.label': 'Heated floor area',
  'cfg.house_floor_area_m2.help':
    'The heated floor area of the house in m², a starting point for the heat-loss estimate on Insights → House. Leave it empty if you do not know it.',
  'cfg.house_volume_m3.label': 'Heated volume',
  'cfg.house_volume_m3.help':
    'The heated volume of the house in m³, roughly the floor area times the room height. A starting point for the heat-loss estimate.',
  'cfg.house_build_period.label': 'Build period',
  'cfg.house_build_period.help':
    'When the house was built. Older houses usually lose more heat; it is a starting point for the heat-loss estimate. Leave it unset if you are not sure.',
  'cfg.house_build_period.opt.before_1945': 'Before 1945',
  'cfg.house_build_period.opt.1945_1974': '1945–1974',
  'cfg.house_build_period.opt.1975_1991': '1975–1991',
  'cfg.house_build_period.opt.1992_2005': '1992–2005',
  'cfg.house_build_period.opt.2006_2014': '2006–2014',
  'cfg.house_build_period.opt.2015_later': '2015 or later',
  'cfg.house_window_area_m2.label': 'Window area',
  'cfg.house_window_area_m2.help':
    'The total glass area in m². It tells roughly how much sun can come in.',
  'cfg.house_window_orientation.label': 'Main window orientation',
  'cfg.house_window_orientation.help':
    'The side most of the glass faces. Choose Mixed when it is spread over several sides.',
  'cfg.house_window_orientation.opt.north': 'North',
  'cfg.house_window_orientation.opt.east': 'East',
  'cfg.house_window_orientation.opt.south': 'South',
  'cfg.house_window_orientation.opt.west': 'West',
  'cfg.house_window_orientation.opt.mixed': 'Mixed',
  'cfg.insight_hdd_base_c.label': 'Degree day base temperature',
  'cfg.insight_hdd_base_c.help':
    'Outside mean below this temperature counts as heating need in the degree days on Insights → Energy (default 18 °C). A change applies to the whole history.',
  'cfg.insight_hdd_weighted.label': 'Weighted degree days (Dutch)',
  'cfg.insight_hdd_weighted.help':
    'Weigh each day’s degree days by season: 0.8 from April to September, 1.0 in March and October, 1.1 from November to February.',
  'cfg.house_occupants.label': 'Occupants',
  'cfg.house_occupants.help':
    'How many people live in the house. People give off heat, which is a starting point for the heat-loss estimate.',
  'cfg.mqtt_host.help':
    'Host name or IP address of the MQTT broker HeishaMon publishes to, such as 192.0.2.20 or mosquitto.',
  'cfg.mqtt_port.help': "The broker's port: usually 1883, or 8883 with TLS.",
  'cfg.mqtt_username.help':
    'User name for the broker. Leave it empty when the broker admits anonymous clients.',
  'cfg.mqtt_password.help': 'Password for the broker. It is stored but never shown again.',
  'cfg.mqtt_tls.help': "Connect encrypted (TLS). The broker's certificate is checked.",
  'cfg.mqtt_ca_file.help':
    "Path on the ovenbird server to a CA certificate, for a broker with its own certificate authority. Empty uses the system's trusted certificates.",
  'cfg.mqtt_client_id.help':
    'The name ovenbird connects with. Empty picks one; set it when the broker only admits known clients.',
  'cfg.heishamon_base.help':
    'The base topic HeishaMon publishes under (its MQTT topic base), usually panasonic_heat_pump.',
  'cfg.mqtt_inputs.help':
    'Extra MQTT topics ovenbird reads as sensors, such as a thermometer that publishes to MQTT. They appear in the sensor lists next to the Home Assistant sensors.',
  'cfg.control_outside_signal.label': 'Outside sensor for the curve',
  'cfg.control_outside_signal.help':
    "Optional: an outside thermometer (a Home Assistant sensor or an MQTT input, in °C) for the heating curve instead of the pump's own sensor. The safety envelope keeps using the pump's sensor. Without a fresh, plausible value the curve falls back to the pump's sensor.",
  'cfg.control_outside_max_age_s.label': 'Outside sensor counts as fresh for',
  'cfg.control_outside_max_age_s.help':
    "How old the chosen outside sensor's value may be. When it is older, the curve uses the pump's sensor until the chosen one reports again.",
  'cfg.control_outside_plausible_min_c.label': 'Outside sensor plausible from',
  'cfg.control_outside_plausible_min_c.help':
    "The lowest outside temperature the chosen sensor may report. A colder value counts as a fault: the curve uses the pump's sensor until the chosen one reads a plausible value again.",
  'cfg.control_outside_plausible_max_c.label': 'Outside sensor plausible up to',
  'cfg.control_outside_plausible_max_c.help':
    "The highest outside temperature the chosen sensor may report. A warmer value counts as a fault: the curve uses the pump's sensor until the chosen one reads a plausible value again.",
  'cfg.control_outside_max_deviation_k.label': 'Outside sensor may differ from the pump by',
  'cfg.control_outside_max_deviation_k.help':
    "How far the chosen sensor may be from the pump's own outside sensor. Further apart, one of the two is wrong and the curve uses the pump's sensor until they agree again.",
  'cfg.grid_import_energy_signals.label': 'Grid import counters',
  'cfg.grid_import_energy_signals.help':
    'Meter counters (Wh or kWh) of the energy the house draws from the grid. Choose both tariffs (1 and 2) when your meter has them; they are added up.',
  'cfg.grid_export_energy_signals.label': 'Grid export counters',
  'cfg.grid_export_energy_signals.help':
    'Meter counters (Wh or kWh) of the energy the house feeds back into the grid. Choose both tariffs when your meter has them.',
  'cfg.grid_import_power_signal.label': 'Grid import power',
  'cfg.grid_import_power_signal.help':
    'Momentary power (W or kW) drawn from the grid. Choose it together with the export power, or use one net power below.',
  'cfg.grid_export_power_signal.label': 'Grid export power',
  'cfg.grid_export_power_signal.help':
    'Momentary power (W or kW) fed into the grid. Choose it together with the import power.',
  'cfg.grid_net_power_signal.label': 'Grid net power',
  'cfg.grid_net_power_signal.help':
    'One signed grid power (W or kW) instead of the import and export pair. Say below which direction a positive value means.',
  'cfg.grid_net_positive.label': 'Positive net power means',
  'cfg.grid_net_positive.help':
    'Most meters count power drawn from the grid as positive. Choose Export when yours is the other way round.',
  'cfg.grid_net_positive.opt.import': 'Import (drawing from the grid)',
  'cfg.grid_net_positive.opt.export': 'Export (feeding the grid)',
  'cfg.pv_power_signal.label': 'Solar power',
  'cfg.pv_power_signal.help': 'Momentary power (W or kW) of the solar panels.',
  'cfg.pv_energy_signal.label': 'Solar energy counter',
  'cfg.pv_energy_signal.help': 'Counter (Wh or kWh) of the energy the solar panels produced.',
  'cfg.control_stove_power_off.label': 'Switch the pump off during a wood-stove episode',
  'cfg.control_stove_power_off.help':
    'While the stove warms the room to the switch-off value or higher, ovenbird switches the pump off and on again below the switch-on value. Off by default. The pump keeps its own frost protection while it has power.',
  'cfg.control_stove_power_mode.label': 'Thresholds are',
  'cfg.control_stove_power_mode.help':
    'Absolute: fixed room temperatures. Relative: a margin above the room target in effect (comfort plus a boost or away), so the thresholds move along with it.',
  'cfg.control_stove_power_mode.opt.absolute': 'Absolute (°C)',
  'cfg.control_stove_power_mode.opt.relative': 'Relative to the room target (K)',
  'cfg.control_stove_power_off_c.label': 'Switch off at or above',
  'cfg.control_stove_power_off_c.help':
    'The pump is switched off while the room is above this temperature.',
  'cfg.control_stove_power_on_c.label': 'Switch on again below',
  'cfg.control_stove_power_on_c.help':
    'The pump is switched on again when the room is below this temperature. Keep it below the switch-off value.',
  'cfg.control_stove_power_off_k.label': 'Switch off above target by',
  'cfg.control_stove_power_off_k.help':
    'The pump is switched off when the room is this many K above the room target in effect.',
  'cfg.control_stove_power_on_k.label': 'Switch on again above target by',
  'cfg.control_stove_power_on_k.help':
    'The pump is switched on again when the room is less than this many K above the room target. Keep it below the switch-off margin.',
  'cfg.control_stove_power_min_off_s.label': 'Shortest time off',
  'cfg.control_stove_power_min_off_s.help':
    'Once switched off, the pump stays off at least this long. Also used for the summer switch.',
  'cfg.control_stove_power_min_on_s.label': 'Shortest time on',
  'cfg.control_stove_power_min_on_s.help':
    'Once switched on, the pump stays on at least this long before ovenbird may switch it off again. Also used for the summer switch.',
  'cfg.control_summer_power_off.label': 'Switch the pump off in summer',
  'cfg.control_summer_power_off.help':
    'While the summer switch is on, ovenbird switches the pump off and on again when it ends. Uses the shortest times of the wood-stove block. The pump keeps its own frost protection while it has power.',
  'cfg.command_daily_budget.help':
    'The most commands ovenbird may send to the pump per day (UTC). When the budget is used up, ovenbird raises an alarm and stops sending until the next day.',
  'cfg.command_escalation_factor.help':
    'The second hold within the escalation window lasts this many times the normal hold. Repeated trouble makes ovenbird wait longer.',
  'cfg.command_escalation_hours.help':
    'The time window, in hours, in which repeated holds count together and get longer.',
  'cfg.command_hold_s.help':
    'How long ovenbird stays quiet, in seconds, after a command failed verification or someone else changed the pump setting.',
  'cfg.command_latch_after.help':
    'After this many incidents within the escalation window the hold stays on until an administrator releases it.',
  'cfg.command_max_retries.help':
    'How many times a command is sent again when the pump does not confirm it, before it counts as failed and a hold starts.',
  'cfg.command_min_spacing_s.help':
    'The shortest time, in seconds, between two commands to the pump. It keeps the pump from being flooded.',
  'cfg.command_setpoint_register.help':
    'The HeishaMon command that carries the water temperature ovenbird sets. Change it only if your pump needs another register.',
  'cfg.command_verify_timeout_s.help':
    'How long, in seconds, ovenbird waits for the pump to report a command back before it tries again.',
  'cfg.control_cycling_decrease_headroom_k.help':
    'Extra distance in K to the stop limit that a lowering must keep, so small outlet jitter cannot flip the setpoint up and down.',
  'cfg.control_envelope_above_k.help':
    'How far in K the water setpoint may sit above the heating curve before the safety envelope stops it.',
  'cfg.control_envelope_below_k.help':
    'How far in K the water setpoint may sit below the heating curve before the safety envelope stops it.',
  'cfg.control_feedback_max_integration_step_s.help':
    'The longest time step in seconds the room correction adds up in one go, so a gap in the readings cannot cause a jump.',
  'cfg.control_ramp_below_outlet_k.help':
    'How far in K below the current outlet temperature the slow start holds the setpoint, so the compressor stays near its lowest speed.',
  'cfg.control_room_crosscheck_sustain_s.help':
    'How long, in seconds, the two room signals must disagree before the room value is called implausible and room correction stops.',
  'cfg.control_room_crosscheck_tau_s.help':
    "Smoothing time in seconds of the offset ovenbird learns between the room sensor and the pump's own room value.",
  'cfg.control_room_crosscheck_threshold_k.help':
    "How many K the room sensor and the pump's room value may differ, after the learned offset, before it counts as a disagreement.",
  'cfg.control_room_decay_start_s.help':
    'Time in seconds a room value may stay unchanged before its say in cooling decisions starts to fade out.',
  'cfg.control_state_max_age_s.help':
    'A saved controller state older than this many seconds is not restored after a restart; the controller starts fresh.',
  'cfg.ha_entities.help':
    'Extra Home Assistant entities to read, next to the ones your settings already use. Set in the environment, as a comma-separated list.',
  'cfg.history_min_free_mb.help':
    'History writing pauses while the data disk has less than this many MB free, so the disk never runs full.',
  'cfg.history_queue_size.help':
    'How many samples wait to be written to history. When the queue is full the oldest samples are dropped; alarms and decisions are never dropped.',
  'cfg.history_snapshot_hours.help':
    'How often, in hours, ovenbird writes a consistent copy of the history database for backups. Empty means no copy.',
  'cfg.safety_defrost_max_s.help':
    'A defrost that lasts longer than this many seconds raises a warning.',
  'cfg.safety_flow_sustain_s.help':
    'How long, in seconds, the flow must stay below the minimum while the compressor runs before a critical alarm is raised.',
  'cfg.safety_interval_s.help': 'How often, in seconds, the safety monitor checks the pump.',
  'cfg.safety_min_flow_lpm.help':
    'The lowest water flow in litres per minute that is fine while the compressor runs. Lower for long enough raises a critical alarm.',
  'cfg.safety_outlet_margin_k.help':
    'How many K the outlet temperature may exceed the highest allowed supply temperature before the outlet-too-hot alarm starts counting.',
  'cfg.safety_outlet_sustain_s.help':
    'How long, in seconds, the outlet must stay too hot before a critical alarm is raised.',
};
