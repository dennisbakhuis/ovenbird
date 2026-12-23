import { describe, expect, it } from 'vitest';
import config from '$mock/fixtures/config.json';
import { en } from '.';
import { nl } from './nl';

const fieldIds = Object.keys(config.fields);

describe('every config field has a label and a short help in both languages', () => {
  for (const [language, dictionary] of [
    ['en', en],
    ['nl', nl],
  ] as const) {
    it(`${language}: label and help for all ${fieldIds.length} fields`, () => {
      const words = dictionary as Record<string, string>;
      const missing = fieldIds.flatMap((id) =>
        ['label', 'help']
          .filter((part) => !words[`cfg.${id}.${part}`])
          .map((part) => `${id}.${part}`),
      );
      expect(missing).toEqual([]);
    });
  }
});
