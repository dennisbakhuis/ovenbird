import type { IconName } from '$lib/core/icons';
import type { ConfigSchema, FeatureId, FeatureState } from '$lib/core/types';
import { isFixed } from './sections';

/**
 * One switchable feature. `switch` is the settings field that turns it on or off; it sits in the
 * header of the feature's block in its settings section (see `FEATURE_SECTION`). `threeWay` is a
 * switch with off / shadow / on. `ack` is the setting with which the owner accepts that an
 * experimental feature may be switched fully on; the block shows it as a checkbox under the switch.
 */
export interface FeatureSpec {
  id: FeatureId;
  switch: string;
  icon: IconName;
  threeWay?: boolean;
  ack?: string;
}

export const FEATURES: readonly FeatureSpec[] = [
  { id: 'weather_compensation', switch: 'control_weather_compensation', icon: 'chart' },
  { id: 'room_feedback', switch: 'control_feedback_enabled', icon: 'thermometer' },
  { id: 'slow_start', switch: 'control_ramp_enabled', icon: 'ramp' },
  { id: 'minimum_run', switch: 'control_cycling_enabled', icon: 'ramp' },
  { id: 'pump_duty', switch: 'control_pump_duty', icon: 'pump' },
  { id: 'quiet', switch: 'control_quiet_enabled', icon: 'moon' },
  { id: 'stove', switch: 'control_stove_enabled', icon: 'flame' },
  {
    id: 'dayshift',
    switch: 'control_dayshift_use',
    icon: 'sun',
    threeWay: true,
    ack: 'control_dayshift_experimental_ok',
  },
  { id: 'summer', switch: 'control_summer_enabled', icon: 'sun' },
  { id: 'away', switch: 'control_away_enabled', icon: 'home' },
  { id: 'boost', switch: 'control_boost_enabled', icon: 'flame' },
  { id: 'starts_alarm', switch: 'safety_starts_alarm_enabled', icon: 'warning' },
  { id: 'house_basics', switch: 'house_basics_enabled', icon: 'home' },
];

/**
 * The spec of a feature.
 */
export function featureSpec(id: FeatureId): FeatureSpec {
  const spec = FEATURES.find((item) => item.id === id);
  if (!spec) throw new Error(`unknown feature ${id}`);
  return spec;
}

/**
 * The editable settings of a feature besides its switch and acknowledgement, in schema order.
 */
export function featureFieldIds(schema: ConfigSchema, spec: FeatureSpec): string[] {
  return schema.groups
    .flatMap((group) => group.fields)
    .filter(
      (id) =>
        schema.fields[id]?.feature === spec.id &&
        id !== spec.switch &&
        id !== spec.ack &&
        !isFixed(schema, id),
    );
}

/**
 * Whether a feature is switched on in the given values (the day shift: in shadow or on).
 */
export function isSwitchedOn(spec: FeatureSpec, value: unknown): boolean {
  return spec.threeWay ? value !== undefined && value !== null && value !== 'off' : value === true;
}

/**
 * Whether the schema tags any field with a feature (an older service does not).
 */
export function hasFeatureTags(schema: ConfigSchema): boolean {
  return Object.values(schema.fields).some((def) => def.feature);
}

const STATE_TONE = {
  off: 'neutral',
  shadow: 'info',
  on: 'ok',
  active_now: 'ok',
} as const satisfies Record<FeatureState, string>;

/**
 * Pill tone of a feature state.
 */
export function stateTone(state: FeatureState): (typeof STATE_TONE)[FeatureState] {
  return STATE_TONE[state];
}
