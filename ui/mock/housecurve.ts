import type {
  BacktestDay,
  FloorRow,
  ForecastHour,
  HouseCurveCandidate,
  HouseCurveForecast,
  HouseCurveInsight,
  HouseCurveMode,
  HouseCurveNow,
  HouseCurveParams,
  LossDay,
} from '../src/lib/housecurve/types';
import type { ConfigDoc, Decision } from '../src/lib/core/types';

export type HouseCurveScenario =
  | 'off'
  | 'advise'
  | 'on'
  | 'candidate-pending'
  | 'collecting'
  | 'fallback-stale-forecast'
  | 'edited';

export const HOUSE_CURVE_SCENARIOS: readonly HouseCurveScenario[] = [
  'off',
  'advise',
  'on',
  'candidate-pending',
  'collecting',
  'fallback-stale-forecast',
  'edited',
];

const HOUR = 3_600_000;
const DAY = 86_400_000;
const PAST_H = 24;
const MAX_HOURS = 72;
const REFIT_SPACING_MS = 10 * 60_000;
const TARGET_C = 21;
const OUTSIDE_NOW_C = 4;
const SUN_NOW_WM2 = 80;
const ROOM_PI_K = -0.2;
const BIAS_K = -1.4;
const MAX_DEVIATION_K = 3;
const SAFETY: [number, number] = [20, 55];
const WATER_J_PER_L_K = 4186;
const GRID = Array.from({ length: 31 }, (_, i) => i - 10);
const MEASURED_RANGE: [number, number] = [0, 14];

const APPROVED: HouseCurveParams = {
  h_w_per_k: 300,
  g_w: 400,
  sun_w_per_wm2: 9,
  k_w_per_k: 735,
  c_full_k: 0.5,
  c_cycle_k: 2.5,
  q_full_w: 4000,
  flow_lpm: 24.3,
  priors: ['c_cycle', 'q_full'],
  sources: {
    h: 'fit_other_controller',
    g: 'fit_other_controller',
    sun: 'fit_other_controller',
    k: 'fit_ovenbird',
    c_full: 'fit_other_controller',
    c_cycle: 'prior',
    q_full: 'prior',
  },
  bands: { h: [260, 345], g: [250, 560], sun: [5, 13], c_cycle: [1.5, 3.5] },
  candidate_id: 'cand-0',
  approved_at: '2026-12-20T08:00:00Z',
  approved_by: 'admin',
  edited: false,
};

const EDITED: HouseCurveParams = {
  ...APPROVED,
  h_w_per_k: 280,
  priors: [],
  sources: {},
  bands: { h: null, g: null, sun: null, c_cycle: null },
  edited: true,
};

const CANDIDATE: HouseCurveCandidate = {
  ...APPROVED,
  h_w_per_k: 320,
  g_w: 450,
  bands: { h: [285, 360], g: [300, 600], sun: [6, 12], c_cycle: [1.8, 3.2] },
  candidate_id: 'cand-1',
  approved_at: null,
  approved_by: null,
  id: 'cand-1',
  created_at: '2026-12-24T03:30:00Z',
  status: 'pending',
  days_used: 34,
  span_k: 12,
  band_at_minus10_k: 1.4,
  credible: true,
  reasons: [],
};

const round = (value: number, digits = 1) => Number(value.toFixed(digits));

/**
 * The configured heating curve (three points, straight lines between them).
 */
function configuredCurve(outside: number): number {
  const points: [number, number][] = [
    [-10, 39],
    [0, 34],
    [15, 25],
  ];
  if (outside <= -10) return 39;
  if (outside >= 15) return 25;
  const upper = points.findIndex(([x]) => x >= outside);
  const [x0, y0] = points[upper - 1] as [number, number];
  const [x1, y1] = points[upper] as [number, number];
  return y0 + ((y1 - y0) * (outside - x0)) / (x1 - x0);
}

const num = (value: number | null | undefined, fallback = 0) => value ?? fallback;

/**
 * The floor seen from the supply at a flow, as the core's `effective_emitter`:
 * `K_s = K / (1 + K / (2 W))` with `W = flow / 60 × 4186`.
 */
