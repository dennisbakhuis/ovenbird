import { describe, expect, it } from 'vitest';
import type { ForecastPoint } from '$lib/core/types';
import { hourLabel, ribbonHours, skyOf, tempShare } from './ribbon';

const NOW = Date.parse('2026-11-15T12:20:00Z');
const point = (hour: number, temp: number | null, sun = 0, cloud = 20): ForecastPoint => [
  new Date(Date.parse('2026-11-15T00:00:00Z') + hour * 3_600_000).toISOString(),
  temp,
  sun,
  cloud,
  2,
];

describe('ribbonHours', () => {
  it('starts at the current hour and stops after 24 hours', () => {
    const points = Array.from({ length: 48 }, (_, i) => point(i, i));
    const hours = ribbonHours(points, NOW);
    expect(hours).toHaveLength(24);
    expect(new Date(hours[0]?.t ?? 0).toISOString()).toBe('2026-11-15T12:00:00.000Z');
    expect(new Date(hours.at(-1)?.t ?? 0).toISOString()).toBe('2026-11-16T11:00:00.000Z');
  });

  it('keeps unknown values as null and sorts by time', () => {
    const hours = ribbonHours([point(14, null), point(13, 5)], NOW);
    expect(hours.map((h) => h.tempC)).toEqual([5, null]);
  });

  it('is empty without a forecast', () => {
    expect(ribbonHours(null, NOW)).toEqual([]);
  });
});

describe('tempShare', () => {
  const hours = ribbonHours([point(12, 0), point(13, 10), point(14, 5)], NOW);
  it('places a temperature between the coldest and warmest hour', () => {
    expect(tempShare(0, hours)).toBe(0);
    expect(tempShare(10, hours)).toBe(1);
    expect(tempShare(5, hours)).toBe(0.5);
    expect(tempShare(null, hours)).toBeNull();
  });

  it('reads 0.5 when every hour is equal', () => {
    expect(tempShare(3, ribbonHours([point(12, 3), point(13, 3)], NOW))).toBe(0.5);
  });
});

describe('skyOf', () => {
  const sky = (sun: number | null, cloud: number | null) =>
    skyOf({ t: 0, tempC: 1, sunWm2: sun, cloudPct: cloud });
  it('tells sun, part, cloud and the two nights apart', () => {
    expect(sky(500, 10)).toBe('sun');
    expect(sky(100, 50)).toBe('part');
    expect(sky(50, 95)).toBe('cloud');
    expect(sky(0, 10)).toBe('night_clear');
    expect(sky(0, 95)).toBe('night_cloudy');
    expect(sky(null, null)).toBe('unknown');
  });

  it('never calls an hour night without radiation data', () => {
    expect(sky(null, 10)).toBe('unknown');
    expect(sky(null, 90)).toBe('cloud');
  });
});

describe('hourLabel', () => {
  const at = Date.parse('2026-11-15T14:00:00Z');
  it('writes the hour in the locale, 24 or 12 hour', () => {
    expect(hourLabel(at, 'nl-NL', 'UTC')).toBe('14');
    expect(hourLabel(at, 'en-US', 'UTC')).toBe('2 PM');
  });

  it('keeps the minutes in a half-hour zone', () => {
    expect(hourLabel(at, 'nl-NL', 'Asia/Kolkata')).toBe('19:30');
  });
});
