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

export type SkyKind = 'sun' | 'part' | 'cloud' | 'night' | 'unknown';

/**
 * The sky of an hour in one word: sun (radiation clearly present), cloud (overcast), part
 * (in between), night (no radiation and not overcast is read as night), unknown without data.
 */
export function skyOf(hour: RibbonHour): SkyKind {
  if (hour.sunWm2 === null && hour.cloudPct === null) return 'unknown';
  if ((hour.sunWm2 ?? 0) >= SUNNY_WM2 && (hour.cloudPct ?? 0) < 60) return 'sun';
  if ((hour.sunWm2 ?? 0) < 5 && (hour.cloudPct ?? 0) < 80) return 'night';
  if ((hour.cloudPct ?? 0) >= 80) return 'cloud';
  return 'part';
}
