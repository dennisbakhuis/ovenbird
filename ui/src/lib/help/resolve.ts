import {
  ADVANCED_TABS,
  INSIGHT_TABS,
  ROUTES,
  STATUS_TABS,
  tabOf,
  type AdvancedTab,
  type InsightTab,
  type Location,
  type Route,
  type StatusTab,
} from '$lib/core/location';
import { SECTIONS, type SectionId } from '$lib/core/schema';
import type { HelpTopicId } from './types';

/**
 * The help topic of each settings section. A section that took in several earlier sections
 * opens the topic of its main part; the others (emitter, pump, Home Assistant, weather) are in
 * the help index and link to the section that holds them.
 */
const SECTION_TOPICS: Record<SectionId, HelpTopicId> = {
  comfort: 'settings/room',
  quiet: 'settings/quiet',
  stove: 'settings/stove',
  alerts: 'settings/notify',
  house: 'settings/house',
  heating: 'settings/curve',
  sensors: 'settings/room',
  protection: 'settings/behaviour',
  connections: 'settings/mqtt',
  data: 'settings/versions',
  app: 'settings',
};

/** The help topic of each Insights tab: the earlier pages keep their topics. */
const INSIGHT_TOPICS: Record<InsightTab, HelpTopicId> = {
  energy: 'pump',
  pump: 'pump',
  weather: 'weather',
  house: 'house',
  why: 'setpoint',
};

/** The help topic of each Status tab: the earlier Activity topics. */
const STATUS_TOPICS: Record<StatusTab, HelpTopicId> = {
  alarms: 'activity',
  holds: 'activity/holds',
  commands: 'activity/commands',
  audit: 'activity/audit',
};

/** The help topic of each Advanced tab: the earlier System topics. */
const ADVANCED_TOPICS: Record<AdvancedTab, HelpTopicId> = {
  golive: 'system/trial',
  shadow: 'system/shadow',
  replay: 'system/replay',
  signals: 'system/signals',
  health: 'system',
  data: 'system/data',
};

const GUIDE_TOPICS: readonly HelpTopicId[] = ['start', 'switching'];

const ALL: Record<HelpTopicId, true> = {
  start: true,
  switching: true,
  home: true,
  setpoint: true,
  weather: true,
  pump: true,
  settings: true,
  'settings/curve': true,
  'settings/room': true,
  'settings/pump-duty': true,
  'settings/behaviour': true,
  'settings/quiet': true,
  'settings/stove': true,
  'settings/house': true,
  'settings/ha': true,
  'settings/mqtt': true,
  'settings/notify': true,
  'settings/emitter': true,
  'settings/weather': true,
  'settings/versions': true,
  activity: true,
  'activity/holds': true,
  'activity/commands': true,
  'activity/audit': true,
  system: true,
  'system/signals': true,
  'system/shadow': true,
  'system/trial': true,
  'system/replay': true,
  'system/data': true,
  more: true,
  house: true,
};

/** Every help topic id: the guides first, then the app's pages and tabs in their order. */
export const HELP_TOPICS = Object.keys(ALL) as HelpTopicId[];

/** The page or tab of the app each page topic describes. */
const TOPIC_HREF: Partial<Record<HelpTopicId, string>> = {
  home: '#/home',
  setpoint: '#/insights/why',
  weather: '#/insights/weather',
  pump: '#/insights/pump',
  house: '#/insights/house',
  activity: '#/status',
  'activity/holds': '#/status/holds',
  'activity/commands': '#/status/commands',
  'activity/audit': '#/status/audit',
  'settings/curve': '#/settings/heating',
  'settings/emitter': '#/settings/heating',
  'settings/room': '#/settings/comfort',
  'settings/behaviour': '#/settings/protection',
  'settings/pump-duty': '#/settings/protection',
  'settings/notify': '#/settings/alerts',
  'settings/ha': '#/settings/connections',
  'settings/mqtt': '#/settings/connections',
  'settings/weather': '#/settings/house',
  'settings/versions': '#/settings/data',
  system: '#/advanced/health',
  'system/trial': '#/advanced/golive',
  'system/shadow': '#/advanced/shadow',
  'system/replay': '#/advanced/replay',
  'system/signals': '#/advanced/signals',
  'system/data': '#/advanced/data',
  more: '#/more',
};

