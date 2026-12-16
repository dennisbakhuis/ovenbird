import type { ForecastPoint } from '$lib/core/types';

export interface RibbonHour {
  t: number;
  tempC: number | null;
  sunWm2: number | null;
  cloudPct: number | null;
}

export const RIBBON_HOURS = 24;
export const SUNNY_WM2 = 200;

const HOUR_MS = 3_600_000;

/**
 * The next `hours` forecast hours from the hour containing `nowMs`, in time order, from the
 * service's hourly forecast (time, temperature, radiation, cloud cover, wind).
 */
export function ribbonHours(
  points: ForecastPoint[] | null,
  nowMs: number,
  hours = RIBBON_HOURS,
): RibbonHour[] {
  if (!points) return [];
  const start = Math.floor(nowMs / HOUR_MS) * HOUR_MS;
  const num = (value: number | null | undefined) =>
    typeof value === 'number' && Number.isFinite(value) ? value : null;
  return points
    .map((point): RibbonHour => ({
      t: Date.parse(point[0]),
      tempC: num(point[1]),
      sunWm2: num(point[2]),
      cloudPct: num(point[3]),
    }))
    .filter(
      (hour) => Number.isFinite(hour.t) && hour.t >= start && hour.t < start + hours * HOUR_MS,
    )
    .sort((a, b) => a.t - b.t);
}

/**
 * Where a temperature sits between the coldest and warmest hour of the ribbon (0 cold, 1 warm);
 * 0.5 when all hours are equal.
 */
export function tempShare(tempC: number | null, hours: RibbonHour[]): number | null {
  if (tempC === null) return null;
  const known = hours.flatMap((hour) => (hour.tempC === null ? [] : [hour.tempC]));
  if (known.length === 0) return null;
  const min = Math.min(...known);
  const max = Math.max(...known);
  return max - min < 1e-9 ? 0.5 : (tempC - min) / (max - min);
}

export type SkyKind = 'sun' | 'part' | 'cloud' | 'night_clear' | 'night_cloudy' | 'unknown';

/**
 * The sky of an hour: sun (radiation clearly present, little cloud), cloud (overcast), part (in
 * between), clear or cloudy night (radiation known and near zero), unknown without data. Night
 * is only claimed when the radiation is known; without it only the cloud cover is read.
 */
export function skyOf(hour: RibbonHour): SkyKind {
  const { sunWm2, cloudPct } = hour;
  if (sunWm2 === null && cloudPct === null) return 'unknown';
  if (sunWm2 !== null && sunWm2 < 5) return (cloudPct ?? 0) >= 80 ? 'night_cloudy' : 'night_clear';
  if ((cloudPct ?? 0) >= 80) return 'cloud';
  if (sunWm2 === null) return 'unknown';
  return sunWm2 >= SUNNY_WM2 && (cloudPct ?? 0) < 60 ? 'sun' : 'part';
}

/**
 * The label of an hour cell in the user's locale: the hour alone ("14", "2 pm"), with the minutes
 * when the zone's hours do not start on the hour (half-hour zones).
 */
export function hourLabel(ms: number, locale: string | undefined, timeZone?: string): string {
  const parts = new Intl.DateTimeFormat(locale, { minute: 'numeric', timeZone }).formatToParts(ms);
  const minutes = Number(parts.find((p) => p.type === 'minute')?.value ?? 0);
  return new Intl.DateTimeFormat(locale, {
    hour: 'numeric',
    ...(minutes === 0 ? {} : { minute: '2-digit' }),
    timeZone,
  }).format(ms);
}
