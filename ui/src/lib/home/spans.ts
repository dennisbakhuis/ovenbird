import type { SpanSpec } from '$components/charts/types';
import { SERIES } from '$components/charts/palette';
import { toMinutes } from '$lib/settings/quiet';
import type { QuietWindow } from '$lib/core/fieldFormat';

export type SpanKind = 'boost' | 'away' | 'quiet';

export interface KindSpan extends SpanSpec {
  kind: SpanKind;
}

export interface SpanLabels {
  boost: string;
  away: string;
  quiet: string;
}

export interface ManualRequest {
  active: boolean;
  from: string | null | undefined;
  until: string | null | undefined;
}

const DAY_MS = 86_400_000;

function offsetMs(instant: number, zone: string): number {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    hourCycle: 'h23',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: 'numeric',
    minute: 'numeric',
    second: 'numeric',
  }).formatToParts(new Date(instant));
  const part = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  const local = Date.UTC(
    part('year'),
    part('month') - 1,
    part('day'),
    part('hour'),
    part('minute'),
    part('second'),
  );
  return local - Math.floor(instant / 1000) * 1000;
}

function validZone(zone: string | null): string | undefined {
  if (!zone) return undefined;
  try {
    new Intl.DateTimeFormat('en-US', { timeZone: zone });
    return zone;
  } catch {
    return undefined;
  }
}

/**
 * The instant at which the wall clock of `zone` reads `minutes` after midnight on the given
 * calendar day (`dayUtc` is that day's midnight written as a UTC timestamp).
 */
function zonedInstant(dayUtc: number, minutes: number, zone: string): number {
  const guess = dayUtc + minutes * 60_000;
  const first = guess - offsetMs(guess, zone);
  return guess - offsetMs(first, zone);
}

/**
 * The shaded intervals of recurring quiet-hour windows (local `HH:MM` in `zone`) that touch
 * `from`..`to`; a window that ends before it starts runs past midnight. An unknown zone reads as
 * the browser's.
 */
export function quietIntervals(
  windows: QuietWindow[],
  zone: string | null,
  from: number,
  to: number,
): { from: number; to: number; level: number }[] {
  const tz = validZone(zone) ?? Intl.DateTimeFormat().resolvedOptions().timeZone;
  const out: { from: number; to: number; level: number }[] = [];
  const firstLocal = new Date(from + offsetMs(from, tz));
  const startDay = Date.UTC(
    firstLocal.getUTCFullYear(),
    firstLocal.getUTCMonth(),
    firstLocal.getUTCDate(),
  );
  const days = Math.ceil((to - from) / DAY_MS) + 2;
  for (let d = -1; d < days; d += 1) {
    const dayUtc = startDay + d * DAY_MS;
    for (const window of windows) {
      const start = toMinutes(window.start);
      const end = toMinutes(window.end);
      if (start === null || end === null || start === end) continue;
      const a = zonedInstant(dayUtc, start, tz);
      const b = zonedInstant(end > start ? dayUtc : dayUtc + DAY_MS, end, tz);
      if (b > from && a < to) out.push({ from: a, to: b, level: window.level });
    }
  }
  return out.sort((x, y) => x.from - y.from);
}

/**
 * The shaded spans of a chart window: the running boost and away request (from its start to its
 * end, clipped to the window) and the recurring quiet hours. The history keeps no record of past
 * boosts or away periods, so only the current request is drawn. With `clock`, each label also
 * names the interval ("Quiet hours 22:00–07:00").
 */
export function buildSpans(input: {
  boost: ManualRequest | null;
  away: ManualRequest | null;
  quiet: { windows: QuietWindow[]; zone: string | null } | null;
  from: number;
  to: number;
  labels: SpanLabels;
  clock?: (ms: number) => string;
}): KindSpan[] {
  const { from, to, labels } = input;
  const named = (kind: SpanKind, a: number, b: number) =>
    input.clock ? `${labels[kind]} ${input.clock(a)}–${input.clock(b)}` : labels[kind];
  const spans: KindSpan[] = [];
  const request = (kind: 'boost' | 'away', item: ManualRequest | null) => {
    if (!item?.active) return;
    const start = Date.parse(item.from ?? '');
    const end = Date.parse(item.until ?? '');
    const a = Number.isFinite(start) ? start : from;
    const b = Number.isFinite(end) ? end : to;
    if (b <= from || a >= to || b <= a) return;
    spans.push({
      kind,
      from: Math.max(a, from),
      to: Math.min(b, to),
      label: named(kind, a, b),
      color: kind === 'boost' ? SERIES.setpoint : SERIES.neutral,
      opacity: 0.16,
    });
  };
  request('away', input.away);
  request('boost', input.boost);
  if (input.quiet) {
    for (const item of quietIntervals(input.quiet.windows, input.quiet.zone, from, to)) {
      spans.push({
        kind: 'quiet',
        from: Math.max(item.from, from),
        to: Math.min(item.to, to),
        label: named('quiet', item.from, item.to),
        color: SERIES.quiet,
        pattern: 'dots',
      });
    }
  }
  return spans;
}
