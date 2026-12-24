import type {
  BacktestDay,
  FloorRow,
  ForecastHour,
  HouseCurveCandidate,
  HouseCurveForecast,
  HouseCurveInsight,
  HouseCurveMode,
  HouseCurveParams,
  LossDay,
} from '../src/lib/housecurve/types';
import type { ConfigDoc, ConfigField, ConfigSchema, Decision } from '../src/lib/core/types';

export type HouseCurveScenario =
  'off' | 'advise' | 'on' | 'candidate-pending' | 'collecting' | 'fallback-stale-forecast';

export const HOUSE_CURVE_SCENARIOS: readonly HouseCurveScenario[] = [
  'off',
  'advise',
  'on',
  'candidate-pending',
  'collecting',
  'fallback-stale-forecast',
];

const HOUR = 3_600_000;
const DAY = 86_400_000;
const TARGET_C = 21;
const OUTSIDE_NOW_C = 4;
const GRID = Array.from({ length: 31 }, (_, i) => i - 10);
const MEASURED_RANGE: [number, number] = [0, 14];

const APPROVED: HouseCurveParams = {
  h_w_per_k: 300,
  g_w: 400,
  sun_w_per_wm2: 9,
  k_w_per_k: 735,
  k_s_w_per_k: 600,
  c_full_k: 0.5,
  c_cycle_k: 2.5,
  q_full_w: 4000,
  priors: ['c_cycle', 'q_full'],
  sources: {
    h: 'fit_other_controller',
    g: 'fit_other_controller',
    k: 'fit_ovenbird',
    c_cycle: 'prior',
    q_full: 'prior',
    a: 'prior',
  },
  bands: { h: [260, 345], g: [250, 560], sun: [5, 13], c_cycle: [1.5, 3.5] },
  candidate_id: 'cand-0',
  approved_at: '2026-12-20T08:00:00Z',
  approved_by: 'admin',
};

