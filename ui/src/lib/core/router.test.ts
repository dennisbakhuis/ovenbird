import { describe, expect, it } from 'vitest';
import {
  ADVANCED_TABS,
  buildHash,
  INSIGHT_TABS,
  parseLocation,
  redirectFor,
  ROUTES,
  STATUS_TABS,
  tabHash,
  tabOf,
} from './location';

describe('router', () => {
  it('parses top-level routes, sub-paths and queries', () => {
    expect(parseLocation('#/home')).toEqual({ route: 'home', sub: [], query: {} });
    expect(parseLocation('#/status/holds')).toEqual({
      route: 'status',
      sub: ['holds'],
      query: {},
    });
    expect(parseLocation('#/insights/why?at=2026-11-08T01%3A00%3A00Z&range=6')).toEqual({
      route: 'insights',
      sub: ['why'],
      query: { at: '2026-11-08T01:00:00Z', range: '6' },
    });
    expect(parseLocation('#/advanced/signals/')).toEqual({
      route: 'advanced',
      sub: ['signals'],
      query: {},
    });
    for (const route of ROUTES) expect(parseLocation(`#/${route}`).route).toBe(route);
  });

  it('falls back to home for unknown or empty hashes', () => {
    expect(parseLocation('').route).toBe('home');
    expect(parseLocation('#/').route).toBe('home');
    expect(parseLocation('#/nope/x?y=1')).toEqual({ route: 'home', sub: [], query: {} });
    expect(parseLocation('#/toString')).toEqual({ route: 'home', sub: [], query: {} });
  });

  it('round-trips through buildHash', () => {
    const hash = buildHash('insights', ['why'], { at: '2026-11-08T01:00:00Z', range: '24' });
    expect(parseLocation(hash)).toEqual({
      route: 'insights',
      sub: ['why'],
      query: { at: '2026-11-08T01:00:00Z', range: '24' },
    });
    expect(buildHash('status', ['audit'])).toBe('#/status/audit');
    expect(buildHash('home', [], { at: undefined, x: '' })).toBe('#/home');
  });

  it('picks the tab of a tab host and links the default tab without a sub-path', () => {
    expect(tabOf(INSIGHT_TABS, [])).toBe('energy');
    expect(tabOf(INSIGHT_TABS, ['why', 'x'])).toBe('why');
    expect(tabOf(STATUS_TABS, ['nope'])).toBe('alarms');
    expect(tabOf(ADVANCED_TABS, ['health'])).toBe('health');
    expect(tabHash('insights', INSIGHT_TABS, 'energy')).toBe('#/insights');
    expect(tabHash('insights', INSIGHT_TABS, 'pump')).toBe('#/insights/pump');
    expect(tabHash('status', STATUS_TABS, 'alarms')).toBe('#/status');
    expect(tabHash('advanced', ADVANCED_TABS, 'golive')).toBe('#/advanced');
    expect(tabHash('advanced', ADVANCED_TABS, 'data')).toBe('#/advanced/data');
  });
});

