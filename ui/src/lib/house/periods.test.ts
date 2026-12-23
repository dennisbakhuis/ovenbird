import { describe, expect, it, vi } from 'vitest';
import { makePeriods } from '$mock/periods';
import {
  chartPeriods,
  curvePoints,
  curveTime,
  fetchPeriods,
  figureBars,
  hasGrid,
  hddBars,
  heatFit,
  normalDelta,
  shortLabel,
  tableLabel,
  type InsightPeriods,
  type PeriodPoint,
  type PeriodRow,
} from './periods';

const NOW = Date.parse('2026-11-15T14:00:00');
const body = (by: 'month' | 'year' | 'season', grid = false) =>
  makePeriods(by, NOW, grid) as unknown as InsightPeriods;

describe('mock periods', () => {
  it('builds months with archive-only history and a normal', () => {
    const data = body('month');
    expect(data.periods.length).toBeGreaterThan(20);
    const first = data.periods[0] as PeriodRow;
    expect(first.heat_kwh).toBeNull();
    expect(first.hdd).not.toBeNull();
    expect(first.archive_days).toBeGreaterThan(0);
    const last = data.periods.at(-1) as PeriodRow;
    expect(last.partial).toBe(true);
    expect(last.cop).toBeGreaterThan(2);
    expect(data.curves.map((c) => c.id)).toHaveLength(2);
  });

  it('gives a seasonal COP only for seasons', () => {
    expect(body('season').periods.every((p) => p.scop === null || p.scop === p.cop)).toBe(true);
    expect(body('month').periods.every((p) => p.scop === null)).toBe(true);
  });
});

describe('chart helpers', () => {
  const periods = body('month').periods;

  it('limits the month view to thirteen bars', () => {
    const shown = chartPeriods(periods, 'month');
    expect(shown.length).toBeLessThanOrEqual(13);
    expect(shown.length).toBeGreaterThan(0);
    expect(chartPeriods(body('year').periods, 'year')).toEqual(body('year').periods);
  });

  it('keeps archive-only months in the degree-days chart', () => {
    const recent = periods.filter((p) => p.heat_kwh !== null).slice(-3);
    const archiveOnly = recent.map((p) => ({
      ...p,
      heat_kwh: null,
      electric_kwh: null,
      cop: null,
      hdd: 300,
    }));
    const rows = [...archiveOnly, ...recent];
    expect(chartPeriods(rows, 'month')).toEqual(recent);
    expect(chartPeriods(rows, 'month', (p) => p.hdd !== null)).toEqual(rows);
  });

  it('starts the month view at the first month with measured energy', () => {
    const row = (id: string, heat: number | null) =>
      ({ ...periods[0], id, heat_kwh: heat, electric_kwh: heat, cop: null }) as PeriodRow;
    const rows = [row('a', null), row('b', null), row('c', 5), row('d', 6)];
    expect(chartPeriods(rows, 'month').map((p) => p.id)).toEqual(['c', 'd']);
    expect(chartPeriods([row('a', null)], 'month')).toHaveLength(1);
  });

  it('labels months short and keeps year and season labels', () => {
    const month = periods.at(-1) as PeriodRow;
    expect(shortLabel(month, 'month', 'en')).toMatch(/Nov/);
    expect(shortLabel(month, 'month', 'nl')).toMatch(/nov/i);
    expect(shortLabel({ ...month, label: '2026/27' }, 'season', 'en')).toBe('2026/27');
  });

  it('draws a missing figure as a gap and notes a partial period', () => {
    const items = figureBars(periods, 'month', 'en', (p) => p.cop);
    expect(items[0]?.value).toBeNull();
    expect(items.at(-1)?.note).toBe('partial');
  });

  it('puts the normal next to each degree day bar that has one', () => {
    const items = hddBars(periods.slice(-2), 'month', 'en', 'normal', { hdd: 'a', normal: 'b' });
    expect(items).toHaveLength(4);
    expect(items[1]?.label).toContain('normal');
    expect(items[1]?.color).toBe('b');
    const without = hddBars(
      [{ ...(periods.at(-1) as PeriodRow), hdd_normal: null }],
      'month',
      'en',
      'n',
      {
        hdd: 'a',
        normal: 'b',
      },
    );
    expect(without).toHaveLength(1);
  });

  it('computes the difference to the normal', () => {
    const base = periods.at(-1) as PeriodRow;
    expect(normalDelta({ ...base, hdd: 110, hdd_normal: 100 })).toBeCloseTo(10);
    expect(normalDelta({ ...base, hdd: 90, hdd_normal: null })).toBeNull();
  });

  it('detects grid figures', () => {
    expect(hasGrid(periods)).toBe(false);
    expect(hasGrid(body('month', true).periods)).toBe(true);
  });
});