export function effectiveEmitter(params: HouseCurveParams): number {
  const k = num(params.k_w_per_k, 1);
  const w = (num(params.flow_lpm, 24) / 60) * WATER_J_PER_L_K;
  return k / (1 + k / (2 * w));
}

/**
 * The core formula: `Q = max(0, H (target − T_eff) − G − a × sun)` (sun only with the
 * feed-forward on, locked here), `floor = Q / K_s`, `cycling = c_full + c_cycle × max(0, 1 −
 * Q / Q_full)`; the water is clamped to the configured curve ± 3 K, then the safety bounds.
 */
export function houseCurveWater(
  params: HouseCurveParams,
  target: number,
  outside: number,
  sun = 0,
  measured = outside,
): {
  q: number;
  floor: number;
  cycling: number;
  water: number;
  clamp: HouseCurveNow['clamp'];
  basis: HouseCurveNow['clamp_basis'];
} {
  const sunW = HOUSE_CURVE_SUN_LOCKED ? 0 : num(params.sun_w_per_wm2) * sun;
  const q = Math.max(0, num(params.h_w_per_k) * (target - outside) - num(params.g_w) - sunW);
  const floor = q / effectiveEmitter(params);
  const cycling =
    num(params.c_full_k) + num(params.c_cycle_k) * Math.max(0, 1 - q / num(params.q_full_w, 4000));
  const raw = target + floor + cycling;
  const effective = configuredCurve(outside);
  const seen = configuredCurve(measured);
  let low = Math.max(effective, seen) - MAX_DEVIATION_K;
  let high = Math.min(effective, seen) + MAX_DEVIATION_K;
  let lowBasis: HouseCurveNow['clamp_basis'] = effective > seen ? 'effective' : 'measured';
  let highBasis: HouseCurveNow['clamp_basis'] = effective < seen ? 'effective' : 'measured';
  if (low > high) {
    [low, high] = [seen - MAX_DEVIATION_K, seen + MAX_DEVIATION_K];
    lowBasis = highBasis = 'measured';
  }
  let water = raw;
  let clamp: HouseCurveNow['clamp'] = null;
  let basis: HouseCurveNow['clamp_basis'] = null;
  if (water < low) [water, clamp, basis] = [low, 'deviation_low', lowBasis];
  else if (water > high) [water, clamp, basis] = [high, 'deviation_high', highBasis];
  if (water < SAFETY[0]) [water, clamp, basis] = [SAFETY[0], 'safety_low', null];
  else if (water > SAFETY[1]) [water, clamp, basis] = [SAFETY[1], 'safety_high', null];
  return { q, floor, cycling, water, clamp, basis };
}

function curveOver(params: HouseCurveParams, widen = 0): number[] {
  return GRID.map((x) => {
    const base = houseCurveWater(params, TARGET_C, x).water;
    const outside = Math.max(0, MEASURED_RANGE[0] - x, x - MEASURED_RANGE[1]);
    return round(base + widen * (0.35 + outside * 0.09), 2);
  });
}

function floorTable(params: HouseCurveParams): FloorRow[] {
  const ks = effectiveEmitter(params);
  return Array.from({ length: 17 }, (_, i) => i * 500).map((heat) => {
    const cycling =
      num(params.c_full_k) +
      num(params.c_cycle_k) * Math.max(0, 1 - heat / num(params.q_full_w, 4000));
    return {
      heat_w: heat,
      water_minus_room_k: round(heat / ks + cycling, 2),
      cycling_k: round(cycling, 2),
    };
  });
}

const EXCLUDED: LossDay['excluded'][] = ['stove', 'away', 'hot_water', 'low_coverage'];

