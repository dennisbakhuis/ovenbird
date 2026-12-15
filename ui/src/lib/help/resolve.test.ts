import { describe, expect, it } from 'vitest';
import { parseLocation } from '$lib/core/location';
import {
  HELP_TOPICS,
  hrefFor,
  isAppRoute,
  isHelpTopic,
  isPageTopic,
  pageTopic,
  splitTarget,
  topicFile,
  topicFor,
} from './resolve';

const at = (hash: string, available?: (id: string) => boolean) =>
  topicFor(parseLocation(hash), available);

describe('help topic resolution', () => {
  it('maps pages to their topic', () => {
    for (const page of ['home', 'settings', 'more']) expect(at(`#/${page}`)).toBe(page);
    expect(at('')).toBe('home');
    expect(at('#/dev-charts')).toBe('home');
    expect(at('#/insights/why?at=2026-11-08T01:00:00Z')).toBe('setpoint');
  });

  it('maps Insights, Status and Advanced tabs to the topics of the pages they replaced', () => {
    expect(at('#/insights')).toBe('pump');
    expect(at('#/insights/energy')).toBe('pump');
    expect(at('#/insights/pump')).toBe('pump');
    expect(at('#/insights/weather')).toBe('weather');
    expect(at('#/insights/house')).toBe('house');
    expect(at('#/insights/why')).toBe('setpoint');
    expect(at('#/status')).toBe('activity');
    expect(at('#/status/alarms')).toBe('activity');
    expect(at('#/status/holds')).toBe('activity/holds');
    expect(at('#/status/commands')).toBe('activity/commands');
    expect(at('#/status/audit')).toBe('activity/audit');
    expect(at('#/advanced')).toBe('system/trial');
    expect(at('#/advanced/golive')).toBe('system/trial');
    expect(at('#/advanced/shadow')).toBe('system/shadow');
    expect(at('#/advanced/replay')).toBe('system/replay');
    expect(at('#/advanced/signals')).toBe('system/signals');
    expect(at('#/advanced/health')).toBe('system');
    expect(at('#/advanced/data')).toBe('system/data');
    expect(at('#/setup')).toBe('system/trial');
  });

  it('keeps old hashes on their topics', () => {
    expect(at('#/setpoint?at=2026-11-08T01:00:00Z')).toBe('setpoint');
    expect(at('#/pump')).toBe('pump');
    expect(at('#/activity/holds')).toBe('activity/holds');
    expect(at('#/system/signals')).toBe('system/signals');
    expect(at('#/signals')).toBe('system/signals');
    expect(at('#/system/trial')).toBe('system/trial');
  });

  it('maps settings sections to the topic of their main part', () => {
    const topics: Record<string, string> = {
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
    for (const [section, topic] of Object.entries(topics))
      expect(at(`#/settings/${section}`), section).toBe(topic);
    expect(at('#/settings/curve')).toBe('settings/curve');
    expect(at('#/settings/emitter')).toBe('settings/curve');
  });

  it('falls back to the page for unknown or unavailable sub-topics', () => {
    expect(at('#/settings/unknown')).toBe('settings');
    expect(at('#/insights/whatever')).toBe('pump');
    expect(at('#/settings/heating', () => false)).toBe('settings');
    expect(at('#/status/holds', (id) => id !== 'activity/holds')).toBe('activity');
    expect(at('#/advanced/data', (id) => id !== 'system/data')).toBe('system');
  });

  it('lists every topic once and knows their pages, files and links', () => {
    expect(new Set(HELP_TOPICS).size).toBe(HELP_TOPICS.length);
    expect(HELP_TOPICS).toHaveLength(32);
    expect(isHelpTopic('settings/pump-duty')).toBe(true);
    expect(isHelpTopic('toString')).toBe(false);
    expect(pageTopic('settings/pump-duty')).toBe('settings');
    expect(topicFile('settings/pump-duty')).toBe('settings-pump-duty');
    const secondary = ['settings/emitter', 'settings/pump-duty', 'settings/ha', 'settings/weather'];
    for (const id of HELP_TOPICS.filter(isPageTopic)) {
      const href = hrefFor(id);
      expect(href !== null && isAppRoute(href), id).toBe(true);
      if (!secondary.includes(id)) expect(topicFor(parseLocation(href ?? '')), id).toBe(id);
    }
    expect(hrefFor('settings/emitter')).toBe('#/settings/heating');
    expect(hrefFor('settings/pump-duty')).toBe('#/settings/protection');
    expect(hrefFor('settings/ha')).toBe('#/settings/connections');
    expect(hrefFor('settings/weather')).toBe('#/settings/house');
  });

  it('keeps the guides first and off the page routes', () => {
    expect(HELP_TOPICS.slice(0, 3)).toEqual(['start', 'switching', 'home']);
    for (const id of ['start', 'switching'] as const) {
      expect(isHelpTopic(id)).toBe(true);
      expect(isPageTopic(id)).toBe(false);
      expect(hrefFor(id)).toBeNull();
      expect(isAppRoute(`#/${id}`)).toBe(false);
      expect(at(`#/${id}`)).toBe('home');
    }
    expect(isPageTopic('settings/stove')).toBe(true);
    expect(isAppRoute('#/settings/stove')).toBe(true);
  });

  it('accepts only in-app routes as links', () => {
    expect(isAppRoute('#/insights/pump')).toBe(true);
    expect(isAppRoute('#/status/alarms')).toBe(true);
    expect(isAppRoute('#/insights/why?range=7d')).toBe(true);
    expect(isAppRoute('#/advanced/golive')).toBe(true);
    expect(isAppRoute('#/setup')).toBe(true);
    expect(isAppRoute('#/pump')).toBe(false);
    expect(isAppRoute('#/system/signals')).toBe(false);
    expect(isAppRoute('#/home/x')).toBe(false);
    expect(isAppRoute('#/nowhere')).toBe(false);
    expect(isAppRoute('#/settings/bogus')).toBe(false);
    expect(isAppRoute('#/settings/curve')).toBe(false);
    expect(isAppRoute('#/settings/heating?field=control_curve')).toBe(true);
    expect(isAppRoute('#/dev-charts')).toBe(false);
    expect(isAppRoute('#/insights/pump/b')).toBe(false);
    expect(isAppRoute('https://example.com')).toBe(false);
    expect(isAppRoute('javascript:alert(1)')).toBe(false);
  });

  it('splits data-help targets into topic and section', () => {
    expect(splitTarget('settings/pump-duty.max-speed')).toEqual({
      topic: 'settings/pump-duty',
      section: 'max-speed',
    });
    expect(splitTarget('home.rooms')).toEqual({ topic: 'home', section: 'rooms' });
    expect(splitTarget('nope.rooms')).toEqual({ topic: null, section: 'rooms' });
    expect(splitTarget('rooms')).toEqual({ topic: null, section: 'rooms' });
  });
});
