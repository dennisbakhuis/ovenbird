import { describe, expect, it } from 'vitest';
import schemaJson from '$mock/fixtures/schema.json';
import type { ConfigSchema } from '$lib/core/types';
import { en } from '$lib/i18n';
import { nl } from '$lib/i18n/nl';
import { buildIndex, searchSettings, SYNONYMS } from './search';

const dictionaries = { en, nl } as const;

const schema = schemaJson as unknown as ConfigSchema;
const index = buildIndex(schema, dictionaries);
const first = (query: string) => searchSettings(index, query)[0];
const fields = (query: string) => searchSettings(index, query).map((hit) => hit.field);

describe('settings search', () => {
  it('finds a field by its English and its Dutch label', () => {
    expect(first('Room target while away')).toMatchObject({
      section: 'comfort',
      field: 'control_away_target_c',
    });
    expect(first('Kamerdoel tijdens afwezigheid')).toMatchObject({
      field: 'control_away_target_c',
    });
    expect(first('heating curve')?.field).toBe('control_curve');
  });

  it('finds a field by its config key', () => {
    expect(first('control_comfort_c')).toMatchObject({
      section: 'comfort',
      field: 'control_comfort_c',
    });
    expect(first('notify_min_severity')?.field).toBe('notify_min_severity');
  });

  it('knows the synonyms people use', () => {
    expect(fields('holiday')).toContain('control_away_target_c');
    expect(fields('vakantie')).toContain('control_away_enabled');
    expect(fields('noise')).toContain('control_quiet_windows');
    expect(fields('geluid')).toContain('control_quiet_enabled');
    expect(first('stooklijn')?.field).toBe('control_curve');
    expect(first('radiator')?.field).toBe('control_emitter');
    expect(fields('vloerverwarming')).toContain('control_emitter');
  });

  it('finds sections by name in either language', () => {
    expect(searchSettings(index, 'Pompbescherming')[0]).toMatchObject({
      section: 'protection',
      field: null,
    });
    expect(searchSettings(index, 'This device')[0]).toMatchObject({ section: 'app' });
    expect(searchSettings(index, 'thema')[0]).toMatchObject({ section: 'app' });
  });

  it('needs every word, ignores accents and case, and skips a one-letter query', () => {
    expect(searchSettings(index, 'a')).toEqual([]);
    expect(searchSettings(index, '   ')).toEqual([]);
    expect(searchSettings(index, 'away zzzz')).toEqual([]);
    expect(fields('AWAY')).toContain('control_away_target_c');
    expect(searchSettings(index, 'curve', 3)).toHaveLength(3);
  });

  it('leaves the fixed options out unless expert view is on', () => {
    expect(fields('allow_commands')).not.toContain('allow_commands');
    const expert = buildIndex(schema, dictionaries, { expert: true });
    expect(searchSettings(expert, 'allow_commands')[0]).toMatchObject({
      section: 'protection',
      field: 'allow_commands',
    });
  });

  it('only names fields and sections that exist', () => {
    const sections = new Set(index.filter((e) => e.field === null).map((e) => e.section));
    for (const [word, targets] of Object.entries(SYNONYMS))
      for (const target of targets) {
        if (target.startsWith('section:'))
          expect(sections.has(target.slice(8) as never), `${word} → ${target}`).toBe(true);
        else expect(schema.fields[target], `${word} → ${target}`).toBeDefined();
      }
  });
});
