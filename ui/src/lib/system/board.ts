import { getOptional } from '$lib/core/api';
import type { History } from '$lib/core/types';

export interface BoardReads {
  window_s: number;
  reads: number;
  error_pct: number;
  kinds: Record<string, number>;
}

export interface BoardLimits {
  enabled: boolean;
  read_error_pct_max: number;
  reconnects_per_hour_max: number;
  free_heap_min_bytes: number;
  wifi_min_pct: number;
}

export interface BoardHealth {
  known: boolean;
  age_s: number | null;
  firmware: string | null;
  board: string | null;
  uptime_s: number | null;
  wired: boolean;
  wifi_pct: number | null;
  voltage_v: number | null;
  free_memory_pct: number | null;
  free_heap_bytes: number | null;
  mqtt_reconnects: number | null;
  rules_active: number | null;
  restarts_seen: number;
  reads: BoardReads | null;
  reconnects_hour: number | null;
  lwt_offline_days: { date: string; count: number }[];
  limits: BoardLimits;
}

export interface PumpLifetime {
  days: number;
  first_day: string | null;
  last_day: string | null;
  starts: number;
  defrosts: number;
  run_hours: number;
  max_compressor_hz: number | null;
  max_compressor_hz_day: string | null;
}

export interface SystemHeishamon {
  board: BoardHealth;
  lifetime: PumpLifetime;
}

export type BoardSettingsError = 'timeout' | 'unreachable' | 'too_large' | 'bad_response';

export interface BoardSettings {
  configured: boolean;
  host: string | null;
  ok: boolean;
  error: BoardSettingsError | null;
  options: Record<string, boolean>;
}

export const READ_KINDS = [
  'bad_crc_reads',
  'bad_header_reads',
  'too_short_reads',
  'too_long_reads',
  'timeout_reads',
] as const;

export const BOARD_SIGNALS = [
  'heishamon/total_reads',
  'heishamon/good_reads',
  'heishamon/mqtt_reconnects',
  'heishamon/free_heap_bytes',
  'heishamon/wifi_pct',
  'heishamon/uptime_s',
] as const;

export const OPTION_ORDER = [
  'listenonly',
  'use_1wire',
  'use_s0',
  'opentherm',
  'optionalPCB',
  'proxy',
  'hotspot',
  'force_rules',
  'mqtt_tls_enabled',
  'logMqtt',
  'logHexdump',
  'logSerial1',
] as const;

/**
 * The board's health and the pump's lifetime counters; null when the service does not offer them.
 */
export function fetchHeishamon(signal?: AbortSignal): Promise<SystemHeishamon | null> {
  return getOptional<SystemHeishamon>('api/v1/system/heishamon', signal);
}

/**
 * The board's own options (admin); null when the service does not offer them.
 */
export function fetchBoardSettings(signal?: AbortSignal): Promise<BoardSettings | null> {
  return getOptional<BoardSettings>('api/v1/system/heishamon/settings', signal);
}

export type Tone = 'good' | 'warn' | 'neutral';

/**
 * How serious the read-error rate is against the alarm limit: warn above it, neutral without a rate.
 */
export function readsTone(reads: BoardReads | null, limit: number): Tone {
  if (reads === null) return 'neutral';
  return reads.error_pct > limit ? 'warn' : 'good';
}

/**
 * Offline notices in the listed days, and today's (the last entry).
 */
export function offlineTotals(days: { count: number }[]): { today: number; total: number } {
  return {
    today: days.at(-1)?.count ?? 0,
    total: days.reduce((sum, day) => sum + day.count, 0),
  };
}

export interface BoardSeries {
  errorPct: [number, number][];
  reconnects: [number, number][];
  heap: [number, number][];
  wifi: [number, number][];
  restarts: number[];
}

type Pairs = [number, number][];

function pairs(history: History, id: string): Pairs {
  const out: Pairs = [];
  for (const [iso, value] of history.series[id]?.points ?? []) {
    const at = Date.parse(iso);
    if (Number.isFinite(at) && typeof value === 'number' && Number.isFinite(value))
      out.push([at, value]);
  }
  return out;
}

function valueMap(list: Pairs): Map<number, number> {
  return new Map(list);
}

/**
 * Turn the `heishamon/*` history (15 min or 1 h steps) into the graphs of the tile. The read-error
 * percentage and the reconnects per step come from counter differences; a counter going down is a
 * board restart (marked in `restarts`), and that step gets no difference.
 */
export function boardSeries(history: History): BoardSeries {
  const total = pairs(history, 'heishamon/total_reads');
  const good = valueMap(pairs(history, 'heishamon/good_reads'));
  const reconnects = pairs(history, 'heishamon/mqtt_reconnects');
  const errorPct: Pairs = [];
  const restarts: number[] = [];
  const reconnectDelta: Pairs = [];
  for (let index = 1; index < total.length; index += 1) {
    const [at, now] = total[index]!;
    const [, before] = total[index - 1]!;
    const goodNow = good.get(at);
    const goodBefore = good.get(total[index - 1]![0]);
    if (now < before) {
      restarts.push(at);
      continue;
    }
    if (goodNow === undefined || goodBefore === undefined) continue;
    const reads = now - before;
    if (reads <= 0) continue;
    const bad = Math.max(0, reads - (goodNow - goodBefore));
    errorPct.push([at, (100 * bad) / reads]);
  }
  for (let index = 1; index < reconnects.length; index += 1) {
    const [at, now] = reconnects[index]!;
    const [, before] = reconnects[index - 1]!;
    if (now < before) continue;
    reconnectDelta.push([at, now - before]);
  }
  return {
    errorPct,
    reconnects: reconnectDelta,
    heap: pairs(history, 'heishamon/free_heap_bytes'),
    wifi: pairs(history, 'heishamon/wifi_pct').filter(([, value]) => value >= 0),
    restarts,
  };
}

/**
 * Best-effort `getJson` wrapper that turns a 403 or any failure into null (the expert tile row
 * then explains it).
 */
export async function fetchBoardSettingsSafe(signal?: AbortSignal): Promise<BoardSettings | null> {
  try {
    return await fetchBoardSettings(signal);
  } catch {
    return null;
  }
}
