export type Route =
  'home' | 'insights' | 'status' | 'settings' | 'advanced' | 'setup' | 'more' | 'dev-charts';

export const ROUTES: Route[] = [
  'home',
  'insights',
  'status',
  'settings',
  'advanced',
  'setup',
  'more',
  'dev-charts',
];

/** Tabs of Insights; the first is the default and has no sub-path of its own. */
export const INSIGHT_TABS = ['energy', 'pump', 'weather', 'house', 'house-curve', 'why'] as const;
export type InsightTab = (typeof INSIGHT_TABS)[number];

/** Tabs of Status; the first is the default and has no sub-path of its own. */
export const STATUS_TABS = ['alarms', 'holds', 'commands', 'audit'] as const;
export type StatusTab = (typeof STATUS_TABS)[number];

/** Tabs of Advanced; the first is the default and has no sub-path of its own. */
export const ADVANCED_TABS = [
  'golive',
  'shadow',
  'replay',
  'signals',
  'health',
  'data',
  'access',
] as const;
export type AdvancedTab = (typeof ADVANCED_TABS)[number];

export interface Location {
  route: Route;
  sub: string[];
  query: Record<string, string>;
}

type Target = { route: Route; sub: string[] };
type Legacy = (sub: string[]) => Target;

const OLD_SYSTEM_TABS: Record<string, AdvancedTab> = {
  signals: 'signals',
  shadow: 'shadow',
  trial: 'golive',
  replay: 'replay',
  data: 'data',
};

const insights =
  (tab: InsightTab): Legacy =>
  (sub) => ({ route: 'insights', sub: [tab, ...sub] });

const advanced =
  (tab: AdvancedTab): Legacy =>
  (sub) => ({ route: 'advanced', sub: [tab, ...sub] });

/**
 * Routes of earlier releases and where they live now. The sub-path is mapped tab by tab, and
 * whatever follows the mapped tab is kept.
 */
const LEGACY: Record<string, Legacy> = {
  setpoint: insights('why'),
  weather: insights('weather'),
  pump: insights('pump'),
  house: insights('house'),
  activity: ([tab, ...rest]) => ({
    route: 'status',
    sub: tab === undefined || tab === 'alarms' ? rest : [tab, ...rest],
  }),
  system: ([tab, ...rest]) => {
    const moved =
      tab !== undefined && Object.hasOwn(OLD_SYSTEM_TABS, tab) ? OLD_SYSTEM_TABS[tab] : undefined;
    if (moved) return { route: 'advanced', sub: [moved, ...rest] };
    return {
      route: 'status',
      sub: tab === undefined || tab === 'overview' ? rest : [tab, ...rest],
    };
  },
  signals: advanced('signals'),
  health: () => ({ route: 'status', sub: [] }),
  shadow: advanced('shadow'),
  trial: advanced('golive'),
};

/**
 * Settings sections of earlier releases and the section each moved to; `features` became the
 * overview's "What's switched on" list (an empty target).
 */
const OLD_SETTINGS_SECTIONS: Record<string, string> = {
  features: '',
  curve: 'heating',
  emitter: 'heating',
  room: 'comfort',
  'pump-duty': 'protection',
  behaviour: 'protection',
  weather: 'house',
  ha: 'connections',
  mqtt: 'connections',
  notify: 'alerts',
  versions: 'data',
};

function oldSettingsSection(segments: string[]): string | undefined {
  const [first, section] = segments;
  if (first !== 'settings' || section === undefined) return undefined;
  return Object.hasOwn(OLD_SETTINGS_SECTIONS, section) ? OLD_SETTINGS_SECTIONS[section] : undefined;
}

function split(hash: string): { segments: string[]; query: Record<string, string> } {
  const body = hash.replace(/^#\/?/, '');
  const [pathPart = '', queryPart = ''] = body.split('?', 2);
  const segments = pathPart.split('/').filter(Boolean);
  const query: Record<string, string> = {};
  for (const [key, value] of new URLSearchParams(queryPart)) query[key] = value;
  return { segments, query };
}

function legacyOf(first: string): Legacy | undefined {
  return Object.hasOwn(LEGACY, first) ? LEGACY[first] : undefined;
}

/**
 * Parse a location hash such as "#/insights/why?at=2026-11-08T01:00:00Z" or "#/status/holds"
 * into a route, sub-path segments and query parameters, defaulting to home. A route or settings
 * section of an earlier release resolves to where it lives now.
 */
export function parseLocation(hash: string): Location {
  const { segments, query } = split(hash);
  const first = segments[0] ?? '';
  const legacy = legacyOf(first);
  if (legacy) return { ...legacy(segments.slice(1)), query };
  const moved = oldSettingsSection(segments);
  if (moved !== undefined)
    return { route: 'settings', sub: [moved, ...segments.slice(2)].filter(Boolean), query };
  const route = ROUTES.find((candidate) => candidate === first);
  if (!route) return { route: 'home', sub: [], query: {} };
  return { route, sub: segments.slice(1), query };
}

/**
 * The hash a route or settings section of an earlier release moved to, with its sub-path and
 * query; null when the hash is not an old route.
 */
export function redirectFor(hash: string): string | null {
  const { segments } = split(hash);
  if (!legacyOf(segments[0] ?? '') && oldSettingsSection(segments) === undefined) return null;
  const location = parseLocation(hash);
  return buildHash(location.route, location.sub, location.query);
}

/**
 * Parse a location hash into just its top-level route.
 */
export function parseRoute(hash: string): Route {
  return parseLocation(hash).route;
}

/**
 * Build the hash for a route with optional sub-path and query parameters.
 */
export function buildHash(
  route: Route,
  sub: string[] = [],
  query: Record<string, string | undefined> = {},
): string {
  const path = [route, ...sub].join('/');
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, value);
  }
  const text = params.toString();
  return `#/${path}${text ? `?${text}` : ''}`;
}

/**
 * The tab a tab host shows for a sub-path: the first segment when it names a tab, otherwise the
 * default (first) tab.
 */
export function tabOf<T extends string>(tabs: readonly T[], sub: string[]): T {
  return tabs.find((tab) => tab === sub[0]) ?? (tabs[0] as T);
}

/**
 * The hash of a tab of a tab host; the default (first) tab has no sub-path.
 */
export function tabHash<T extends string>(route: Route, tabs: readonly T[], tab: T): string {
  return buildHash(route, tab === tabs[0] ? [] : [tab]);
}

/**
 * Whether a change of location opens another page (route or sub-path), as opposed to a
 * query change on the same page such as a new time range.
 */
export function isNewPage(previous: Location, next: Location): boolean {
  return previous.route !== next.route || previous.sub.join('/') !== next.sub.join('/');
}

/** Routes whose sub-path picks a tab or section on the same page. */
const TAB_HOSTS: readonly Route[] = ['insights', 'status', 'advanced', 'settings'];

/**
 * Whether a change of location should start at the top of the window: a new page does, but
 * another tab or section of the same tab host does not, so its tab strip stays where it was.
 */
export function startsAtTop(previous: Location, next: Location): boolean {
  if (!isNewPage(previous, next)) return false;
  return previous.route !== next.route || !TAB_HOSTS.includes(next.route);
}

/**
 * Whether the app runs inside a frame, such as the Home Assistant ingress panel. A frame on
 * another origin throws on access to `top`, which also means framed.
 */
export function isFramed(
  win: { readonly self: unknown; readonly top: unknown } | undefined = globalThis.window,
): boolean {
  if (!win) return false;
  try {
    return win.self !== win.top;
  } catch {
    return true;
  }
}
