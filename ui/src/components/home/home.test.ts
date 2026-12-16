// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Alarm, ForecastPoint } from '$lib/core/types';
import type { ControlStore } from '$lib/core/control.svelte';
import type { LiveStore } from '$lib/core/live.svelte';
import type { InsightDay } from '$lib/house/insight';
import { makeInsightDaily } from '$mock/insight';
import EnergyToday from './EnergyToday.svelte';
import ForecastRibbon from './ForecastRibbon.svelte';
import HomeHero from './HomeHero.svelte';
import PumpCard from './PumpCard.svelte';
import QuickActions from './QuickActions.svelte';
import type { PumpState } from '$lib/pump/pumpState';

globalThis.ResizeObserver ??= class {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
};

afterEach(cleanup);

const NOW = Date.parse('2026-11-15T12:00:00Z');
const alarm = (severity: Alarm['severity']): Alarm => ({
  code: 'flow_low',
  severity,
  message: 'flow',
  since: '2026-11-15T11:00:00Z',
  detail: {},
});

const live = {
  clock: NOW,
  serviceNow: () => NOW,
  now: NOW,
  snapshot: null,
} as unknown as LiveStore;
const store = (control: Record<string, unknown> = {}): ControlStore =>
  ({
    control: { alarms: [], ...control },
    config: null,
    decision: null,
    loaded: true,
  }) as unknown as ControlStore;

const room = {
  value: 20.6,
  target: 21,
  halfBand: 0.5,
  trend: 0,
  fresh: true,
  changedAgoS: 7200,
  configured: true,
};

describe('HomeHero', () => {
  const hero = (props: Record<string, unknown> = {}, control: Record<string, unknown> = {}) =>
    render(HomeHero, {
      props: {
        verdict: { kind: 'ok', tone: 'good', attention: null },
        clock: NOW,
        ctl: store(control),
        live,
        ...room,
        ...props,
      },
    });

  it('says the house is at temperature with the room, the goal and tonight, and no link', () => {
    hero({ tonight: 'Tonight: down to −1 °C outside. Heating continues.' });
    expect(screen.getByTestId('verdict-text').textContent).toBe('The house is at temperature');
    expect(screen.getByTestId('room-value').textContent).toContain('20.6');
    expect(screen.getByTestId('room-target').textContent).toContain('21');
    expect(screen.getByTestId('tonight').textContent).toContain('−1 °C');
    expect(screen.queryByTestId('verdict-link')).toBeNull();
    expect(screen.getByRole('status')).toBeTruthy();
    expect(screen.getByText(/Sensor ok/)).toBeTruthy();
  });

  it('is an alert for a critical alarm and names it, linking to Status', () => {
    hero({
      verdict: {
        kind: 'attention',
        tone: 'bad',
        attention: { kind: 'alarm', code: alarm('critical').code, more: 1, critical: true },
      },
    });
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(screen.getByTestId('verdict-text').textContent).toMatch(
      /^Needs attention: .+ and 1 more$/,
    );
    expect(screen.getByTestId('verdict-link').getAttribute('href')).toBe('#/status');
  });

  it('points a hold to the holds tab', () => {
    hero({
      verdict: {
        kind: 'attention',
        tone: 'warn',
        attention: { kind: 'held', reason: null, until: null, latched: true },
      },
    });
    expect(screen.getByTestId('verdict-link').getAttribute('href')).toBe('#/status/holds');
  });

  it('says the value is trusted less below full authority, with a link to Why', () => {
    hero({ trust: 'reduced', authority: 0.4, changedAgoS: 166 * 86400 });
    const line = screen.getByTestId('room-trust');
    expect(line.textContent).toContain('ovenbird trusts it less (40 %)');
    expect(line.querySelector('a')?.getAttribute('href')).toBe('#/insights/why');
  });

  it('warns that the room value is not trusted at zero authority', () => {
    hero({ trust: 'untrusted', authority: 0 });
    const line = screen.getByTestId('room-trust');
    expect(line.textContent).toContain('Room value not trusted');
    expect(line.classList.contains('warn')).toBe(true);
  });

  it('explains a missing room sensor', () => {
    hero({
      value: null,
      target: null,
      trend: null,
      fresh: false,
      changedAgoS: null,
      configured: false,
    });
    expect(screen.getByText('No room sensor is configured')).toBeTruthy();
  });

  it.each([
    ['paused', { mode: 'auto', paused: true }, 'hero-state-paused'],
    ['shadow', { mode: 'shadow' }, 'hero-state-shadow'],
    ['off', { mode: 'off' }, 'hero-state-off'],
  ])('never keeps the green tone while %s, and says the mode', (_name, control, state) => {
    const view = hero({}, control);
    expect(view.container.querySelector('.hero')?.classList.contains('tone-info')).toBe(true);
    expect(view.container.querySelector('.hero')?.classList.contains('tone-good')).toBe(false);
    expect(screen.getByTestId(state)).toBeTruthy();
  });

  it('keeps the green tone and no empty state list while ovenbird controls', () => {
    const view = hero({}, { mode: 'auto', paused: false });
    expect(view.container.querySelector('.hero')?.classList.contains('tone-good')).toBe(true);
    expect(screen.queryByTestId('hero-states')).toBeNull();
  });

  it('shows summer, away, boost and paused as states of the card', () => {
    hero(
      {},
      {
        paused: true,
        mode: 'auto',
        summer: { enabled: true, active: true, warming_up: false, mean_c: 19.4 },
        away: { enabled: true, active: true, phase: 'away', until: '2026-11-20T12:00:00Z' },
        boost: {
          enabled: true,
          active: true,
          shift_k: 1,
          request: { offset_k: 1, until: '2026-11-15T14:00:00Z' },
        },
      },
    );
    expect(screen.getByTestId('hero-state-paused')).toBeTruthy();
    expect(screen.getByTestId('home-summer').textContent).toContain('19.4');
    expect(screen.getByTestId('hero-state-away').textContent).toContain('Away until');
    expect(screen.getByTestId('hero-state-boost').textContent).toContain('+1 K');
  });
});