describe('old routes', () => {
  const MOVED: [string, string][] = [
    ['#/setpoint', '#/insights/why'],
    ['#/setpoint?at=2026-11-08T01%3A00%3A00Z', '#/insights/why?at=2026-11-08T01%3A00%3A00Z'],
    [
      '#/setpoint?range=6&at=2026-11-08T01:00:00Z',
      '#/insights/why?range=6&at=2026-11-08T01%3A00%3A00Z',
    ],
    ['#/weather', '#/insights/weather'],
    ['#/weather?x=1', '#/insights/weather?x=1'],
    ['#/pump', '#/insights/pump'],
    ['#/pump/whatever', '#/insights/pump/whatever'],
    ['#/house', '#/insights/house'],
    ['#/house/model', '#/insights/house/model'],
    ['#/activity', '#/status'],
    ['#/activity/alarms', '#/status'],
    ['#/activity?range=7d', '#/status?range=7d'],
    ['#/activity/holds', '#/status/holds'],
    ['#/activity/holds?x=1', '#/status/holds?x=1'],
    ['#/activity/commands', '#/status/commands'],
    ['#/activity/audit', '#/status/audit'],
    ['#/system', '#/status'],
    ['#/system/overview', '#/status'],
    ['#/system?x=1', '#/status?x=1'],
    ['#/system/signals', '#/advanced/signals'],
    ['#/system/shadow', '#/advanced/shadow'],
    ['#/system/shadow?from=a&to=b', '#/advanced/shadow?from=a&to=b'],
    ['#/system/trial', '#/advanced/golive'],
    ['#/system/replay', '#/advanced/replay'],
    ['#/system/replay?from=2026-11-01', '#/advanced/replay?from=2026-11-01'],
    ['#/system/data', '#/advanced/data'],
    ['#/signals', '#/advanced/signals'],
    ['#/signals?q=flow', '#/advanced/signals?q=flow'],
    ['#/health', '#/status'],
    ['#/health?x=1', '#/status?x=1'],
    ['#/shadow', '#/advanced/shadow'],
    ['#/trial', '#/advanced/golive'],
    ['#/trial?x=1', '#/advanced/golive?x=1'],
    ['#/settings/features', '#/settings'],
    ['#/settings/features?field=control_boost_enabled', '#/settings?field=control_boost_enabled'],
    ['#/settings/curve', '#/settings/heating'],
    ['#/settings/curve?field=control_curve', '#/settings/heating?field=control_curve'],
    ['#/settings/emitter', '#/settings/heating'],
    ['#/settings/room', '#/settings/comfort'],
    ['#/settings/room?field=control_room_signal', '#/settings/comfort?field=control_room_signal'],
    ['#/settings/pump-duty', '#/settings/protection'],
    ['#/settings/behaviour', '#/settings/protection'],
    ['#/settings/weather', '#/settings/house'],
    ['#/settings/weather?x=1', '#/settings/house?x=1'],
    ['#/settings/ha', '#/settings/connections'],
    ['#/settings/mqtt', '#/settings/connections'],
    ['#/settings/notify', '#/settings/alerts'],
    ['#/settings/versions', '#/settings/data'],
    ['#/settings/versions?field=history_raw_days', '#/settings/data?field=history_raw_days'],
  ];

  it.each(MOVED)('%s moves to %s', (from, to) => {
    expect(redirectFor(from)).toBe(to);
    expect(parseLocation(from)).toEqual(parseLocation(to));
    expect(redirectFor(to)).toBeNull();
  });

  it('leaves current routes and settings sections alone', () => {
    for (const hash of [
      '#/home',
      '#/insights',
      '#/insights/why?at=x',
      '#/status/holds',
      '#/settings',
      '#/settings/heating?field=control_curve',
      '#/settings/house',
      '#/settings/data',
      '#/settings/stove',
      '#/settings/quiet?field=control_quiet_windows',
      '#/settings/app',
      '#/advanced/golive',
      '#/setup',
      '#/more',
      '',
      '#/nope',
    ])
      expect(redirectFor(hash), hash).toBeNull();
  });
});

describe('page changes and framing', () => {
  it('treats route and sub-path changes as a new page, not query changes', async () => {
    const { isNewPage, parseLocation: parse } = await import('./location');
    expect(isNewPage(parse('#/home'), parse('#/insights/why'))).toBe(true);
    expect(isNewPage(parse('#/status'), parse('#/status/holds'))).toBe(true);
    expect(isNewPage(parse('#/insights/why?range=6'), parse('#/insights/why?range=24'))).toBe(
      false,
    );
  });

  it('starts at the top for a new page, not for another tab of the same tab host', async () => {
    const { startsAtTop, parseLocation: parse } = await import('./location');
    expect(startsAtTop(parse('#/home'), parse('#/status/holds'))).toBe(true);
    expect(startsAtTop(parse('#/status'), parse('#/status/holds'))).toBe(false);
    expect(startsAtTop(parse('#/status/holds'), parse('#/status/commands'))).toBe(false);
    expect(startsAtTop(parse('#/insights'), parse('#/insights/why'))).toBe(false);
    expect(startsAtTop(parse('#/advanced/shadow'), parse('#/advanced/data'))).toBe(false);
    expect(startsAtTop(parse('#/settings'), parse('#/settings/heating'))).toBe(false);
    expect(startsAtTop(parse('#/insights/why?range=6'), parse('#/insights/why?range=24'))).toBe(
      false,
    );
    expect(startsAtTop(parse('#/insights/why'), parse('#/status'))).toBe(true);
  });

  it('detects a frame, also across origins', async () => {
    const { isFramed } = await import('./location');
    const self = {};
    expect(isFramed({ self, top: self })).toBe(false);
    expect(isFramed({ self, top: {} })).toBe(true);
    const crossOrigin = {
      self,
      get top(): unknown {
        throw new Error('blocked');
      },
    };
    expect(isFramed(crossOrigin)).toBe(true);
    expect(isFramed(undefined)).toBe(false);
  });
});
