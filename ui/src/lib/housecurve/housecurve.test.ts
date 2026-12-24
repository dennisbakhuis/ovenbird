import { describe, expect, it } from 'vitest';
import { houseCurveWater, makeHouseCurve } from '$mock/housecurve';
import {
  backtestSummary,
  candidateShiftAt,
  canApprove,
  canRollback,
  curveSegments,
  groupLossDays,
  nowIndex,
  paramsBySource,
  valueAtOutside,
} from './housecurve';

const NOW = Date.parse('2026-12-24T12:00:00Z');

describe('curveSegments', () => {
  it('splits a curve at the measured range and shares the border points', () => {
    const outside = [-2, -1, 0, 1, 2, 3];
    const segments = curveSegments(outside, [10, 9, 8, 7, 6, 5], [0, 2]);
    expect(segments.map((s) => s.extrapolated)).toEqual([true, false, true]);
    expect(segments[0]?.points).toEqual([
      [-2, 10],
      [-1, 9],
    ]);
    expect(segments[1]?.points[0]).toEqual([-1, 9]);
    expect(segments[2]?.points[0]).toEqual([2, 6]);
  });

  it('skips null values', () => {
    expect(curveSegments([0, 1], [null, 3], [0, 5])[0]?.points).toEqual([[1, 3]]);
  });
});

describe('derivations over the mock scenarios', () => {
  it('approves only a credible candidate that is not active', () => {
    expect(canApprove(makeHouseCurve(NOW, 'off', 'off', 'a'))).toBe(true);
    expect(canApprove(makeHouseCurve(NOW, 'on', 'on', 'a'))).toBe(false);
    expect(canApprove(makeHouseCurve(NOW, 'candidate-pending', 'on', 'a'))).toBe(true);
  });

  it('rolls back only with a previous approved set', () => {
    expect(canRollback(makeHouseCurve(NOW, 'on', 'on', 'b'))).toBe(true);
    expect(canRollback(makeHouseCurve(NOW, 'off', 'off', 'b'))).toBe(false);
  });

  it('interpolates a curve at an outside temperature and gives the candidate shift', () => {
    const data = makeHouseCurve(NOW, 'candidate-pending', 'on', 'c');
    const active = data.curves.active as number[];
    expect(valueAtOutside(data.curves, active, 0)).toBe(active[10]);
    expect(valueAtOutside(data.curves, active, 99)).toBeNull();
    const shift = candidateShiftAt(data.curves, 0);
    expect(shift?.shiftK).toBeCloseTo((shift?.candidate ?? 0) - (shift?.active ?? 0));
  });

  it('groups days by source and keeps excluded days apart', () => {
    const groups = groupLossDays(makeHouseCurve(NOW, 'on', 'on', 'd').loss.points);
    expect(groups.excluded.every((d) => d.excluded !== null)).toBe(true);
    expect(groups.used.ovenbird.length + groups.used.shadow.length).toBeGreaterThan(0);
  });

  it('lists the figures of each source', () => {
    const params = makeHouseCurve(NOW, 'on', 'on', 'e').active!;
    expect(paramsBySource(params, 'prior')).toContain('c_cycle');
    expect(paramsBySource(params, 'fit_ovenbird')).toEqual(['k']);
  });
});

describe('backtestSummary and nowIndex', () => {
  it('summarises the error of the asked water temperature', () => {
    const summary = backtestSummary([
      { date: 'a', asked_c: 31.5, held_c: 31, error_k: 0.5 },
      { date: 'b', asked_c: 30.5, held_c: 31, error_k: -0.5 },
    ]);
    expect(summary).toEqual({ days: 2, meanAbsK: 0.5, biasK: 0, worstK: 0.5 });
    expect(backtestSummary([])).toBeNull();
  });

  it('finds the hour that holds now', () => {
    const hours = [0, 1, 2].map((i) => ({ at: new Date(NOW + i * 3_600_000).toISOString() }));
    expect(nowIndex(hours as never, NOW + 1_800_000)).toBe(0);
    expect(nowIndex(hours as never, NOW + 3_700_000)).toBe(1);
    expect(nowIndex(hours as never, NOW + 9 * 3_600_000)).toBe(-1);
  });
});

describe('the contract formula in the mock', () => {
  it('has no heat need above the balance point and fades the cycling extra with load', () => {
    const params = makeHouseCurve(NOW, 'on', 'on', 'f').active!;
    expect(houseCurveWater(params, 21, 21).q).toBe(0);
    const cold = houseCurveWater(params, 21, -5);
    const mild = houseCurveWater(params, 21, 12);
    expect(cold.cycling).toBe(0);
    expect(mild.cycling).toBeGreaterThan(0);
    expect(cold.water).toBeGreaterThan(mild.water);
  });
});