describe('QuickActions', () => {
  it('greys a switched-off feature with a Turn on link to its switch', () => {
    render(QuickActions, {
      props: {
        ctl: store({
          boost: { enabled: false, active: false },
          away: { enabled: true, active: false, phase: null },
          stove: { enabled: false, active: false },
        }),
        live,
        oncomfort: () => undefined,
      },
    });
    const boost = screen.getByTestId('quick-boost-off');
    expect(boost.textContent).toContain('Turn on');
    expect(boost.getAttribute('href')).toContain('field=control_boost_enabled');
    expect(screen.getByTestId('quick-stove-off').getAttribute('href')).toContain(
      'field=control_stove_enabled',
    );
    expect(screen.queryByTestId('quick-away-off')).toBeNull();
    expect(screen.getByTestId('home-away-toggle')).toBeTruthy();
    expect(screen.queryByTestId('home-boost-toggle')).toBeNull();
  });

  it('asks before pausing', async () => {
    const pause = vi.fn(async () => null);
    const ctl = {
      ...store({ mode: 'auto', paused: false }),
      pause,
    } as unknown as ControlStore;
    render(QuickActions, { props: { ctl, live, oncomfort: () => undefined } });
    await fireEvent.click(screen.getByTestId('quick-pause'));
    expect(pause).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByTestId('quick-confirm-yes'));
    expect(pause).toHaveBeenCalledOnce();
  });

  it('steps the comfort goal with the − and + buttons', async () => {
    const steps: number[] = [];
    const ctl = {
      ...store(),
      config: { fields: {}, mode: { effective: 'auto', paused: false } },
    } as unknown as ControlStore;
    render(QuickActions, { props: { ctl, live, oncomfort: (delta: number) => steps.push(delta) } });
    await fireEvent.click(screen.getByTestId('quick-cooler'));
    await fireEvent.click(screen.getByTestId('quick-warmer'));
    expect(steps).toEqual([-0.5, 0.5]);
  });
});