function lossDays(now: number, count: number, params: HouseCurveParams): LossDay[] {
  const noise = [60, -110, 90, -40, 130, -80, 20, -150, 100, -30, 70, -90];
  const days = Array.from({ length: count }, (_, i): LossDay => {
    const outside = round(1 + ((i * 7) % 14) + (i % 3) * 0.4, 2);
    const sun = (i * 53) % 160;
    const heat = Math.max(
      200,
      num(params.h_w_per_k) * (TARGET_C - outside) -
        num(params.g_w) -
        num(params.sun_w_per_wm2) * sun * 0.4,
    );
    const excluded = i % 9 === 4 ? (EXCLUDED[Math.floor(i / 9) % EXCLUDED.length] ?? null) : null;
    const source: LossDay['source'] = i % 5 === 3 ? 'shadow' : i % 11 === 6 ? 'other' : 'ovenbird';
    return {
      date: new Date(now - (count - i) * DAY).toISOString().slice(0, 10),
      outside_c: outside,
      room_c: TARGET_C,
      heat_w: Math.round(heat + (noise[i % noise.length] ?? 0) - (excluded ? 700 : 0)),
      sun_wm2: sun,
      source,
      excluded,
    };
  });
  return days;
}

function band(outside: number): number {
  const widen = Math.max(0, MEASURED_RANGE[0] - outside, outside - MEASURED_RANGE[1]);
  return 60 + widen * 22;
}

function lossLine(params: HouseCurveParams) {
  const loss = GRID.map((x) => num(params.h_w_per_k) * (TARGET_C - x) - num(params.g_w));
  return {
    outside_c: GRID,
    loss_w: loss.map((v) => Math.max(0, Math.round(v))),
    low_w: loss.map((v, i) => Math.max(0, Math.round(v - band(GRID[i] as number)))),
    high_w: loss.map((v, i) => Math.max(0, Math.round(v + band(GRID[i] as number)))),
  };
}

function backtest(now: number): BacktestDay[] {
  const errors = [0.3, -0.2, 0.5, 0.1, -0.4, 0.2, 0.6];
  return errors.map((error, i) => ({
    date: new Date(now - (7 - i) * DAY).toISOString().slice(0, 10),
    asked_c: round(31 + error, 1),
    held_c: 31,
    error_k: error,
  }));
}

const PREVIOUS: HouseCurveParams = { ...APPROVED, h_w_per_k: 290, candidate_id: 'cand-prev' };

type Step = 'start' | 'approved' | 'rolledBack';
const steps = new Map<string, Step>();

interface Slots {
  active: HouseCurveParams | null;
  previous: HouseCurveParams | null;
  candidate: HouseCurveCandidate | null;
}

function slotsOf(key: string, scenario: HouseCurveScenario): Slots {
  const step = steps.get(key) ?? 'start';
  const baseActive =
    scenario === 'off' || scenario === 'collecting'
      ? null
      : scenario === 'edited'
        ? EDITED
        : APPROVED;
  const basePrevious = scenario === 'on' || scenario === 'candidate-pending' ? PREVIOUS : null;
  const baseCandidate = scenario === 'off' || scenario === 'candidate-pending' ? CANDIDATE : null;
  if (step === 'approved') {
    const { h_w_per_k, g_w, bands, id } = CANDIDATE;
    return {
      active: {
        ...APPROVED,
        h_w_per_k,
        g_w,
        bands,
        candidate_id: id,
        approved_at: '2026-12-24T12:00:00Z',
      },
      previous: baseActive,
      candidate: null,
    };
  }
  if (step === 'rolledBack')
    return { active: basePrevious ?? baseActive, previous: null, candidate: baseCandidate };
  return { active: baseActive, previous: basePrevious, candidate: baseCandidate };
}

/**
 * Approve the candidate of a scenario for one browser key: the mock then answers with it active,
 * the earlier active parameters as `previous` and no candidate. A stale id answers 409 with the
 * pending candidate's id, as the service does.
 */
export function approveCandidate(key: string, id: string, scenario: HouseCurveScenario) {
  const pending = slotsOf(key, scenario).candidate;
  if (!id) return { status: 422, body: { detail: 'candidate_id is required' } };
  if (pending === null || id !== pending.id)
    return {
      status: 409,
      body: {
        detail: 'the candidate is not the pending one',
        candidate_id: pending?.id ?? null,
      },
    };
  if (!pending.credible)
    return {
      status: 409,
      body: { detail: 'the candidate is not credible', reasons: pending.reasons },
    };
  steps.set(key, 'approved');
  return { status: 200, body: { active: slotsOf(key, scenario).active } };
}

