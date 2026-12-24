import { buildHash } from '$lib/core/location';
import type { SectionId } from '$lib/core/schema';
import type { ConfigSchema, FeatureId } from '$lib/core/types';

/**
 * The settings section of each schema group. The backend's groups stay as they are; the UI
 * arranges them into the eleven sections here.
 */
export const GROUP_SECTION: Readonly<Record<string, SectionId>> = {
  manual: 'comfort',
  schedule: 'comfort',
  summer: 'comfort',
  quiet: 'quiet',
  stove: 'stove',
  notify: 'alerts',
  monitors: 'alerts',
  house: 'house',
  weather: 'house',
  pump: 'house',
  emitter: 'heating',
  curve: 'heating',
  house_curve: 'heating',
  feedback: 'heating',
  dayshift: 'heating',
  house_curve: 'heating',
  room: 'sensors',
  grid: 'sensors',
  limits: 'protection',
  behaviour: 'protection',
  ramp: 'protection',
  cycling: 'protection',
  pump_duty: 'protection',
  pump_pro: 'protection',
  ha: 'connections',
  mqtt: 'connections',
  history: 'data',
};

/** Fields that live in another section than their schema group's. */
const FIELD_SECTION: Readonly<Record<string, SectionId>> = {
  control_comfort_c: 'comfort',
  mqtt_inputs: 'sensors',
};

/** The section whose header carries each feature's switch. */
export const FEATURE_SECTION: Readonly<Record<FeatureId, SectionId>> = {
  weather_compensation: 'heating',
  room_feedback: 'heating',
  slow_start: 'protection',
  minimum_run: 'protection',
  pump_duty: 'protection',
  quiet: 'quiet',
  stove: 'stove',
  dayshift: 'heating',
  summer: 'comfort',
  away: 'comfort',
  boost: 'comfort',
  starts_alarm: 'alerts',
  house_basics: 'house',
};

/**
 * Where the file-only (expert) options are listed read-only, by name prefix (first match wins):
 * the section in which the option acts. Anything else is listed under Data & backup.
 */
const FIXED_SECTION: readonly (readonly [string, SectionId])[] = [
  ['control_envelope_', 'heating'],
  ['envelope_rule_installed', 'heating'],
  ['control_feedback_', 'heating'],
  ['control_house_curve_', 'heating'],
  ['control_room_', 'sensors'],
  ['ha_entities', 'sensors'],
  ['control_ramp_', 'protection'],
  ['control_cycling_', 'protection'],
  ['control_rounding_', 'protection'],
  ['control_interval_s', 'protection'],
  ['control_state_max_age_s', 'protection'],
  ['control_mode', 'protection'],
  ['allow_commands', 'protection'],
  ['command_', 'protection'],
  ['safety_', 'protection'],
  ['notify_', 'alerts'],
  ['weather_sim_file', 'data'],
  ['weather_', 'house'],
  ['http_', 'connections'],
  ['trusted_proxies', 'connections'],
  ['auth', 'connections'],
  ['admin_', 'connections'],
  ['operate_token', 'connections'],
  ['read_token', 'connections'],
  ['ingress', 'connections'],
];

/**
 * The environment and installation options: always listed read-only in their section, with
 * the variable that sets them. Every other fixed option is a tuning internal (expert view).
 */
const INSTALLATION_FIELDS: ReadonlySet<string> = new Set([
  'allow_commands',
  'command_brokers',
  'simulation',
  'operate_token',
  'read_token',
  'auth',
  'admin_username',
  'admin_password',
  'http_host',
  'http_port',
  'http_allowed_origins',
  'trusted_proxies',
  'ingress',
  'log_level',
  'data_dir',
  'ui_dir',
  'config_seed',
  'envelope_rule_installed',
  'control_mode',
  'clock_speed',
  'clock_start',
  'weather_sim_file',
]);

/** The installation options that only mean something while the simulation is on. */
const SIMULATION_FIELDS: ReadonlySet<string> = new Set([
  'clock_speed',
  'clock_start',
  'weather_sim_file',
]);

/** Fields the schema calls basic that the UI still puts in a section's "more" fold. */
export const UI_ADVANCED: ReadonlySet<string> = new Set(['control_timezone']);

/**
 * Whether a schema field is shown read-only (expert tier or read-only), as opposed to edited.
 */
export function isFixed(schema: ConfigSchema, id: string): boolean {
  const def = schema.fields[id];
  return def !== undefined && (def.tier === 'expert' || def.read_only);
}

/**
 * The section a field is edited in, or for a fixed field the section where it is listed
 * read-only; undefined for an unknown field.
 */
export function sectionOfField(schema: ConfigSchema, id: string): SectionId | undefined {
  const def = schema.fields[id];
  if (!def) return undefined;
  if (isFixed(schema, id))
    return FIXED_SECTION.find(([prefix]) => id.startsWith(prefix))?.[1] ?? 'data';
  if (Object.hasOwn(FIELD_SECTION, id)) return FIELD_SECTION[id];
  return Object.hasOwn(GROUP_SECTION, def.group) ? GROUP_SECTION[def.group] : undefined;
}

