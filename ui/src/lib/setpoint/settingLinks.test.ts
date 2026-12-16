import { describe, expect, it } from 'vitest';
import { en } from '$lib/i18n';
import {
  bindingField,
  BINDING_FIELD,
  limitField,
  stageField,
  termField,
  TERM_FIELD,
} from './settingLinks';

describe('setting links', () => {
  it('maps the terms and limits to settings', () => {
    expect(termField('curve')).toBe('control_curve');
    expect(termField('override')).toBeNull();
    expect(bindingField('safety_max')).toBe('control_max_supply_c');
    expect(bindingField('defrost_hold')).toBeNull();
    expect(bindingField(null)).toBeNull();
  });

  it('links the clamp only to the limit that binds, never to a stage binding', () => {
    expect(limitField('safety_max')).toBe('control_max_supply_c');
    expect(limitField('envelope_min')).toBe('control_envelope_below_k');
    expect(limitField(null)).toBe('control_min_setpoint_c');
    expect(limitField('dwell')).toBeNull();
    expect(limitField('deadband')).toBeNull();
    expect(limitField('cycling_floor')).toBeNull();
  });

  it('links the stage only to rounding, dead band and wait time', () => {
    expect(stageField('dwell')).toBe('control_dwell_s');
    expect(stageField('deadband')).toBe('control_deadband_k');
    expect(stageField('rounding')).toBe('control_rounding_hysteresis_k');
    expect(stageField('safety_min')).toBeNull();
    expect(stageField('cycling_floor')).toBeNull();
    expect(stageField(null)).toBeNull();
  });

  it('only names settings that have a label', () => {
    const dictionary = en as Record<string, string>;
    for (const field of [...Object.values(TERM_FIELD), ...Object.values(BINDING_FIELD)]) {
      expect(dictionary[`cfg.${field}.label`], field).toBeTruthy();
    }
  });
});