export function rollbackActive(key: string, scenario: HouseCurveScenario) {
  const slots = slotsOf(key, scenario);
  if (slots.active === null || slots.previous === null)
    return {
      status: 409,
      body: { detail: 'there is no earlier approved house curve to go back to' },
    };
  steps.set(key, 'rolledBack');
  return { status: 200, body: { active: slotsOf(key, scenario).active } };
}

const refitAt = new Map<string, number>();

export function requestRefit(key: string, now: number) {
  const last = refitAt.get(key);
  if (last !== undefined && now - last < REFIT_SPACING_MS)
    return {
      status: 429,
      body: {
        detail: 'at most one refit per 600 s',
        retry_after: Math.ceil((REFIT_SPACING_MS - (now - last)) / 1000),
      },
    };
  refitAt.set(key, now);
  return {
    status: 202,
    body: { accepted: true, next_allowed_at: new Date(now + REFIT_SPACING_MS).toISOString() },
  };
}

/**
 * The `GET insight/house-curve` body of a scenario, at the mock's clock `now`. A stale forecast
 * (`fallback-stale-forecast`) makes the controller use the measured outside temperature: the
 * house curve still runs, its `outside_source` is `measured`.
 */
export function makeHouseCurve(
  now: number,
  scenario: HouseCurveScenario,
  mode: HouseCurveMode,
  key: string,
): HouseCurveInsight {
  const collecting = scenario === 'collecting';
  const stale = scenario === 'fallback-stale-forecast';
  const { active, previous, candidate } = slotsOf(key, scenario);
  const shown = active ?? candidate;
  const effectiveOutside = stale ? OUTSIDE_NOW_C : OUTSIDE_NOW_C - 0.6;
  const parts = shown
    ? houseCurveWater(shown, TARGET_C, effectiveOutside, SUN_NOW_WM2, OUTSIDE_NOW_C)
    : null;
  const configured = round(configuredCurve(effectiveOutside), 2);
  const fallback = mode === 'on' && active === null;
  const status = fallback
    ? 'fallback'
    : candidate?.credible
      ? 'candidate'
      : active
        ? 'approved'
        : 'collecting';
  const whyNot = [
    ...(collecting ? ['few_days', 'narrow_span', 'few_calibration_days'] : []),
    ...(fallback ? ['no_approved_parameters'] : []),
  ];
  const applied = mode === 'on' && parts !== null && active !== null;
  return {
    mode,
    status,
    why_not: whyNot,
    computed_at: new Date(now - 2 * HOUR).toISOString(),
    attempted_at: new Date(now - 2 * HOUR).toISOString(),
    learner_error: null,
    active,
    candidate,
    previous,
    curves: {
      outside_c: GRID,
      configured: GRID.map((x) => round(configuredCurve(x), 2)),
      active: active ? curveOver(active) : null,
      candidate: candidate ? curveOver(candidate) : null,
      candidate_low: candidate ? curveOver(candidate, -1) : null,
      candidate_high: candidate ? curveOver(candidate, 1) : null,
      measured_range: collecting ? [3, 9] : MEASURED_RANGE,
    },
    loss: collecting
      ? { points: lossDays(now, 9, APPROVED), line: null, today: null }
      : {
          points: lossDays(now, 34, shown ?? APPROVED),
          line: lossLine(shown ?? APPROVED),
          today: {
            outside_c: effectiveOutside,
            loss_w: Math.round(
              Math.max(0, num(shown?.h_w_per_k) * (TARGET_C - effectiveOutside) - num(shown?.g_w)),
            ),
          },
        },
    floor: shown
      ? {
          k_w_per_k: shown.k_w_per_k,
          k_s_w_per_k: round(effectiveEmitter(shown), 1),
          c_full_k: shown.c_full_k,
          c_cycle_k: shown.c_cycle_k,
          q_full_w: shown.q_full_w,
          priors: shown.priors,
          table: floorTable(shown),
        }
      : {
          k_w_per_k: null,
          k_s_w_per_k: null,
          c_full_k: null,
          c_cycle_k: null,
          q_full_w: null,
          priors: [],
          table: [],
        },
    now: {
      target_c: TARGET_C,
      outside_measured_c: OUTSIDE_NOW_C,
      outside_effective_c: effectiveOutside,
      outside_source: stale ? 'measured' : 'forecast',
      sun_wm2: SUN_NOW_WM2,
      q_w: parts ? Math.round(parts.q) : null,
      floor_k: parts ? round(parts.floor, 2) : null,
      cycling_k: parts ? round(parts.cycling, 2) : null,
      house_curve_c: parts ? round(parts.water, 2) : null,
      configured_curve_c: configured,
      clamp: parts?.clamp ?? null,
      clamp_basis: parts?.basis ?? null,
      room_pi_k: ROOM_PI_K,
      setpoint_c: applied && parts ? round(parts.water + ROOM_PI_K) : round(configured + ROOM_PI_K),
    },
    backtest: collecting ? [] : backtest(now),
  };
}

