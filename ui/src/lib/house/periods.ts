import { ApiError, isMissing } from '$lib/core/api';
import type { BarItem } from '$components/charts/Bars.svelte';
import { timeLocale } from '$lib/core/format';

export type PeriodBy = 'month' | 'year' | 'season';
export const PERIOD_VIEWS: readonly PeriodBy[] = ['month', 'year', 'season'];

export interface PeriodRow {
  id: string;
  label: string;
  from: string;
  to: string;
  days: number;
  data_days: number;
  coverage: number;
  partial: boolean;
  heat_kwh: number | null;
  electric_kwh: number | null;
  cop: number | null;
  scop: number | null;
  outside_mean_c: number | null;
  hdd: number | null;
  hdd_days: number;
  archive_days: number;
  hdd_normal: number | null;
  kwh_per_hdd: number | null;
  starts: number | null;
  defrosts: number | null;
  grid_import_kwh: number | null;
  grid_export_kwh: number | null;
  pv_kwh: number | null;
  hp_pv_kwh: number | null;
  hp_pv_share: number | null;
  self_consumed_kwh: number | null;
  self_consumption_share: number | null;
  grid_estimated: boolean;
}

export interface PeriodPoint {
  date: string;
  season: string;
  hdd: number;
  heat_kwh: number;
  electric_kwh: number | null;
  outside_mean_c: number;
}

export interface SeasonCurve {
  id: string;
  label: string;
  has_heat: boolean;
  points: [number, number, number][];
}

export interface InsightPeriods {
  by: PeriodBy;
  timezone: string;
  hdd_base_c: number;
  hdd_weighted: boolean;
  periods: PeriodRow[];
  points: PeriodPoint[];
  curves: SeasonCurve[];
  archive: {
    enabled: boolean;
    days: number;
    first: string | null;
    last: string | null;
    normals: boolean;
  };
}

export type PeriodsResult = { kind: 'ok'; data: InsightPeriods } | { kind: 'missing' };

export const MONTH_CHART_LIMIT = 13;

/**
 * Fetch the periods of one view; an older backend without the endpoint gives `{kind: 'missing'}`.
 */
export async function fetchPeriods(by: PeriodBy, signal?: AbortSignal): Promise<PeriodsResult> {
  const path = `api/v1/insight/periods?by=${by}`;
  const response = await fetch(path, { headers: { Accept: 'application/json' }, signal });
  if (response.ok) {
    const data = (await response.json()) as InsightPeriods;
    if (!Array.isArray(data.periods)) throw new ApiError(path, 502);
    return { kind: 'ok', data };
  }
  const error = new ApiError(path, response.status);
  if (isMissing(error)) return { kind: 'missing' };
  throw error;
}

/**
 * The periods a chart shows: the last thirteen months of the month view, starting at the first
 * month that `has` data (measured energy by default; degree days pass their own test), every
 * period of the others.
 */
export function chartPeriods(
  periods: PeriodRow[],
  by: PeriodBy,
  has: (p: PeriodRow) => boolean = (p) =>
    p.heat_kwh !== null || p.electric_kwh !== null || p.cop !== null,
): PeriodRow[] {
  if (by !== 'month') return periods;
  const first = periods.findIndex(has);
  return periods.slice(Math.max(first, 0)).slice(-MONTH_CHART_LIMIT);
}

/**
 * A period's label for a chart axis: "Dec 26" for a month (in the UI language), the label as is
 * for a year or a season.
 */
export function shortLabel(period: PeriodRow, by: PeriodBy, language: string): string {
  if (by !== 'month') return period.label;
  const date = new Date(`${period.from}T12:00:00Z`);
  return new Intl.DateTimeFormat(timeLocale(language), {
    month: 'short',
    year: '2-digit',
    timeZone: 'UTC',
  }).format(date);
}

/**
 * A period's label for a table: "December 2026" for a month (in the UI language), the year, and
 * "2026–27" for a season.
 */
export function tableLabel(period: PeriodRow, by: PeriodBy, language: string): string {
  if (by === 'year') return period.id;
  if (by === 'season') return period.id.replace('-', '–');
  const date = new Date(`${period.from}T12:00:00Z`);
  return new Intl.DateTimeFormat(timeLocale(language), {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date);
}

/**
 * One bar per period for a figure; a period without it is a gap.
 */
export function figureBars(
  periods: PeriodRow[],
  by: PeriodBy,
  language: string,
  pick: (period: PeriodRow) => number | null,
  note: (period: PeriodRow) => string | undefined = (p) => (p.partial ? 'partial' : undefined),
): BarItem[] {
  return periods.map((period) => ({
    label: shortLabel(period, by, language),
    value: pick(period),
    note: note(period),
  }));
}

/**
 * Degree days with their normal: each period with a normal gives two bars, the measured value and
 * the normal, so the chart reads as "this month against a normal month".
 */
export function hddBars(
  periods: PeriodRow[],
  by: PeriodBy,
  language: string,
  normalLabel: string,
  colors: { hdd: string; normal: string },
): BarItem[] {
  return periods.flatMap((period): BarItem[] => {
    const label = shortLabel(period, by, language);
    const items: BarItem[] = [{ label, value: period.hdd, color: colors.hdd }];
    if (period.hdd_normal !== null) {
      items.push({
        label: `${label} ${normalLabel}`,
        tick: '',
        value: period.hdd_normal,
        color: colors.normal,
      });
    }
    return items;
  });
}

export interface HddFit {
  slope: number;
  intercept: number;
}

/**
 * Least-squares line of heat over degree days; null with fewer than five days or no spread.
 */
export function heatFit(points: PeriodPoint[]): HddFit | null {
  if (points.length < 5) return null;
  const n = points.length;
  const mx = points.reduce((s, p) => s + p.hdd, 0) / n;
  const my = points.reduce((s, p) => s + p.heat_kwh, 0) / n;
  const sxx = points.reduce((s, p) => s + (p.hdd - mx) ** 2, 0);
  if (sxx < 1e-9) return null;
  const sxy = points.reduce((s, p) => s + (p.hdd - mx) * (p.heat_kwh - my), 0);
  const slope = sxy / sxx;
  return { slope, intercept: my - slope * mx };
}

const CURVE_ORIGIN = Date.UTC(2001, 7, 1, 12);
const DAY_MS = 86_400_000;

/**
 * A season day index as a time on a shared axis (the same two-year-neutral August start), so the
 * curves of two seasons lie on top of each other and the axis shows month names.
 */
export function curveTime(dayIndex: number): number {
  return CURVE_ORIGIN + dayIndex * DAY_MS;
}

/**
 * Cumulative curve of a season as chart points; `column` 1 is degree days, 2 is heat kWh.
 */
export function curvePoints(curve: SeasonCurve, column: 1 | 2): [number, number][] {
  return curve.points.map((p): [number, number] => [curveTime(p[0]), p[column]]);
}

/**
 * The difference of a period's degree days to its normal in per cent; null without a normal.
 */
export function normalDelta(period: PeriodRow): number | null {
  if (period.hdd === null || period.hdd_normal === null || period.hdd_normal <= 0) return null;
  return ((period.hdd - period.hdd_normal) / period.hdd_normal) * 100;
}

/**
 * Whether any period has grid or solar figures.
 */
export function hasGrid(periods: PeriodRow[]): boolean {
  return periods.some(
    (p) => p.grid_import_kwh !== null || p.grid_export_kwh !== null || p.pv_kwh !== null,
  );
}
