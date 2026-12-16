import { describe, expect, it } from 'vitest';
import { buildSpans, quietIntervals } from './spans';

const LABELS = { boost: 'Boost', away: 'Away', quiet: 'Quiet hours' };
const HOUR = 3_600_000;

describe('quietIntervals', () => {
  it('turns a window across midnight into the intervals that touch the chart', () => {
    const from = Date.parse('2026-11-15T12:00:00Z');
    const to = Date.parse('2026-11-16T12:00:00Z');
    const out = quietIntervals([{ start: '22:00', end: '07:00', level: 2 }], 'UTC', from, to);
    expect(out.map((i) => [new Date(i.from).toISOString(), new Date(i.to).toISOString()])).toEqual([
      ['2026-11-15T22:00:00.000Z', '2026-11-16T07:00:00.000Z'],
    ]);
  });

  it('reads the clock times in the service time zone', () => {
    const from = Date.parse('2026-11-15T00:00:00Z');
    const to = Date.parse('2026-11-16T00:00:00Z');
    const out = quietIntervals(
      [{ start: '22:00', end: '23:00', level: 1 }],
      'Europe/Amsterdam',
      from,
      to,
    );
    expect(out.map((i) => new Date(i.from).toISOString())).toContain('2026-11-15T21:00:00.000Z');
  });

  it('ignores malformed and empty windows', () => {
    const out = quietIntervals(
      [
        { start: 'x', end: '07:00', level: 1 },
        { start: '08:00', end: '08:00', level: 1 },
      ],
      'UTC',
      0,
      48 * HOUR,
    );
    expect(out).toEqual([]);
  });

  it('falls back to the browser zone for an unknown zone', () => {
    expect(
      quietIntervals([{ start: '00:00', end: '23:00', level: 1 }], 'Mars/Base', 0, 24 * HOUR)
        .length,
    ).toBeGreaterThan(0);
  });
});

describe('buildSpans', () => {
  const from = Date.parse('2026-11-15T00:00:00Z');
  const to = Date.parse('2026-11-16T00:00:00Z');

  it('clips a running boost and away to the window and labels them with their times', () => {
    const spans = buildSpans({
      boost: { active: true, from: '2026-11-15T10:00:00Z', until: '2026-11-15T14:00:00Z' },
      away: { active: true, from: '2026-11-14T10:00:00Z', until: '2026-11-17T10:00:00Z' },
      quiet: null,
      from,
      to,
      labels: LABELS,
      clock: (ms) => new Date(ms).toISOString().slice(11, 16),
    });
    const boost = spans.find((s) => s.kind === 'boost');
    const away = spans.find((s) => s.kind === 'away');
    expect(boost).toMatchObject({
      from: Date.parse('2026-11-15T10:00:00Z'),
      label: 'Boost 10:00–14:00',
    });
    expect(away).toMatchObject({ from, to });
  });

  it('draws nothing for inactive requests and for requests outside the window', () => {
    expect(
      buildSpans({
        boost: { active: false, from: null, until: null },
        away: { active: true, from: '2026-11-10T00:00:00Z', until: '2026-11-11T00:00:00Z' },
        quiet: null,
        from,
        to,
        labels: LABELS,
      }),
    ).toEqual([]);
  });

  it('dots the quiet hours and keeps them inside the window', () => {
    const spans = buildSpans({
      boost: null,
      away: null,
      quiet: { windows: [{ start: '22:00', end: '07:00', level: 2 }], zone: 'UTC' },
      from,
      to,
      labels: LABELS,
    });
    expect(spans.every((s) => s.kind === 'quiet' && s.pattern === 'dots')).toBe(true);
    expect(spans).toHaveLength(2);
    expect(spans[0]).toMatchObject({ from, to: Date.parse('2026-11-15T07:00:00Z') });
    expect(spans[1]).toMatchObject({ from: Date.parse('2026-11-15T22:00:00Z'), to });
  });
});