describe('ForecastRibbon', () => {
  const hourly = (n: number): ForecastPoint[] =>
    Array.from({ length: n }, (_, i): ForecastPoint => [
      new Date(NOW + i * 3_600_000).toISOString(),
      i - 2,
      i === 3 ? 400 : 0,
      40,
      3,
    ]);

  it('shows 24 hours, tinted, with the temperature range and a table', async () => {
    render(ForecastRibbon, { forecast: hourly(30), off: false, nowMs: NOW });
    expect(screen.getAllByTestId('ribbon-hour')).toHaveLength(24);
    expect(screen.getByTestId('forecast-strip').getAttribute('aria-label')).toBe(
      'Next 24 hours, −2 to 21 °C',
    );
    await fireEvent.click(screen.getByTestId('ribbon-table-toggle'));
    expect(screen.getByTestId('ribbon-table').querySelectorAll('tbody tr')).toHaveLength(24);
  });

  it('points to the weather settings when the forecast is off', () => {
    render(ForecastRibbon, { forecast: null, off: true, nowMs: NOW });
    expect(screen.getByTestId('forecast-off').querySelector('a')?.getAttribute('href')).toBe(
      '#/settings/house?field=weather_enabled',
    );
  });

  it('shows nothing while the forecast is loading', () => {
    render(ForecastRibbon, { forecast: null, off: false, nowMs: NOW });
    expect(screen.queryByTestId('forecast-ribbon')).toBeNull();
    expect(screen.queryByTestId('forecast-off')).toBeNull();
  });
});

describe('EnergyToday', () => {
  const days = makeInsightDaily(7, NOW).days as InsightDay[];

  it('shows today against yesterday and seven bars, linking to Insights', () => {
    render(EnergyToday, {
      electricKwh: 9.6,
      heatKwh: 39,
      incomplete: false,
      yesterdayKwh: 8,
      days,
    });
    expect(screen.getByTestId('tile-energy').textContent).toContain('9.6');
    expect(screen.getByTestId('tile-energy-yesterday').textContent).toBe('yesterday 8');
    expect(screen.getByTestId('home-energy-week').querySelectorAll('[data-bar]')).toHaveLength(7);
    expect(screen.getByTestId('home-energy').querySelector('a[href="#/insights"]')).not.toBeNull();
  });

  it('says the data is incomplete and drops the comparison', () => {
    render(EnergyToday, {
      electricKwh: 1.2,
      heatKwh: 4,
      incomplete: true,
      yesterdayKwh: null,
      days: [],
    });
    expect(screen.getByTestId('tile-energy').textContent).toContain('Incomplete data');
    expect(screen.queryByTestId('tile-energy-yesterday')).toBeNull();
    expect(screen.queryByTestId('home-energy-week')).toBeNull();
  });
});

describe('PumpCard defrost', () => {
  const card = (state: PumpState) =>
    render(PumpCard, {
      state,
      electricW: 1200,
      heatW: null,
      inletC: 25.5,
      outletC: 22,
      flowLpm: 0,
    });

  it('appends the deice mode and explains it', () => {
    card({ kind: 'defrost', frequencyHz: 86, quiet: false, deice: 2 });
    const pill = screen.getByTestId('pump-state').querySelector('.pill');
    expect(pill?.textContent?.trim()).toBe('Defrosting · mode 2');
    expect(pill?.getAttribute('title')).toBe(
      'Defrosting · mode 2 (hot gas, water pump off by design)',
    );
    expect(screen.getByTestId('pump-deice').textContent?.trim()).toBe(
      'Mode 2: hot gas, the water pump is off by design.',
    );
  });

  it('names mode 1 as a reverse cycle with the water pump running', () => {
    card({ kind: 'defrost', frequencyHz: 60, quiet: false, deice: 1 });
    expect(screen.getByTestId('pump-state').querySelector('.pill')?.getAttribute('title')).toBe(
      'Defrosting · mode 1 (reverse cycle, water pump running)',
    );
  });

  it('keeps the plain text for an unknown model', () => {
    card({ kind: 'defrost', frequencyHz: 86, quiet: false, deice: null });
    const pill = screen.getByTestId('pump-state').querySelector('.pill');
    expect(pill?.textContent?.trim()).toBe('Defrosting');
    expect(pill?.hasAttribute('title')).toBe(false);
    expect(screen.queryByTestId('pump-deice')).toBeNull();
  });
});
