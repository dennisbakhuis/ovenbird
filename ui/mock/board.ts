import type { Alarm, ControlStatus, History } from '../src/lib/core/types.ts';
import type { BoardHealth, BoardSettings, SystemHeishamon } from '../src/lib/system/board.ts';
import type { Scenario } from './scenario.ts';

const MINUTE = 60_000;
const HOUR = 3_600_000;
const DAY = 24 * HOUR;
const READS_PER_MIN = 30;
const WARN_RATE = 0.094;
const WARN_SINCE_MS = 6 * HOUR;

const warn = (scenario: Scenario) => scenario.heishamon === 'warn';

function lwtDays(now: number, scenario: Scenario): { date: string; count: number }[] {
  const days: { date: string; count: number }[] = [];
  for (let offset = 29; offset >= 0; offset -= 1) {
    const date = new Date(now - offset * DAY).toISOString().slice(0, 10);
    const count = warn(scenario) ? (offset === 0 ? 2 : offset % 6 === 0 ? 1 : 0) : 0;
    days.push({ date, count });
  }
  return days;
}

/**
 * `GET system/heishamon`: a healthy wired ESP32 board, or under `heishamon:warn` one with a high
 * read-error rate, a reconnect burst, low heap and offline notices; `heishamon:unknown` has not
 * reported yet.
 */
export function makeHeishamon(now: number, scenario: Scenario): SystemHeishamon {
  const unknown = scenario.heishamon === 'unknown';
  const bad = warn(scenario);
  const board: BoardHealth = {
    known: !unknown,
    age_s: unknown ? null : 4.2,
    firmware: unknown ? null : 'v4.2.1',
    board: unknown ? null : 'ESP32',
    uptime_s: unknown ? null : 11 * 86_400 + 4 * 3600,
    wired: !unknown,
    wifi_pct: null,
    voltage_v: unknown ? null : 3.3,
    free_memory_pct: unknown ? null : bad ? 24 : 68,
    free_heap_bytes: unknown ? null : bad ? 9800 : 231_480,
    mqtt_reconnects: unknown ? null : bad ? 41 : 7,
    rules_active: unknown ? null : 1,
    restarts_seen: 0,
    reads:
      unknown || scenario.heishamon === undefined
        ? unknown
          ? null
          : {
              window_s: 3600,
              reads: 1800,
              error_pct: 0.22,
              kinds: {
                bad_crc_reads: 0,
                bad_header_reads: 0.11,
                too_short_reads: 0,
                too_long_reads: 0.11,
                timeout_reads: 0,
              },
            }
        : {
            window_s: 3600,
            reads: 1800,
            error_pct: 9.4,
            kinds: {
              bad_crc_reads: 5.1,
              bad_header_reads: 1.2,
              too_short_reads: 0.4,
              too_long_reads: 0.3,
              timeout_reads: 2.4,
            },
          },
    reconnects_hour: unknown ? null : bad ? 8 : 0,
    lwt_offline_days: lwtDays(now, scenario),
    limits: {
      enabled: true,
      read_error_pct_max: 5,
      reconnects_per_hour_max: 6,
      free_heap_min_bytes: 12_000,
      wifi_min_pct: 25,
    },
  };
  return {
    board,
    lifetime: {
      days: 410,
      first_day: '2025-11-01',
      last_day: new Date(now - DAY).toISOString().slice(0, 10),
      starts: 5120,
      defrosts: 880,
      run_hours: 6120.5,
      max_compressor_hz: 74,
      max_compressor_hz_day: '2026-01-12',
    },
  };
}

/**
 * `GET system/heishamon/settings`: the board's options, or an unreachable board when the scenario
 * is `heishamon:unknown`.
 */
export function makeBoardSettings(scenario: Scenario): BoardSettings {
  if (scenario.heishamon === 'unknown')
    return {
      configured: true,
      host: 'http://192.168.1.20',
      ok: false,
      error: 'unreachable',
      options: {},
    };
  return {
    configured: true,
    host: 'http://192.168.1.20',
    ok: true,
    error: null,
    options: {
      listenonly: false,
      use_1wire: false,
      use_s0: false,
      opentherm: false,
      optionalPCB: true,
      proxy: false,
      hotspot: false,
      force_rules: false,
      mqtt_tls_enabled: false,
      logMqtt: false,
      logHexdump: false,
      logSerial1: false,
    },
  };
}

