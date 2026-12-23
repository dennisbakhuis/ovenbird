import { SECTIONS, type SectionId } from '$lib/core/schema';
import type { ConfigSchema } from '$lib/core/types';
import { fold, matchQuality } from '$lib/help/search';
import type { Language } from '$lib/i18n';
import { isFixed, sectionFields, visibleFixedFields } from './sections';

/**
 * Words people use for a setting that its label does not contain, in English and Dutch. A
 * target is a field id or `section:<id>` for a whole section.
 */
export const SYNONYMS: Readonly<Record<string, readonly string[]>> = {
  holiday: ['control_away_enabled', 'control_away_target_c'],
  vacation: ['control_away_enabled', 'control_away_target_c'],
  vakantie: ['control_away_enabled', 'control_away_target_c'],
  weg: ['control_away_enabled', 'control_away_target_c'],
  noise: ['control_quiet_enabled', 'control_quiet_windows', 'section:quiet'],
  geluid: ['control_quiet_enabled', 'control_quiet_windows', 'section:quiet'],
  silent: ['control_quiet_enabled', 'control_quiet_windows', 'section:quiet'],
  night: ['control_quiet_windows', 'section:quiet'],
  nacht: ['control_quiet_windows', 'section:quiet'],
  stooklijn: ['control_curve', 'control_weather_compensation'],
  war: ['control_weather_compensation', 'control_curve'],
  weersafhankelijk: ['control_weather_compensation', 'control_curve'],
  radiator: ['control_emitter'],
  radiatoren: ['control_emitter'],
  underfloor: ['control_emitter'],
  vloerverwarming: ['control_emitter'],
  convector: ['control_emitter'],
  thermostat: ['control_comfort_c'],
  thermostaat: ['control_comfort_c'],
  warmer: ['control_comfort_c'],
  colder: ['control_comfort_c'],
  kouder: ['control_comfort_c'],
  fireplace: ['control_stove_enabled', 'section:stove'],
  houtkachel: ['control_stove_enabled', 'section:stove'],
  kachel: ['control_stove_enabled', 'section:stove'],
  boiler: ['hot_water'],
  tapwater: ['hot_water'],
  dhw: ['hot_water'],
  telegram: ['section:alerts'],
  ntfy: ['section:alerts'],
  watchdog: ['notify_deadman_url', 'section:alerts'],
  waakhond: ['notify_deadman_url', 'section:alerts'],
  deadman: ['notify_deadman_url', 'section:alerts'],
  healthchecks: ['notify_deadman_url'],
  webhook: ['notify_deadman_url'],
  notification: ['section:alerts'],
  melding: ['section:alerts'],
  push: ['section:alerts'],
  backup: ['section:data'],
  rollback: ['section:data'],
  terugdraaien: ['section:data'],
  history: ['section:data'],
  geschiedenis: ['section:data'],
  broker: ['section:connections'],
  heishamon: ['section:connections'],
  language: ['section:app'],
  taal: ['section:app'],
  theme: ['section:app'],
  thema: ['section:app'],
  dark: ['section:app'],
  donker: ['section:app'],
  pendelen: ['control_cycling_enabled'],
  cycling: ['control_cycling_enabled'],
  pompsnelheid: ['control_pump_duty'],
  speed: ['control_pump_duty'],
  zon: ['control_dayshift_use'],
  sun: ['control_dayshift_use'],
  gps: ['weather_latitude', 'weather_longitude'],
};

/** One searchable setting or section. */
export interface SearchEntry {
  section: SectionId;
  field: string | null;
  texts: { text: string; weight: number }[];
}

/** One search result: a field of a section, or a whole section. */
export interface SettingsHit {
  section: SectionId;
  field: string | null;
  score: number;
}

/** Translations the index reads: `cfg.<id>.label`, `cfg.<id>.help` and `section_<id>`. */
export type Dictionaries = Readonly<Partial<Record<Language, Readonly<Record<string, string>>>>>;

const WEIGHT = { label: 10, synonym: 9, key: 7, section: 4, help: 2 } as const;
const MIN_QUERY = 2;
const SYNONYM_BONUS = 2;
const EXACT_BONUS = 5;

