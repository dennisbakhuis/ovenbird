import { describe, expect, it } from 'vitest';
import schemaJson from '$mock/fixtures/schema.json';
import { isClockTime } from '$lib/core/fieldFormat';
import type { ConfigSchema } from '$lib/core/types';
import { FEATURES, featureFieldIds, featureSpec, hasFeatureTags, isSwitchedOn } from './features';
import { FEATURE_SECTION, sectionOfField } from './sections';

const schema = schemaJson as unknown as ConfigSchema;
const spec = (id: string) => FEATURES.find((f) => f.id === id)!;

describe('feature specs', () => {
  it('lists the thirteen features in the owner’s order, each with a switch in the schema', () => {
    expect(FEATURES.map((f) => f.id)).toEqual([
      'weather_compensation',
      'room_feedback',
      'slow_start',
      'minimum_run',
      'pump_duty',
      'quiet',
      'stove',
      'dayshift',
      'summer',
      'away',
      'boost',
      'starts_alarm',
      'house_basics',
    ]);
    for (const f of FEATURES) expect(schema.fields[f.switch]?.feature, f.id).toBe(f.id);
  });

  it('lists a feature’s editable settings and leaves the switch, acknowledgement and fixed ones out', () => {
    const day = featureFieldIds(schema, spec('dayshift'));
    expect(day).toContain('control_dayshift_day_start');
    expect(day).toContain('control_dayshift_recovery_s');
    expect(day).not.toContain('control_dayshift_use');
    expect(day).not.toContain('control_dayshift_experimental_ok');
    const slow = featureFieldIds(schema, spec('slow_start'));
    expect(slow).not.toContain('control_ramp_dwell_s');
    expect(slow).toContain('control_ramp_hold_s');
  });

  it('gives only the day shift an acknowledgement, a basic setting of its own feature', () => {
    expect(FEATURES.filter((f) => f.ack).map((f) => f.id)).toEqual(['dayshift']);
    const ack = schema.fields['control_dayshift_experimental_ok'];
    expect(ack?.feature).toBe('dayshift');
    expect(ack?.tier).toBe('basic');
    expect(ack?.type).toBe('boolean');
  });

  it('puts every switch in the section its feature belongs to', () => {
    for (const f of FEATURES)
      expect(sectionOfField(schema, f.switch), f.id).toBe(FEATURE_SECTION[f.id]);
    expect(featureSpec('stove').switch).toBe('control_stove_enabled');
    expect(() => featureSpec('nope' as 'stove')).toThrow();
  });

  it('tells whether a feature is switched on, the three-way one included', () => {
    expect(isSwitchedOn(spec('stove'), true)).toBe(true);
    expect(isSwitchedOn(spec('stove'), false)).toBe(false);
    expect(isSwitchedOn(spec('dayshift'), 'shadow')).toBe(true);
    expect(isSwitchedOn(spec('dayshift'), 'off')).toBe(false);
    expect(hasFeatureTags(schema)).toBe(true);
  });
});

describe('isClockTime', () => {
  it('accepts HH:MM only', () => {
    expect(isClockTime('07:30')).toBe(true);
    expect(isClockTime('24:00')).toBe(false);
    expect(isClockTime('7:30')).toBe(false);
    expect(isClockTime(null)).toBe(false);
  });
});