const CANDIDATE: HouseCurveCandidate = {
  ...APPROVED,
  h_w_per_k: 320,
  g_w: 450,
  k_s_w_per_k: 620,
  bands: { h: [285, 360], g: [300, 600], sun: [6, 12], c_cycle: [1.8, 3.2] },
  candidate_id: null,
  approved_at: null,
  approved_by: null,
  id: 'cand-1',
  created_at: '2026-12-24T03:30:00Z',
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

/**
 * The core formula of the contract: water for a target, an effective outside temperature and sun.
 */
export function houseCurveWater(
  params: HouseCurveParams,
  target: number,
  outside: number,
  sun = 0,
): { q: number; floor: number; cycling: number; water: number } {
  const q = Math.max(
    0,
    params.h_w_per_k * (target - outside) - params.g_w - params.sun_w_per_wm2 * sun,
  );
  const floor = q / params.k_s_w_per_k + params.c_full_k;
  const cycling = params.c_cycle_k * Math.max(0, 1 - q / params.q_full_w);
  return { q, floor, cycling, water: target + floor + cycling };
}

function curveOver(params: HouseCurveParams, widen = 0): number[] {
  return GRID.map((x) => {
    const base = houseCurveWater(params, TARGET_C, x).water;
    const outside = Math.max(0, MEASURED_RANGE[0] - x, x - MEASURED_RANGE[1]);
    return round(base + widen * (0.35 + outside * 0.09));
  });
}

function floorTable(params: HouseCurveParams): FloorRow[] {
  return [500, 1000, 1500, 2000, 3000, 4000, 5000, 6000, 8000].map((heat) => {
    const cycling = params.c_cycle_k * Math.max(0, 1 - heat / params.q_full_w);
    return {
      heat_w: heat,
      water_minus_room_k: round(heat / params.k_s_w_per_k + params.c_full_k + cycling, 2),
      cycling_k: round(cycling, 2),
    };
  });
}

function lossDays(now: number, count: number, params: HouseCurveParams): LossDay[] {
  const noise = [60, -110, 90, -40, 130, -80, 20, -150, 100, -30, 70, -90];
  return Array.from({ length: count }, (_, i): LossDay => {
    const outside = round(1 + ((i * 7) % 14) + (i % 3) * 0.4, 1);
    const sun = (i * 53) % 160;
    const heat = Math.max(
      200,
      params.h_w_per_k * (TARGET_C - outside) - params.g_w - params.sun_w_per_wm2 * sun * 0.4,
    );
    const excludedReasons = ['stove', 'away', 'dhw'];
    const excluded = i % 9 === 4 ? (excludedReasons[(i / 9) | (0 % 3)] ?? 'stove') : null;
    const source: LossDay['source'] = i % 5 === 3 ? 'shadow' : i % 11 === 6 ? 'other' : 'ovenbird';
    return {
      date: new Date(now - (count - i) * DAY).toISOString().slice(0, 10),
      outside_c: outside,
      room_c: TARGET_C,
      heat_w: Math.round(heat + (noise[i % noise.length] ?? 0) - (excluded ? 700 : 0)),
      sun_wm2: sun,
      source: i % 5 === 3 ? 'shadow' : source,
      excluded,
    };
  });
}

function band(params: HouseCurveParams, outside: number): number {
  const widen = Math.max(0, MEASURED_RANGE[0] - outside, outside - MEASURED_RANGE[1]);
  return 60 + widen * 22;
}

function lossLine(params: HouseCurveParams) {
  const xs = GRID.filter((x) => x <= 18);
  const loss = xs.map((x) => Math.max(0, params.h_w_per_k * (TARGET_C - x) - params.g_w));
  return {
    outside_c: xs,
    loss_w: loss.map(Math.round),
    low_w: loss.map((v, i) => Math.max(0, Math.round(v - band(params, xs[i] as number)))),
    high_w: loss.map((v, i) => Math.round(v + band(params, xs[i] as number))),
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
  const baseActive = scenario === 'off' || scenario === 'collecting' ? null : APPROVED;
  const basePrevious = scenario === 'on' || scenario === 'candidate-pending' ? PREVIOUS : null;
  const baseCandidate = scenario === 'off' || scenario === 'candidate-pending' ? CANDIDATE : null;
  if (step === 'approved')
    return {
      active: { ...CANDIDATE, candidate_id: CANDIDATE.id },
      previous: baseActive,
      candidate: null,
    };
  if (step === 'rolledBack')
    return { active: basePrevious ?? baseActive, previous: null, candidate: baseCandidate };
  return { active: baseActive, previous: basePrevious, candidate: baseCandidate };
}

/**
 * Approve the candidate of a scenario for one browser key: the mock then answers with it active,
 * the earlier active parameters as `previous` and no candidate.
 */
export function approveCandidate(key: string, id: string, scenario: HouseCurveScenario) {
  if (id !== CANDIDATE.id || slotsOf(key, scenario).candidate === null)
    return { status: 409, body: { detail: 'candidate is stale or not credible' } };
  steps.set(key, 'approved');
  return { status: 200, body: { active: slotsOf(key, scenario).active } };
}

export function rollbackActive(key: string, scenario: HouseCurveScenario) {
  if (slotsOf(key, scenario).previous === null)
    return { status: 409, body: { detail: 'nothing to roll back to' } };
  steps.set(key, 'rolledBack');
  return { status: 200, body: { active: slotsOf(key, scenario).active } };
}

const refitAt = new Map<string, number>();

export function requestRefit(key: string, now: number) {
  const last = refitAt.get(key);
  if (last !== undefined && now - last < 10 * 60_000)
    return { status: 429, body: { detail: 'at most one refit per 10 minutes' } };
  refitAt.set(key, now);
  return { status: 202, body: {} };
}

/**
 * The `GET insight/house-curve` body of a scenario, at the mock's clock `now`.
 */
export function makeHouseCurve(
  now: number,
  scenario: HouseCurveScenario,
  mode: HouseCurveMode,
  key: string,
): HouseCurveInsight {
  const collecting = scenario === 'collecting';
  const fallback = scenario === 'fallback-stale-forecast';
  const { active, previous, candidate } = slotsOf(key, scenario);
  const shown = active ??
    candidate ?? { ...APPROVED, priors: ['c_cycle', 'q_full', 'c_full', 'a'] };
  const effectiveOutside = fallback ? OUTSIDE_NOW_C + 0.4 : OUTSIDE_NOW_C - 0.6;
  const parts = houseCurveWater(shown, TARGET_C, effectiveOutside, 80);
  const configured = round(configuredCurve(effectiveOutside), 1);
  const status = collecting
    ? 'collecting'
    : fallback
      ? 'fallback'
      : candidate && !active
        ? 'candidate'
        : active
          ? 'approved'
          : 'collecting';
  const whyNot = collecting
    ? ['too_few_days', 'span_too_small', 'too_few_calibration_days']
    : fallback
      ? ['forecast_stale']
      : !active
        ? ['no_params']
        : [];
  return {
    mode,
    status,
    why_not: whyNot,
    active,
    candidate,
    previous,
    curves: {
      outside_c: GRID,
      configured: GRID.map((x) => round(configuredCurve(x))),
      active: active ? curveOver(active) : null,
      candidate: candidate ? curveOver(candidate) : null,
      candidate_low: candidate ? curveOver(candidate, -1) : null,
      candidate_high: candidate ? curveOver(candidate, 1) : null,
      measured_range: collecting ? [3, 9] : MEASURED_RANGE,
    },
    loss: {
      points: lossDays(now, collecting ? 9 : 34, shown),
      line: lossLine(shown),
      today: {
        outside_c: effectiveOutside,
        loss_w: Math.round(
          Math.max(0, shown.h_w_per_k * (TARGET_C - effectiveOutside) - shown.g_w),
        ),
      },
    },
    floor: {
      k_w_per_k: shown.k_w_per_k,
      k_s_w_per_k: shown.k_s_w_per_k,
      c_full_k: shown.c_full_k,
      c_cycle_k: shown.c_cycle_k,
      q_full_w: shown.q_full_w,
      priors: shown.priors,
      table: floorTable(shown),
    },
    now: {
      target_c: TARGET_C,
      outside_measured_c: OUTSIDE_NOW_C,
      outside_effective_c: effectiveOutside,
      outside_source: fallback ? 'measured_fallback' : 'forecast',
      sun_wm2: 80,
      q_w: Math.round(parts.q),
      floor_k: round(parts.floor, 2),
      cycling_k: round(parts.cycling, 2),
      house_curve_c: round(parts.water),
      configured_curve_c: configured,
      clamp: null,
      room_pi_k: -0.2,
      setpoint_c: mode === 'on' && !fallback ? round(parts.water - 0.2) : round(configured - 0.2),
    },
    backtest: collecting ? [] : backtest(now),
  };
}

/**
 * The `GET insight/house-curve/forecast` body: 48 hours from the hour before `now`, the first
 * hours measured, with a sun curve in the day and the correction parts per hour.
 */
export function makeHouseCurveForecast(
  now: number,
  scenario: HouseCurveScenario,
  hours = 48,
): HouseCurveForecast {
  const params = scenario === 'collecting' ? { ...APPROVED, priors: ['c_cycle'] } : APPROVED;
  const start = Math.floor(now / HOUR) * HOUR - 6 * HOUR;
  const list: ForecastHour[] = Array.from({ length: hours }, (_, i) => {
    const at = start + i * HOUR;
    const hour = new Date(at).getHours();
    const outside = round(
      4 + 3 * Math.sin(((hour - 9) / 24) * 2 * Math.PI) + (i > 30 ? 1.5 : 0),
      1,
    );
    const sun =
      hour >= 9 && hour <= 16 ? Math.round(350 * Math.sin(((hour - 9) / 7) * Math.PI)) : 0;
    const past = at < now;
    const stale = scenario === 'fallback-stale-forecast';
    const effective = stale ? outside - 1.4 : round(0.7 * outside + 0.3 * (outside - 1.4), 1);
    const parts = houseCurveWater(params, TARGET_C, effective, 0);
    const configured = round(configuredCurve(effective), 1);
    const water = round(parts.water, 1);
    return {
      at: new Date(at).toISOString(),
      outside_forecast_c: outside,
      outside_measured_c: past ? round(outside - 1.4, 1) : null,
      outside_effective_c: effective,
      sun_wm2: sun,
      q_w: Math.round(parts.q),
      house_curve_c: water,
      configured_curve_c: configured,
      correction_k: round(water - configured, 1),
      expected_setpoint_c: water,
      actual_setpoint_c: past ? Math.round(configured - 0.2) : null,
    };
  });
  return {
    source: scenario === 'fallback-stale-forecast' ? 'Open-Meteo (stale)' : 'Open-Meteo',
    bias_k: 1.4,
    hours: list,
  };
}

const MODE_FIELD_DEF = {
  display: null,
  editable: true,
  env: 'OVENBIRD_CONTROL_HOUSE_CURVE_MODE',
  exclusive_max: false,
  exclusive_min: false,
  feature: null,
  group: 'house_curve',
  max: null,
  min: null,
  nullable: false,
  options: ['off', 'advise', 'on'],
  preset_default: false,
  read_only: false,
  soft_max: null,
  soft_min: null,
  step: null,
  tier: 'basic',
  type: 'enum',
  unit: null,
} as const;

const NUMBER_DEF = { ...MODE_FIELD_DEF, type: 'number', options: undefined, step: 0.1 } as const;

const FIELD_DEFS: Record<string, Record<string, unknown>> = {
  control_house_curve_mode: MODE_FIELD_DEF,
  control_house_curve_h_w_per_k: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
    unit: 'W/K',
    display: 'W/K',
  },
  control_house_curve_g_w: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
    unit: 'W',
    display: 'W',
  },
  control_house_curve_sun_w_per_wm2: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
  },
  control_house_curve_k_s_w_per_k: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
    unit: 'W/K',
    display: 'W/K',
  },
  control_house_curve_c_full_k: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
    unit: 'K',
    display: 'K',
  },
  control_house_curve_c_cycle_k: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
    unit: 'K',
    display: 'K',
  },
  control_house_curve_q_full_w: {
    ...NUMBER_DEF,
    tier: 'expert',
    read_only: true,
    editable: false,
    unit: 'W',
    display: 'W',
  },
  control_house_curve_candidate_id: {
    ...MODE_FIELD_DEF,
    type: 'string',
    options: undefined,
    nullable: true,
    tier: 'expert',
    read_only: true,
    editable: false,
  },
  control_house_curve_max_deviation_k: {
    ...NUMBER_DEF,
    tier: 'advanced',
    unit: 'K',
    display: 'K',
    min: 0.5,
    max: 6,
    soft_max: 4,
  },
  control_house_curve_integral_limit_k: {
    ...NUMBER_DEF,
    tier: 'advanced',
    unit: 'K',
    display: 'K',
    min: 0,
    max: 3,
    soft_max: null,
  },
  control_house_curve_use_sun: {
    ...MODE_FIELD_DEF,
    type: 'boolean',
    options: undefined,
    tier: 'advanced',
  },
};

