import { describe, expect, it } from 'vitest';
import {
  ADVANCED_TABS,
  INSIGHT_TABS,
  ROUTES,
  STATUS_TABS,
  parseLocation,
  type Route,
} from '$lib/core/location';
import { SECTIONS } from '$lib/core/schema';
import type { HelpModule } from './content';
import { HELP_TOPICS, isHelpTopic, topicFile, topicFor } from './resolve';
import type { HelpTopic, HelpTopicId } from './types';

const modules = import.meta.glob<HelpModule>(['./content/*/*.ts', '!./content/**/*.test.ts'], {
  eager: true,
});

const LANGUAGES = ['en', 'nl'] as const;
const ACCESS_TABS = ['keys', 'api', 'mcp'] as const;
const GUIDES: HelpTopicId[] = ['start', 'switching'];

function topicsOf(language: string): Map<HelpTopicId, HelpTopic> {
  const result = new Map<HelpTopicId, HelpTopic>();
  for (const [path, module] of Object.entries(modules)) {
    if (!path.startsWith(`./content/${language}/`) || !module.topic) continue;
    result.set(module.topic.id, module.topic);
  }
  return result;
}

const PAGES = ROUTES.filter(
  (route): route is Exclude<Route, 'dev-charts'> => route !== 'dev-charts',
);

const HASHES: string[] = [
  ...PAGES.map((route) => `#/${route}`),
  ...INSIGHT_TABS.map((tab) => `#/insights/${tab}`),
  ...STATUS_TABS.map((tab) => `#/status/${tab}`),
  ...ADVANCED_TABS.map((tab) => `#/advanced/${tab}`),
  ...ACCESS_TABS.map((tab) => `#/advanced/access/${tab}`),
  ...SECTIONS.map((section) => `#/settings/${section.id}`),
];

describe('help for every route', () => {
  it.each(LANGUAGES)('opens a %s topic for every route, tab and settings section', (language) => {
    const topics = topicsOf(language);
    const missing = HASHES.filter((hash) => {
      const id = topicFor(parseLocation(hash), (candidate) => topics.has(candidate));
      return !isHelpTopic(id) || !topics.has(id);
    });
    expect(missing).toEqual([]);
  });

  it('gives every Advanced, Access, Status, Insights tab and settings section its own topic', () => {
    const fallbacks: Record<string, string> = {
      '#/advanced': 'system/trial',
      '#/advanced/access': 'system/access',
    };
    const seen = new Map<string, string>();
    for (const hash of HASHES) {
      if (hash in fallbacks && hash !== '#/advanced/access') continue;
      const id = topicFor(parseLocation(hash));
      const earlier = seen.get(id);
      if (earlier && !SHARED.some((group) => group.includes(hash) && group.includes(earlier)))
        throw new Error(`${hash} and ${earlier} both open ${id}`);
      seen.set(id, hash);
    }
  });

  it('names a topic file for every topic id', () => {
    for (const language of LANGUAGES) {
      const files = new Set(
        Object.keys(modules)
          .filter((path) => path.startsWith(`./content/${language}/`))
          .map((path) => path.slice(`./content/${language}/`.length, -'.ts'.length)),
      );
      for (const id of HELP_TOPICS)
        expect(files.has(topicFile(id)), `${language} ${id}`).toBe(true);
    }
  });
});

const SHARED: string[][] = [
  ['#/home', '#/more', '#/setup'],
  ['#/settings', '#/settings/app'],
  ['#/settings/comfort', '#/settings/sensors'],
  ['#/settings/quiet'],
  ['#/insights', '#/insights/energy'],
  ['#/status', '#/status/alarms'],
  ['#/advanced', '#/advanced/golive'],
  ['#/advanced/access', '#/advanced/access/unknown'],
];

describe('help reachability', () => {
  it.each(LANGUAGES)('reaches every %s topic from a route or a related link', (language) => {
    const topics = topicsOf(language);
    const queue: HelpTopicId[] = [
      ...GUIDES,
      ...HASHES.map((hash) => topicFor(parseLocation(hash))),
    ];
    const reached = new Set<HelpTopicId>();
    while (queue.length > 0) {
      const id = queue.pop()!;
      if (reached.has(id)) continue;
      reached.add(id);
      queue.push(...(topics.get(id)?.related ?? []));
    }
    expect(HELP_TOPICS.filter((id) => !reached.has(id))).toEqual([]);
  });
});

const CHECKS = [
  'shadow_days',
  'divergence',
  'envelope_rule',
  'notifications',
  'release_plan',
  'alarms',
  'room',
  'pump_snapshot',
  'envelope_proof',
  'rollback_rehearsal',
];

const PRO = [
  'quiet-mode-priority',
  'powerful-mode-time',
  'holiday-mode',
  'heater-on-outdoor',
  'heater-delay-time',
  'heater-start-delta',
  'heater-stop-delta',
  'force-defrost',
  'error-reset',
];

const REQUIRED_SECTIONS: Record<string, string[]> = {
  'system/trial': CHECKS.map((id) => `check-${id}`),
  pump: PRO.map((id) => `pro-${id}`),
  house: ['loss-now', 'loss-fit', 'by-weather', 'heat-pump', 'basics'],
  'settings/notify': ['intro', 'ntfy', 'watchdog'],
};

describe('help sections the interface points at', () => {
  it.each(LANGUAGES)('has the per-item %s sections', (language) => {
    const topics = topicsOf(language);
    for (const [id, sections] of Object.entries(REQUIRED_SECTIONS)) {
      const have = new Set(topics.get(id as HelpTopicId)?.sections.map((s) => s.id));
      expect(
        sections.filter((section) => !have.has(section)),
        `${language} ${id}`,
      ).toEqual([]);
    }
  });

  it.each(LANGUAGES)('explains each go-live check as a do section in %s', (language) => {
    const sections = topicsOf(language).get('system/trial')?.sections ?? [];
    for (const id of CHECKS) {
      const section = sections.find((s) => s.id === `check-${id}`);
      expect(section?.kind, id).toBe('do');
    }
  });

  it.each(LANGUAGES)('keeps every %s target the interface uses', (language) => {
    const targets = [...topicsOf(language).values()].flatMap((topic) =>
      topic.sections.flatMap((s) => (s.target ? [s.target] : [])),
    );
    for (const target of [
      'system/access.tabs',
      'system/access.keys',
      'system/access.api',
      'system/access.reference',
      'system/access.mcp',
      'system/access.mcp-key',
      'system/access.mcp-tools',
      'system/access.mcp-env',
      'system/access.login',
      'system/access.login-state',
      'system/access.gates',
      'settings/notify.ntfy',
      'settings/notify.watchdog',
      'settings/notify.intro',
      'settings.expert',
    ])
      expect(targets, target).toContain(target);
  });
});