/**
 * The board alarms active under `heishamon:warn`: read errors, a reconnect burst and low heap.
 */
export function boardAlarms(now: number, scenario: Scenario): Alarm[] {
  if (!warn(scenario)) return [];
  const since = new Date(now - 40 * MINUTE).toISOString();
  return [
    {
      code: 'heishamon_read_errors',
      severity: 'warning',
      message: '9.4 % of the pump reads failed in the last hour (limit 5 %)',
      since,
      detail: { error_pct: 9.4, limit_pct: 5 },
    },
    {
      code: 'heishamon_reconnects',
      severity: 'warning',
      message: 'HeishaMon reconnected to MQTT 8 times in the last hour (limit 6)',
      since,
      detail: { reconnects: 8, limit: 6 },
    },
    {
      code: 'heishamon_low_heap',
      severity: 'warning',
      message: 'HeishaMon has 9800 bytes of heap left (limit 12000)',
      since,
      detail: { free_heap_bytes: 9800, limit: 12_000 },
    },
  ];
}

/**
 * The control status with the board alarms of the scenario added.
 */
export function withBoardAlarms(control: ControlStatus, scenario: Scenario, now: number) {
  const extra = scenario.alarms === 'none' ? [] : boardAlarms(now, scenario);
  return extra.length === 0 ? control : { ...control, alarms: [...control.alarms, ...extra] };
}

const round = (value: number) => Math.round(value * 10) / 10;

/**
 * The `heishamon/*` history: counters growing steadily with a restart 3 days ago; under
 * `heishamon:warn` the last six hours read badly and reconnect often. Steps below 900 s are
 * served at 900 s, as the service keeps no 1 min rollups for them.
 */
export function makeBoardHistory(
  ids: string[],
  fromMs: number,
  toMs: number,
  stepSeconds: number | null,
  now: number,
  scenario: Scenario,
): History['series'] {
  const step = Math.max(900, stepSeconds ?? 3600);
  const stepMs = step * 1000;
  const start = Math.floor(fromMs / stepMs) * stepMs;
  const restart = now - 3 * DAY;
  const series: History['series'] = {};
  const counters = (t: number) => {
    const since = Math.max(0, t - restart) / MINUTE;
    const total = Math.round(since * READS_PER_MIN);
    const cutoff = now - WARN_SINCE_MS;
    const badMin = warn(scenario) && t > cutoff ? (t - cutoff) / MINUTE : 0;
    const bad = Math.round(badMin * READS_PER_MIN * WARN_RATE) + Math.round(since * 0.01);
    return {
      total,
      good: Math.max(0, total - bad),
      reconnects: t < restart ? 0 : 3 + Math.floor(since / 600) + Math.round(badMin / 8),
    };
  };
  for (const id of ids) {
    if (!id.startsWith('heishamon/')) continue;
    const points: History['series'][string]['points'] = [];
    for (let bucket = start; bucket <= toMs; bucket += stepMs) {
      const t = Math.min(bucket + stepMs, toMs);
      if (t < restart) continue;
      const values = counters(t);
      const heapDip = warn(scenario) && t > now - WARN_SINCE_MS ? 150_000 : 0;
      const value: Record<string, number> = {
        'heishamon/total_reads': values.total,
        'heishamon/good_reads': values.good,
        'heishamon/mqtt_reconnects': values.reconnects,
        'heishamon/free_heap_bytes': 232_000 - heapDip - ((t / HOUR) % 5) * 300,
        'heishamon/wifi_pct': -1,
        'heishamon/uptime_s': Math.round((t - restart) / 1000),
      };
      const found = value[id];
      if (found !== undefined) points.push([new Date(bucket).toISOString(), round(found)]);
    }
    series[id] = {
      unit: id.endsWith('_bytes') ? 'B' : id.endsWith('_pct') ? '%' : null,
      points,
    };
  }
  return series;
}