/**
 * The `GET insight/house-curve/forecast` body: whole hours from 24 h back to `hours` ahead, the
 * past hours measured and with the setpoint sent, a sun curve in the day and the correction
 * parts per hour; computed with the approved parameters, else the candidate's (none while
 * collecting: then the configured curve plus the room correction).
 */
export function makeHouseCurveForecast(
  now: number,
  scenario: HouseCurveScenario,
  hours = 48,
  key = '',
): HouseCurveForecast {
  const ahead = Math.min(Math.max(1, Math.round(hours)), MAX_HOURS);
  const { active, candidate } = slotsOf(key, scenario);
  const params = active ?? candidate;
  const stale = scenario === 'fallback-stale-forecast';
  const first = (Math.floor(now / HOUR) - PAST_H + 1) * HOUR;
  const forecastAt = (i: number) => {
    const hour = new Date(first + i * HOUR).getHours();
    return 4 + 3 * Math.sin(((hour - 9) / 24) * 2 * Math.PI) + (i > PAST_H + 30 ? 1.5 : 0);
  };
  const list: ForecastHour[] = Array.from({ length: PAST_H + ahead }, (_, i) => {
    const at = first + i * HOUR;
    const hour = new Date(at).getHours();
    const forecast = round(forecastAt(i), 2);
    const sun =
      hour >= 9 && hour <= 16 ? Math.round(350 * Math.sin(((hour - 9) / 7) * Math.PI)) : 0;
    const past = at <= now;
    const measured = round(forecast + BIAS_K, 2);
    const ahead6 = forecastAt(i + 6) + BIAS_K;
    const effective = stale && !past ? OUTSIDE_NOW_C : round(0.7 * ahead6 + 0.3 * measured, 2);
    const configured = configuredCurve(effective);
    const parts = params ? houseCurveWater(params, TARGET_C, effective, sun) : null;
    const water = parts ? parts.water : configured;
    return {
      at: new Date(at).toISOString(),
      outside_forecast_c: forecast,
      outside_measured_c: past ? measured : null,
      outside_effective_c: effective,
      sun_wm2: sun,
      q_w: parts ? Math.round(parts.q) : null,
      house_curve_c: parts ? round(parts.water, 2) : null,
      configured_curve_c: round(configured, 2),
      correction_k: parts ? round(parts.water - configured, 2) : null,
      expected_setpoint_c: round(Math.min(Math.max(water + ROOM_PI_K, SAFETY[0]), SAFETY[1]), 2),
      actual_setpoint_c: past ? round(configured + ROOM_PI_K, 1) : null,
    };
  });
  return {
    source: stale ? 'stale' : 'forecast',
    bias_k: BIAS_K,
    parameters: active ? 'active' : candidate ? 'candidate' : null,
    hours: list,
  };
}

/**
 * The sun feed-forward is locked until its evaluation, as in the service
 * (`house_curve_sun_locked`): the mock's configuration apply refuses
 * `control_house_curve_use_sun: true` while this holds.
 */
export const HOUSE_CURVE_SUN_LOCKED = true;

/**
 * Mode `on` is locked after the simulator evaluation, as in the service
 * (`house_curve_on_locked`): the mock's configuration apply refuses
 * `control_house_curve_mode: 'on'` while this holds. The `on` scenarios still
 * show what the page looks like with the house curve driving the water.
 */
export const HOUSE_CURVE_ON_LOCKED = true;

