import { ApiError, getJson, isMissing, postJson } from '$lib/core/api';
import { formatNum } from '$lib/core/chartSummary';
import type { Language, MessageKey } from '$lib/i18n';
import type {
  BacktestDay,
  Band,
  ForecastHour,
  HouseCurveActive,
  HouseCurveCandidate,
  HouseCurveCurves,
  HouseCurveForecast,
  HouseCurveInsight,
  HouseCurveParams,
  HouseCurveRefit,
  LossDay,
  ParamSource,
} from './types';

/**
 * Mode `on` is locked until an evaluation passes, as in the service
 * (`house_curve_on_locked`): the mode switch shows `On` disabled with the reason.
 */
export const HOUSE_CURVE_ON_LOCKED = true;

/**
 * A number for the page, "–" when the service has none.
 */
export function numOr(value: number | null | undefined, digits: number, lang: Language): string {
  return value === null || value === undefined ? '–' : formatNum(value, digits, lang);
}

/**
 * A `[low, high]` band from the service, null when it is missing or malformed.
 */
export function bandOf(value: number[] | null | undefined): Band | null {
  if (!value || value.length !== 2) return null;
  const [low, high] = value as [number, number];
  return [low, high];
}

/**
 * Pairs of x and y values with the null values left out, for a chart line.
 */
export function pairs(xs: (number | null)[], ys: (number | null)[]): [number, number][] {
  const out: [number, number][] = [];
  xs.forEach((x, i) => {
    const y = ys[i];
    if (x !== null && y !== null && y !== undefined) out.push([x, y]);
  });
  return out;
}

export type HouseCurveResult = { kind: 'ok'; data: HouseCurveInsight } | { kind: 'missing' };

const BASE = 'api/v1/insight/house-curve';
const APPROVE = 'api/v1/control/house-curve/approve';
const ROLLBACK = 'api/v1/control/house-curve/rollback';
const REFIT = 'api/v1/control/house-curve/refit';

/**
 * Fetch the house curve; an older service without the endpoint gives `{kind: 'missing'}`.
 */
export async function fetchHouseCurve(signal?: AbortSignal): Promise<HouseCurveResult> {
  try {
    return { kind: 'ok', data: await getJson<HouseCurveInsight>(BASE, signal) };
  } catch (error) {
    if (isMissing(error)) return { kind: 'missing' };
    throw error;
  }
}

/**
 * Fetch the hourly forecast of the house curve; null on an older service.
 */
export async function fetchHouseCurveForecast(
  hours = 48,
  signal?: AbortSignal,
): Promise<HouseCurveForecast | null> {
  try {
    return await getJson<HouseCurveForecast>(`${BASE}/forecast?hours=${hours}`, signal);
  } catch (error) {
    if (isMissing(error)) return null;
    throw error;
  }
}

export const approveHouseCurve = (candidateId: string) =>
  postJson<HouseCurveActive>(APPROVE, { candidate_id: candidateId });

export const rollbackHouseCurve = () => postJson<HouseCurveActive>(ROLLBACK, {});

/**
 * Ask for a new fit; the service answers 202 with `{accepted, next_allowed_at}` and 429 within
 * ten minutes of the last request.
 */
export async function refitHouseCurve(): Promise<HouseCurveRefit> {
  const response = await fetch(REFIT, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Ovenbird-Request': '1',
    },
    body: '{}',
  });
  if (!response.ok) throw new ApiError(REFIT, response.status);
  return (await response.json()) as HouseCurveRefit;
}

export type CurveView = 'collecting' | 'candidate' | 'approved' | 'fallback';

/**
 * The state a response puts the page in, from its `status`.
 */
export function curveView(data: HouseCurveInsight): CurveView {
  return data.status;
}

/**
 * The parameters whose figures the page shows: the approved ones, else the candidate's.
 */
export function shownParams(data: HouseCurveInsight): HouseCurveParams | null {
  return data.active ?? data.candidate ?? null;
}

export interface CurveSegment {
  extrapolated: boolean;
  points: [number, number][];
}

/**
 * Split a curve over the outside temperature into runs inside and outside the measured range,
 * so the chart can draw the second kind dashed. Neighbouring runs share their border point.
 */
export function curveSegments(
  outside: number[],
  values: (number | null)[],
  range: Band | null,
): CurveSegment[] {
  const segments: CurveSegment[] = [];
  outside.forEach((x, i) => {
    const y = values[i];
    if (y === null || y === undefined) return;
    const extrapolated = range !== null && (x < range[0] || x > range[1]);
    const last = segments.at(-1);
    if (last && last.extrapolated === extrapolated) {
      last.points.push([x, y]);
      return;
    }
    const next: CurveSegment = { extrapolated, points: [[x, y]] };
    const previous = last?.points.at(-1);
    if (previous) next.points.unshift(previous);
    segments.push(next);
  });
  return segments;
}

/**
 * A curve value at an outside temperature by linear interpolation; null outside the grid.
 */