/** The tabs each tab host accepts in a link, its default tab included. */
const ROUTE_TABS: Partial<Record<Route, readonly string[]>> = {
  insights: INSIGHT_TABS,
  status: STATUS_TABS,
  advanced: ADVANCED_TABS,
  settings: SECTIONS.map((section) => section.id),
};

/**
 * Whether a string is a known help topic id.
 */
export function isHelpTopic(id: string): id is HelpTopicId {
  return Object.hasOwn(ALL, id);
}

/**
 * Whether a topic describes a page or tab of the app; the guides (`start`, `switching`) do not.
 */
export function isPageTopic(id: HelpTopicId): boolean {
  return !GUIDE_TOPICS.includes(id);
}

/**
 * The topic of the page a topic belongs to: `settings/curve` → `settings`.
 */
export function pageTopic(id: HelpTopicId): HelpTopicId {
  return id.split('/')[0] as HelpTopicId;
}

/**
 * The help topic for a router location: the tab or settings section when it has a topic,
 * otherwise the page. Insights, Status and Advanced tabs use the topics of the pages they
 * replaced. `available` lets the caller fall back to the page when a sub-topic has no content.
 */
export function topicFor(
  location: Pick<Location, 'route' | 'sub'>,
  available: (id: HelpTopicId) => boolean = () => true,
): HelpTopicId {
  const [sub] = location.sub;
  const pick = (id: HelpTopicId, page: HelpTopicId): HelpTopicId =>
    id === page || available(id) ? id : page;
  switch (location.route) {
    case 'insights':
      return INSIGHT_TOPICS[tabOf(INSIGHT_TABS, location.sub)];
    case 'status':
      return pick(STATUS_TOPICS[tabOf(STATUS_TABS, location.sub)], 'activity');
    case 'advanced':
      return pick(ADVANCED_TOPICS[tabOf(ADVANCED_TABS, location.sub)], 'system');
    case 'setup':
      return pick('system/trial', 'system');
    case 'settings': {
      const known = Object.hasOwn(SECTION_TOPICS, sub ?? '');
      return known ? pick(SECTION_TOPICS[sub as SectionId], 'settings') : 'settings';
    }
    case 'more':
      return 'more';
    default:
      return 'home';
  }
}

/**
 * The hash of the page a topic describes, or null for a guide that is not a page.
 */
export function hrefFor(id: HelpTopicId): string | null {
  if (!isPageTopic(id)) return null;
  return TOPIC_HREF[id] ?? `#/${id}`;
}

/**
 * The file name of a topic in `content/<language>/`: the id with `/` replaced by `-`.
 */
export function topicFile(id: HelpTopicId): string {
  return id.replace('/', '-');
}

/**
 * Whether an in-app link (`#/route/sub`) points at a page or tab that exists.
 */
export function isAppRoute(href: string): boolean {
  if (!href.startsWith('#/')) return false;
  const [path = '', query] = href.slice(2).split('?', 2);
  if (query !== undefined && !/^[\w.%=&:-]*$/.test(query)) return false;
  const segments = path.split('/').filter(Boolean);
  const [first, second, ...rest] = segments;
  if (!first || rest.length > 0) return false;
  if (first === 'dev-charts' || !ROUTES.includes(first as Route)) return false;
  if (second === undefined) return true;
  return ROUTE_TABS[first as Route]?.includes(second) ?? false;
}

/**
 * Split a `data-help` target `<topic>.<section>` into its topic and section; the topic is
 * null when the prefix is not a known topic id.
 */
export function splitTarget(target: string): { topic: HelpTopicId | null; section: string } {
  const dot = target.lastIndexOf('.');
  if (dot < 0) return { topic: null, section: target };
  const prefix = target.slice(0, dot);
  return { topic: isHelpTopic(prefix) ? prefix : null, section: target.slice(dot + 1) };
}
