import { describe, expect, it } from 'vitest';
import { en } from '$lib/i18n';
import { bindingField, BINDING_FIELD, termField, TERM_FIELD } from './settingLinks';

describe('setting links', () => {
  it('maps the terms and limits to settings', () => {
    expect(termField('curve')).toBe('control_curve');
    expect(termField('override')).toBeNull();
    expect(bindingField('safety_max')).toBe('control_max_supply_c');
    expect(bindingField('defrost_hold')).toBeNull();
    expect(bindingField(null)).toBeNull();
  });

  it('only names settings that have a label', () => {
    const dictionary = en as Record<string, string>;
    for (const field of [...Object.values(TERM_FIELD), ...Object.values(BINDING_FIELD)]) {
      expect(dictionary[`cfg.${field}.label`], field).toBeTruthy();
    }
  });
});
