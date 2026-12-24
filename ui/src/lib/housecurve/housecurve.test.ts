import { describe, expect, it } from 'vitest';
import { initialConfigState, validate } from '$mock/config';
import { makeDecision } from '$mock/decisions';
import {
  HOUSE_CURVE_ON_LOCKED as MOCK_ON_LOCKED,
  houseCurveWater,
  makeHouseCurve,
  makeHouseCurveForecast,
  requestRefit,
  withHouseCurveDecision,
} from '$mock/housecurve';
import { ApiError } from '$lib/core/api';
import {
  HOUSE_CURVE_ON_LOCKED,
  actionFailureKey,
  approvalShiftAt,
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

  it('compares the first approval with the configured curve', () => {
    const first = makeHouseCurve(NOW, 'off', 'off', 'c2');
    expect(first.active).toBeNull();
    const shift = approvalShiftAt(first.curves, 0);
    expect(shift?.against).toBe('configured');
    expect(shift?.from).toBe(first.curves.configured[10]);
    expect(shift?.to).toBe((first.curves.candidate as number[])[10]);
    const later = approvalShiftAt(makeHouseCurve(NOW, 'candidate-pending', 'on', 'c3').curves, 0);
    expect(later?.against).toBe('active');
    expect(approvalShiftAt(makeHouseCurve(NOW, 'on', 'on', 'c4').curves, 0)).toBeNull();
  });

  it('gives a configuration race its own message', () => {
    const raced = new ApiError('x', 409, { detail: 'changed', code: 'config_changed', version: 4 });
    expect(actionFailureKey(raced, 'actionFailed')).toBe('hcConfigChanged');
    const stale = new ApiError('x', 409, { detail: 'not pending', candidate_id: 'c' });
    expect(actionFailureKey(stale, 'actionFailed')).toBe('hcConflict');
    expect(actionFailureKey(new ApiError('x', 500), 'actionFailed')).toBe('actionFailed');
  });

  it('marks parameters edited by hand without the candidate bands', () => {
    const active = makeHouseCurve(NOW, 'edited', 'on', 'c5').active;
    expect(active?.edited).toBe(true);
    expect(active?.bands.h).toBeNull();
    expect(makeHouseCurve(NOW, 'on', 'on', 'c6').active?.edited).toBe(false);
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
    expect(cold.cycling).toBe(params.c_full_k);
    expect(mild.cycling).toBeGreaterThan(cold.cycling);
    expect(cold.water).toBeGreaterThan(mild.water);
  });
});

const CORE_RECORD_KEYS = [
  'house_curve_mode',
  'house_curve_applied',
  'house_curve_fallback',
  'house_curve_c',
  'house_curve_water_c',
  'house_curve_clamp',
  'house_curve_clamp_basis',
  'house_curve_configured_c',
  'house_curve_configured_measured_c',
  'house_curve_target_c',
  'house_curve_room_target_c',
  'house_curve_outside_c',
  'house_curve_outside_source',
  'house_curve_forecast_issued_ts',
  'house_curve_sun_wm2',
  'house_curve_q_w',
  'house_curve_sun_w',
  'house_curve_flow_lpm',
  'house_curve_flow_source',
  'house_curve_flow_w_per_k',
  'house_curve_k_s_w_per_k',
  'house_curve_floor_k',
  'house_curve_cycling_k',
  'house_curve_candidate_id',
];

describe('the mock mirrors the service', () => {
  it('records the keys the controller writes (house_curve_entries)', () => {
    const decision = withHouseCurveDecision(makeDecision(NOW, NOW), 'on', 'on', {}, 'g', NOW);
    const keys = Object.keys(decision.record.controller_state).filter((k) =>
      k.startsWith('house_curve_'),
    );
    expect(keys.sort()).toEqual([...CORE_RECORD_KEYS].sort());
    expect(decision.record.controller_state['house_curve_applied']).toBe(true);
  });

  it('falls back without approved parameters and on a stale forecast uses the measured value', () => {
    const none = withHouseCurveDecision(makeDecision(NOW, NOW), 'collecting', 'on', {}, 'h', NOW);
    expect(none.record.controller_state['house_curve_fallback']).toBe('no_params');
    const stale = withHouseCurveDecision(
      makeDecision(NOW, NOW),
      'fallback-stale-forecast',
      'on',
      {},
      'h',
      NOW,
    );
    expect(stale.record.controller_state['house_curve_outside_source']).toBe('measured');
    expect(stale.record.controller_state['outside_effective_reason']).toBe('forecast_stale');
    expect(makeHouseCurve(NOW, 'collecting', 'on', 'h').why_not).toContain(
      'no_approved_parameters',
    );
  });

  it('gives the forecast 24 hours back and the hours asked ahead', () => {
    const body = makeHouseCurveForecast(NOW, 'on', 6, 'i');
    expect(body.hours).toHaveLength(24 + 6);
    expect(body.parameters).toBe('active');
    expect(body.hours.filter((h) => Date.parse(h.at) <= NOW)).toHaveLength(24);
    expect(makeHouseCurveForecast(NOW, 'collecting', 3, 'i').parameters).toBeNull();
  });

  it('answers a refit with its next allowed time, then 429', () => {
    const first = requestRefit('j', NOW);
    expect(first.status).toBe(202);
    expect(first.body).toMatchObject({ accepted: true });
    expect(requestRefit('j', NOW + 1000).status).toBe(429);
  });

  it('refuses mode on while it is locked', () => {
    const result = validate(initialConfigState(), { control_house_curve_mode: 'on' });
    expect(result.errors.map((e) => e.code)).toContain('house_curve_on_locked');
    const advise = validate(initialConfigState(), { control_house_curve_mode: 'advise' });
    expect(advise.errors.map((e) => e.code)).not.toContain('house_curve_on_locked');
  });

  it('locks mode on in the page as in the mock service', () => {
    expect(HOUSE_CURVE_ON_LOCKED).toBe(true);
    expect(HOUSE_CURVE_ON_LOCKED).toBe(MOCK_ON_LOCKED);
  });

  it('refuses the sun feed-forward while it is locked', () => {
    const result = validate(initialConfigState(), { control_house_curve_use_sun: true });
    expect(result.errors.map((e) => e.code)).toContain('house_curve_sun_locked');
  });
});