/**
 * The editable fields of a section, in schema order.
 */
export function sectionFields(schema: ConfigSchema, section: SectionId): string[] {
  return schema.groups
    .flatMap((group) => group.fields)
    .filter((id) => !isFixed(schema, id) && sectionOfField(schema, id) === section);
}

/**
 * The fixed (expert, read-only) fields listed in a section, in schema order.
 */
export function fixedFields(schema: ConfigSchema, section: SectionId): string[] {
  return schema.groups
    .flatMap((group) => group.fields)
    .filter((id) => isFixed(schema, id) && sectionOfField(schema, id) === section);
}

/**
 * Whether a fixed option is shown without expert view: an environment or installation option
 * (the simulation clock and weather file only while the simulation is on).
 */
export function isInstallationField(id: string, simulation: boolean): boolean {
  return INSTALLATION_FIELDS.has(id) && (simulation || !SIMULATION_FIELDS.has(id));
}

/**
 * The fixed fields of a section that the reader sees: all of them in expert view, else the
 * environment and installation options.
 */
export function visibleFixedFields(
  schema: ConfigSchema,
  section: SectionId,
  view: { expert: boolean; simulation: boolean },
): string[] {
  return fixedFields(schema, section).filter(
    (id) => view.expert || isInstallationField(id, view.simulation),
  );
}

/**
 * Number of draft changes in a section's fields.
 */
export function sectionChanges(
  schema: ConfigSchema | null,
  changes: Record<string, unknown>,
  section: SectionId,
): number {
  if (!schema) return 0;
  return Object.keys(changes).filter((id) => sectionOfField(schema, id) === section).length;
}

/**
 * The link to a field: its section, with `?field=` so the section opens the field's fold,
 * scrolls to it and highlights it. Falls back to the overview for an unknown field.
 */
export function fieldHash(schema: ConfigSchema | null, id: string): string {
  const section = schema ? sectionOfField(schema, id) : undefined;
  return buildHash('settings', section ? [section] : [], { field: id });
}

/** The message that says when a conditionally shown field appears. */
export type ShownWhen =
  | 'fieldShownWhenCurveOn'
  | 'fieldShownWhenCurveOff'
  | 'fieldShownWhenPeriodic'
  | 'fieldShownWhenOnChange';

interface Condition {
  on: string;
  shown: (value: unknown) => boolean;
  when: ShownWhen;
}

const CURVE_ON: Omit<Condition, 'when'> = {
  on: 'control_weather_compensation',
  shown: (value) => value !== false,
};
const PERIODIC: Omit<Condition, 'when'> = {
  on: 'control_room_profile',
  shown: (value) => (value ?? 'periodic') !== 'on_change',
};
const ON_CHANGE: Omit<Condition, 'when'> = {
  on: 'control_room_profile',
  shown: (value) => value === 'on_change',
};

/**
 * Fields a section shows only while another setting has a certain value: the curve and the
 * outside-sensor fields with weather compensation on, the fixed water temperature with it
 * off, and the room sensor's fields for its profile.
 */
export const CONDITIONAL_FIELDS: Readonly<Record<string, Condition>> = {
  control_fixed_water_c: {
    on: CURVE_ON.on,
    shown: (value) => !CURVE_ON.shown(value),
    when: 'fieldShownWhenCurveOff',
  },
  ...Object.fromEntries(
    [
      'control_curve',
      'control_outside_signal',
      'control_outside_max_age_s',
      'control_outside_plausible_min_c',
      'control_outside_plausible_max_c',
      'control_outside_max_deviation_k',
    ].map((id) => [id, { ...CURVE_ON, when: 'fieldShownWhenCurveOn' as const }]),
  ),
  control_room_report_interval_s: { ...PERIODIC, when: 'fieldShownWhenPeriodic' },
  ...Object.fromEntries(
    [
      'control_room_step_k',
      'control_room_alive_decay_start_s',
      'control_room_alive_decay_end_s',
      'control_room_silence_limit_s',
      'control_room_liveness_signals',
    ].map((id) => [id, { ...ON_CHANGE, when: 'fieldShownWhenOnChange' as const }]),
  ),
};

/**
 * Why a field is not on its section's page right now: the message saying when it is shown, or
 * null when it is shown. `valueOf` gives the current (drafted or active) value of a setting.
 */
export function hiddenField(id: string, valueOf: (field: string) => unknown): ShownWhen | null {
  if (!Object.hasOwn(CONDITIONAL_FIELDS, id)) return null;
  const condition = CONDITIONAL_FIELDS[id]!;
  return condition.shown(valueOf(condition.on)) ? null : condition.when;
}
