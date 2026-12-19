import { describe, expect, it } from 'vitest';
import type { History } from '$lib/core/types';
import { boardSeries, offlineTotals, readsTone } from './board';

const at = (hour: number) => new Date(Date.UTC(2026, 11, 1, hour)).toISOString();

function history(series: Record<string, [number, number][]>): History {
  return {
    from: at(0),
    to: at(10),
    step: 3600,
    series: Object.fromEntries(
      Object.entries(series).map(([id, points]) => [
        id,
        { unit: null, points: points.map(([hour, value]) => [at(hour), value]) },
      ]),
    ),
  } as unknown as History;
}

describe('boardSeries', () => {
  it('derives the error percentage and reconnects from counter differences', () => {
    const result = boardSeries(
      history({
        'heishamon/total_reads': [
          [0, 1000],
          [1, 2000],
          [2, 3000],
        ],
        'heishamon/good_reads': [
          [0, 1000],
          [1, 1900],
          [2, 2800],
        ],
        'heishamon/mqtt_reconnects': [
          [0, 3],
          [1, 3],
          [2, 8],
        ],
      }),
    );
    expect(result.errorPct.map(([, value]) => value)).toEqual([10, 10]);
    expect(result.reconnects.map(([, value]) => value)).toEqual([0, 5]);
    expect(result.restarts).toEqual([]);
  });

  it('marks a counter going down as a restart and skips that step', () => {
    const result = boardSeries(
      history({
        'heishamon/total_reads': [
          [0, 5000],
          [1, 200],
          [2, 1200],
        ],
        'heishamon/good_reads': [
          [0, 5000],
          [1, 200],
          [2, 1200],
        ],
        'heishamon/mqtt_reconnects': [
          [0, 9],
          [1, 0],
          [2, 1],
        ],
      }),
    );
    expect(result.restarts).toEqual([Date.UTC(2026, 11, 1, 1)]);
    expect(result.errorPct.map(([, value]) => value)).toEqual([0]);
    expect(result.reconnects.map(([, value]) => value)).toEqual([1]);
  });

  it('drops the wifi value of a wired board', () => {
    const result = boardSeries(
      history({
        'heishamon/wifi_pct': [
          [0, -1],
          [1, 64],
        ],
      }),
    );
    expect(result.wifi.map(([, value]) => value)).toEqual([64]);
  });

  it('is empty without history', () => {
    const result = boardSeries(history({}));
    expect(result.errorPct).toEqual([]);
    expect(result.heap).toEqual([]);
  });
});

describe('summaries', () => {
  it('counts offline notices today and in total', () => {
    expect(offlineTotals([{ count: 2 }, { count: 0 }, { count: 1 }])).toEqual({
      today: 1,
      total: 3,
    });
    expect(offlineTotals([])).toEqual({ today: 0, total: 0 });
  });

  it('judges the read-error rate against the limit', () => {
    const reads = { window_s: 3600, reads: 100, error_pct: 7, kinds: {} };
    expect(readsTone(reads, 5)).toBe('warn');
    expect(readsTone({ ...reads, error_pct: 1 }, 5)).toBe('good');
    expect(readsTone(null, 5)).toBe('neutral');
  });
});