function both(dictionaries: Dictionaries, key: string): string[] {
  return Object.values(dictionaries).flatMap((dictionary) => {
    const text = dictionary[key];
    return text === undefined ? [] : [text];
  });
}

function synonymsOf(target: string): string[] {
  return Object.entries(SYNONYMS)
    .filter(([, targets]) => targets.includes(target))
    .map(([word]) => word);
}

/**
 * Build the search index: every editable field (and, in expert view, every fixed one) with its
 * label and help in both languages, its config key, its section's name and the synonyms; and
 * every section by name.
 */
export function buildIndex(
  schema: ConfigSchema,
  dictionaries: Dictionaries,
  options: { expert?: boolean; simulation?: boolean } = {},
): SearchEntry[] {
  const entries: SearchEntry[] = [];
  for (const { id: section } of SECTIONS) {
    const sectionNames = both(dictionaries, `section_${section}`);
    entries.push({
      section,
      field: null,
      texts: [
        ...sectionNames.map((text) => ({ text, weight: WEIGHT.label })),
        ...synonymsOf(`section:${section}`).map((text) => ({ text, weight: WEIGHT.synonym })),
      ],
    });
    const ids = [
      ...sectionFields(schema, section),
      ...visibleFixedFields(schema, section, {
        expert: options.expert ?? false,
        simulation: options.simulation ?? false,
      }),
    ];
    for (const id of ids) {
      const fixed = isFixed(schema, id);
      entries.push({
        section,
        field: id,
        texts: [
          ...both(dictionaries, `cfg.${id}.label`).map((text) => ({ text, weight: WEIGHT.label })),
          { text: `${id} ${id.replaceAll('_', ' ')}`, weight: WEIGHT.key },
          ...synonymsOf(id).map((text) => ({ text, weight: WEIGHT.synonym })),
          ...sectionNames.map((text) => ({ text, weight: WEIGHT.section })),
          ...both(dictionaries, `cfg.${id}.help`).map((text) => ({
            text,
            weight: fixed ? 1 : WEIGHT.help,
          })),
        ],
      });
    }
  }
  return entries;
}

function words(query: string): string[] {
  return fold(query)
    .split(/[^\p{L}\p{N}]+/u)
    .filter((word) => word.length > 0);
}

/**
 * Search the index; every word of the query must occur in the entry. A whole word counts more
 * than the start of a word, and that more than a piece inside a word; a label more than a
 * synonym, the config key, the section name and the help text, in that order. A synonym and a
 * label that is the whole query add a little, so "stooklijn" puts the curve first. Best first.
 */
export function searchSettings(
  index: readonly SearchEntry[],
  query: string,
  limit = 12,
): SettingsHit[] {
  if (fold(query).trim().length < MIN_QUERY) return [];
  const tokens = words(query);
  if (tokens.length === 0) return [];
  const phrase = tokens.join(' ');
  const folded = index.map((entry) => ({
    entry,
    texts: entry.texts.map((item) => ({ text: fold(item.text), weight: item.weight })),
  }));
  const hits: SettingsHit[] = [];
  for (const { entry, texts } of folded) {
    let total = 0;
    for (const token of tokens) {
      let best = 0;
      let synonym = false;
      for (const item of texts) {
        const quality = matchQuality(item.text, token);
        if (quality === 0) continue;
        best = Math.max(best, item.weight * quality);
        if (item.weight === WEIGHT.synonym && quality === 3) synonym = true;
      }
      if (best === 0) {
        total = 0;
        break;
      }
      total += best + (synonym ? SYNONYM_BONUS : 0);
    }
    if (total > 0 && texts.some((item) => item.weight === WEIGHT.label && item.text === phrase))
      total += EXACT_BONUS;
    if (total > 0)
      hits.push({
        section: entry.section,
        field: entry.field,
        score: entry.field === null ? total + 1 : total,
      });
  }
  return hits.sort((a, b) => b.score - a.score).slice(0, limit);
}
