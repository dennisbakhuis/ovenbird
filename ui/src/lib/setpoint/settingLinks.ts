/**
 * The setting that drives each term of the decision (by term name). Terms without a setting of
 * their own (override, other) are absent.
 */
export const TERM_FIELD: Readonly<Record<string, string>> = {
  curve: 'control_curve',
  room_feedback: 'control_feedback_enabled',
  plan: 'control_dayshift_use',
  boost: 'control_boost_default_k',
  start_ramp: 'control_ramp_enabled',
  cycling_floor: 'control_cycling_enabled',
  stove: 'control_stove_backoff_k',
  safety: 'control_min_setpoint_c',
  schedule: 'control_schedule_entries',
};

/**
 * The setting behind each limit that can bind (by binding name). Bindings the pump or a manual
 * override causes (defrost hold, hot-water hold, override) have no setting.
 */
export const BINDING_FIELD: Readonly<Record<string, string>> = {
  safety_min: 'control_min_setpoint_c',
  safety_max: 'control_max_supply_c',
  envelope_min: 'control_envelope_below_k',
  envelope_max: 'control_envelope_above_k',
  cycling_floor: 'control_cycling_enabled',
  start_ramp: 'control_ramp_enabled',
  dwell: 'control_dwell_s',
  deadband: 'control_deadband_k',
  rounding: 'control_rounding_hysteresis_k',
  room_authority: 'control_room_decay_start_s',
  room_feedback_limit: 'control_feedback_output_limit_k',
  plan_limit: 'control_plan_rule_max_k',
};

/**
 * The setting of a term, or null.
 */
export function termField(name: string): string | null {
  return Object.hasOwn(TERM_FIELD, name) ? (TERM_FIELD[name] ?? null) : null;
}

/**
 * The setting of a binding, or null.
 */
export function bindingField(name: string | null): string | null {
  return name !== null && Object.hasOwn(BINDING_FIELD, name) ? (BINDING_FIELD[name] ?? null) : null;
}

const LIMIT_BINDINGS = new Set(['safety_min', 'safety_max', 'envelope_min', 'envelope_max']);
const STAGE_BINDINGS = new Set(['rounding', 'deadband', 'dwell']);

/**
 * The setting of the safety clamp: the one behind the limit that binds, the minimum setpoint
 * when no limit binds, and null when another binding (a dead band, a wait time) is the one.
 */
export function limitField(binding: string | null): string | null {
  if (binding !== null && LIMIT_BINDINGS.has(binding)) return bindingField(binding);
  return binding === null ? termField('safety') : null;
}

/**
 * The setting of the rounding stage: only the stage bindings (rounding, dead band, wait time)
 * name one.
 */
export function stageField(binding: string | null): string | null {
  return binding !== null && STAGE_BINDINGS.has(binding) ? bindingField(binding) : null;
}