const FIELD_DEFAULTS: Record<string, unknown> = {
  control_house_curve_mode: 'off',
  control_house_curve_h_w_per_k: APPROVED.h_w_per_k,
  control_house_curve_g_w: APPROVED.g_w,
  control_house_curve_sun_w_per_wm2: APPROVED.sun_w_per_wm2,
  control_house_curve_k_s_w_per_k: APPROVED.k_s_w_per_k,
  control_house_curve_c_full_k: APPROVED.c_full_k,
  control_house_curve_c_cycle_k: APPROVED.c_cycle_k,
  control_house_curve_q_full_w: APPROVED.q_full_w,
  control_house_curve_candidate_id: null,
  control_house_curve_max_deviation_k: 3,
  control_house_curve_integral_limit_k: 1.5,
  control_house_curve_use_sun: false,
};

/**
 * The schema with the house-curve fields and group added (the checked-in fixture predates them).
 */
export function withHouseCurveSchema(schema: ConfigSchema): ConfigSchema {
  const fields = { ...schema.fields, ...FIELD_DEFS } as unknown as ConfigSchema['fields'];
  const groups = [
    ...schema.groups,
    { id: 'house_curve', fields: Object.keys(FIELD_DEFS) },
  ] as unknown as ConfigSchema['groups'];
  return { ...schema, fields, groups };
}