describe('heat against degree days', () => {
  const point = (hdd: number, heat: number): PeriodPoint => ({
    date: '2026-01-01',
    season: '2026-27',
    hdd,
    heat_kwh: heat,
    electric_kwh: null,
    outside_mean_c: 18 - hdd,
  });

  it('fits a line through the days', () => {
    const fit = heatFit([point(0, 6), point(5, 28), point(10, 50), point(15, 72), point(20, 94)]);
    expect(fit?.slope).toBeCloseTo(4.4);
    expect(fit?.intercept).toBeCloseTo(6);
  });

  it('gives no fit for few days or no spread', () => {
    expect(heatFit([point(1, 2)])).toBeNull();
    expect(heatFit(Array.from({ length: 6 }, () => point(5, 20)))).toBeNull();
  });
});

describe('season curves', () => {
  it('puts both seasons on one August-based axis', () => {
    const [previous, current] = body('season').curves;
    const a = curvePoints(previous!, 1);
    const b = curvePoints(current!, 2);
    expect(a[0]?.[0]).toBe(curveTime(0));
    expect(b[0]?.[0]).toBe(curveTime(0));
    expect(a.length).toBeGreaterThan(300);
    expect((b.at(-1) as [number, number])[1]).toBeGreaterThan(0);
  });
});

describe('fetchPeriods', () => {
  it('asks for the view and returns the document', async () => {
    const data = body('year');
    const spy = vi.fn(async () => new Response(JSON.stringify(data)));
    vi.stubGlobal('fetch', spy);
    const result = await fetchPeriods('year');
    expect(result).toEqual({ kind: 'ok', data });
    expect(String((spy.mock.calls[0] as unknown[])[0])).toBe('api/v1/insight/periods?by=year');
    vi.unstubAllGlobals();
  });

  it('reports a 404 as missing and throws on other failures', async () => {
    vi.stubGlobal('fetch', async () => new Response('{}', { status: 404 }));
    expect(await fetchPeriods('month')).toEqual({ kind: 'missing' });
    vi.stubGlobal('fetch', async () => new Response('{}', { status: 500 }));
    await expect(fetchPeriods('month')).rejects.toThrow('HTTP 500');
    vi.stubGlobal('fetch', async () => new Response('{"days":[]}'));
    await expect(fetchPeriods('month')).rejects.toThrow();
    vi.unstubAllGlobals();
  });
});

describe('table labels', () => {
  const month = body('month').periods.at(-1) as PeriodRow;

  it('writes months out in the UI language and seasons with an en dash', () => {
    expect(tableLabel(month, 'month', 'en')).toBe('November 2026');
    expect(tableLabel(month, 'month', 'nl')).toBe('november 2026');
    expect(tableLabel({ ...month, id: '2026-27', label: '2026/27' }, 'season', 'nl')).toBe(
      '2026–27',
    );
    expect(tableLabel({ ...month, id: '2026' }, 'year', 'en')).toBe('2026');
  });

  it('keeps the axis text of the normal bars empty', () => {
    const items = hddBars(body('season').periods.slice(-1), 'season', 'en', 'normal', {
      hdd: 'a',
      normal: 'b',
    });
    expect(items.map((i) => i.tick)).toEqual([undefined, '']);
  });
});