/**
 * The scenario's mode as the configuration default, unless the browser stored one.
 */
export function withHouseCurveMode(
  doc: ConfigDoc,
  scenario: HouseCurveScenario | undefined,
): ConfigDoc {
  const field = doc.fields['control_house_curve_mode'];
  if (!scenario || !field || field.source !== 'default') return doc;
  const mode: HouseCurveMode =
    scenario === 'advise'
      ? 'advise'
      : scenario === 'off' || scenario === 'collecting'
        ? 'off'
        : 'on';
  return {
    ...doc,
    fields: { ...doc.fields, control_house_curve_mode: { ...field, value: mode, default: mode } },
  };
}

/**
 * A decision with the house-curve keys in its controller state, as the controller records them
 * in modes `advise` and `on` (`house_curve_entries` of the core): every input of the term, so a
 * replay reproduces it. Without approved parameters the record names the fallback (`no_params`);
 * with a stale forecast the outside temperature is the measured one
 * (`outside_effective_reason: forecast_stale`, `house_curve_outside_source: measured`).
 */
export function withHouseCurveDecision(
  decision: Decision,
  scenario: HouseCurveScenario | undefined,
  mode: HouseCurveMode,
  gap: { control_gap?: string; integral_reset_k?: number } = {},
  key = '',
  at = Date.now(),
): Decision {
  const record = decision.record;
  if (!record) return decision;
  const extra: Record<string, string | number | boolean | null> = { ...gap };
  if (scenario && mode !== 'off') {
    const active = slotsOf(key, scenario).active;
    const stale = scenario === 'fallback-stale-forecast';
    const outside = stale ? OUTSIDE_NOW_C : OUTSIDE_NOW_C - 0.6;
    const parts = active
      ? houseCurveWater(active, TARGET_C, outside, SUN_NOW_WM2, OUTSIDE_NOW_C)
      : null;
    const ks = active ? effectiveEmitter(active) : null;
    const flow = active?.flow_lpm ?? null;
    Object.assign(extra, {
      outside_effective_c: outside,
      outside_effective_source: stale ? 'measured' : 'forecast',
      outside_effective_reason: stale ? 'forecast_stale' : null,
      outside_effective_bias_k: BIAS_K,
      house_curve_mode: mode,
      house_curve_applied: mode === 'on' && parts !== null,
      house_curve_fallback: parts === null ? 'no_params' : null,
      house_curve_c: parts ? round(parts.water, 2) : null,
      house_curve_water_c: parts ? round(TARGET_C + parts.floor + parts.cycling, 2) : null,
      house_curve_clamp: parts?.clamp ?? null,
      house_curve_clamp_basis: parts?.basis ?? null,
      house_curve_configured_c: parts ? round(configuredCurve(outside), 2) : null,
      house_curve_configured_measured_c: parts ? round(configuredCurve(OUTSIDE_NOW_C), 2) : null,
      house_curve_target_c: TARGET_C,
      house_curve_room_target_c: TARGET_C,
      house_curve_outside_c: outside,
      house_curve_outside_source: stale ? 'measured' : 'forecast',
      house_curve_forecast_issued_ts: Math.floor(at / 1000) - (stale ? 9 * 3600 : 1800),
      house_curve_sun_wm2: SUN_NOW_WM2,
      house_curve_q_w: parts ? Math.round(parts.q) : null,
      house_curve_sun_w: parts ? 0 : null,
      house_curve_flow_lpm: flow,
      house_curve_flow_source: flow === null ? null : 'live',
      house_curve_flow_w_per_k:
        flow === null || !parts ? null : round((flow / 60) * WATER_J_PER_L_K, 1),
      house_curve_k_s_w_per_k: ks === null || !parts ? null : round(ks, 1),
      house_curve_floor_k: parts ? round(parts.floor, 2) : null,
      house_curve_cycling_k: parts ? round(parts.cycling, 2) : null,
      house_curve_candidate_id: active?.candidate_id ?? null,
    });
  }
  if (Object.keys(extra).length === 0) return decision;
  return {
    ...decision,
    record: { ...record, controller_state: { ...record.controller_state, ...extra } },
  };
}