/**
 * The config document with the house-curve fields at their defaults.
 */
export function withHouseCurveConfig(doc: ConfigDoc): ConfigDoc {
  const fields: Record<string, ConfigField> = { ...doc.fields };
  for (const [id, value] of Object.entries(FIELD_DEFAULTS)) {
    if (fields[id] === undefined)
      fields[id] = {
        value,
        source: 'default',
        locked: false,
        stored: null,
        default: value,
      } as ConfigField;
  }
  return { ...doc, fields };
}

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
 * A decision with the house-curve keys in its controller state, as the service records them in
 * modes `advise` and `on` (and a fallback reason while the forecast is stale).
 */
export function withHouseCurveDecision(
  decision: Decision,
  scenario: HouseCurveScenario | undefined,
  mode: HouseCurveMode,
  gap: { control_gap?: string; integral_reset_k?: number } = {},
): Decision {
  const record = decision.record;
  if (!record) return decision;
  const extra: Record<string, string | number | boolean | null> = { ...gap };
  if (scenario && mode !== 'off') {
    const parts = houseCurveWater(APPROVED, TARGET_C, OUTSIDE_NOW_C - 0.6, 80);
    extra['house_curve_mode'] = mode;
    if (scenario === 'fallback-stale-forecast') extra['house_curve_fallback'] = 'forecast_stale';
    else {
      extra['house_curve_c'] = round(parts.water);
      extra['house_curve_target_c'] = TARGET_C;
      extra['house_curve_outside_c'] = OUTSIDE_NOW_C - 0.6;
      extra['house_curve_outside_source'] = 'forecast';
      extra['house_curve_sun_wm2'] = 80;
      extra['house_curve_q_w'] = Math.round(parts.q);
    }
  }
  if (Object.keys(extra).length === 0) return decision;
  return {
    ...decision,
    record: { ...record, controller_state: { ...record.controller_state, ...extra } },
  };
}