export function valueAtOutside(
  curves: HouseCurveCurves,
  values: (number | null)[],
  x: number,
): number | null {
  const grid = curves.outside_c;
  if (grid.length === 0 || x < (grid[0] as number) || x > (grid.at(-1) as number)) return null;
  const upper = grid.findIndex((g) => g >= x);
  if (upper <= 0) return values[0] ?? null;
  const x0 = grid[upper - 1] as number;
  const x1 = grid[upper] as number;
  const y0 = values[upper - 1];
  const y1 = values[upper];
  if (y0 === null || y0 === undefined || y1 === null || y1 === undefined) return null;
  return x1 === x0 ? y1 : y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
}

export interface LossGroups {
  used: Record<LossDay['source'], LossDay[]>;
  excluded: LossDay[];
}

/**
 * Group the daily points into the days that were fitted, by who controlled the pump, and the
 * days left out.
 */
export function groupLossDays(days: LossDay[]): LossGroups {
  const used: LossGroups['used'] = { shadow: [], ovenbird: [], other: [] };
  const excluded: LossDay[] = [];
  for (const day of days) {
    if (day.excluded) excluded.push(day);
    else used[day.source].push(day);
  }
  return { used, excluded };
}

export interface BacktestSummary {
  days: number;
  meanAbsK: number;
  biasK: number;
  worstK: number;
}

/**
 * How far the house curve would have been from what held the room, over the backtest days.
 */
export function backtestSummary(days: BacktestDay[]): BacktestSummary | null {
  if (days.length === 0) return null;
  const errors = days.map((d) => d.error_k);
  const mean = (values: number[]) => values.reduce((a, b) => a + b, 0) / values.length;
  return {
    days: days.length,
    meanAbsK: mean(errors.map(Math.abs)),
    biasK: mean(errors),
    worstK: Math.max(...errors.map(Math.abs)),
  };
}

/**
 * Watts per kelvin of heat loss in whole numbers, for "your house loses 350 W per degree".
 */
export function wattsPerDegree(params: HouseCurveParams | null): number | null {
  return params?.h_w_per_k === null || params?.h_w_per_k === undefined
    ? null
    : Math.round(params.h_w_per_k);
}

/**
 * Whether a candidate may be approved: credible and not the one already approved.
 */
export function canApprove(data: HouseCurveInsight): boolean {
  const candidate = data.candidate;
  return candidate !== null && candidate.credible && data.active?.candidate_id !== candidate.id;
}

/**
 * Whether there is something to roll back to.
 */
export function canRollback(data: HouseCurveInsight): boolean {
  return data.active !== null && data.previous !== null;
}

/**
 * The index of the forecast hour that holds `nowMs`, or the first hour after it; -1 when the
 * forecast lies entirely in the past.
 */
export function nowIndex(hours: ForecastHour[], nowMs: number): number {
  const index = hours.findIndex((h) => Date.parse(h.at) + 3_600_000 > nowMs);
  return index;
}

/**
 * What a candidate changes at an outside temperature, for the approval: against the active curve,
 * or against the configured heating curve while none is approved (the first approval). Null while
 * the candidate or both references are missing.
 */
export function approvalShiftAt(
  curves: HouseCurveCurves,
  outsideC: number,
): { from: number; to: number; against: 'active' | 'configured' } | null {
  if (!curves.candidate) return null;
  const to = valueAtOutside(curves, curves.candidate, outsideC);
  if (to === null) return null;
  const reference = curves.active ?? curves.configured;
  const from = valueAtOutside(curves, reference, outsideC);
  if (from === null) return null;
  return { from, to, against: curves.active ? 'active' : 'configured' };
}

/**
 * The message key of a failed approve or rollback: a configuration that changed meanwhile
 * (`code: config_changed`, a race on the base version) has its own message, apart from a
 * candidate that changed; other failures fall back to `fallback`.
 */
export function actionFailureKey(error: unknown, fallback: MessageKey): MessageKey {
  if (!(error instanceof ApiError) || error.status !== 409) return fallback;
  const code = (error.body as { code?: unknown } | null)?.code;
  return code === 'config_changed' ? 'hcConfigChanged' : 'hcConflict';
}

/**
 * The part of a candidate that differs from the approved parameters, in kelvin of water at an
 * outside temperature; null while there is no pair.
 */
export function candidateShiftAt(
  curves: HouseCurveCurves,
  outsideC: number,
): { active: number; candidate: number; shiftK: number } | null {
  if (!curves.active || !curves.candidate) return null;
  const active = valueAtOutside(curves, curves.active, outsideC);
  const candidate = valueAtOutside(curves, curves.candidate, outsideC);
  if (active === null || candidate === null) return null;
  return { active, candidate, shiftK: candidate - active };
}

/**
 * The parameter names of a parameter set that carry a given source.
 */
export function paramsBySource(params: HouseCurveParams, source: ParamSource): string[] {
  return Object.entries(params.sources ?? {})
    .filter(([, value]) => value === source)
    .map(([name]) => name);
}

export type { HouseCurveCandidate };
