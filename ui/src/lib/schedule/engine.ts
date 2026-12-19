import {
  ACTION_SLOT,
  CONDITION_KEYS,
  LOOKBACK_DAYS,
  WEEKDAYS,
  WEEK_MINUTES,
  type Change,
  type ScheduleContext,
  type ScheduleEntry,
  type ScheduleSlot,
  type Segment,
} from './types';

const MINUTE_MS = 60_000;
const DAY_MS = 86_400_000;
const GAP_SEARCH_MINUTES = 180;

interface Wall {
  y: number;
  m: number;
  d: number;
  minute: number;
}

const formatters = new Map<string, Intl.DateTimeFormat>();

function formatter(zone: string): Intl.DateTimeFormat {
  let found = formatters.get(zone);
  if (!found) {
    found = new Intl.DateTimeFormat('en-GB', {
      timeZone: zone,
      hourCycle: 'h23',
      year: 'numeric',
      month: 'numeric',
      day: 'numeric',
      hour: 'numeric',
      minute: 'numeric',
    });
    formatters.set(zone, found);
  }
  return found;
}

/**
 * The wall-clock date and minute of the day of an instant in a zone.
 */
export function wallOf(ms: number, zone: string): Wall {
  const parts: Record<string, number> = {};
  for (const part of formatter(zone).formatToParts(new Date(ms)))
    if (part.type !== 'literal') parts[part.type] = Number(part.value);
  return {
    y: parts['year']!,
    m: parts['month']!,
    d: parts['day']!,
    minute: parts['hour']! * 60 + parts['minute']!,
  };
}

function offsetAt(ms: number, zone: string): number {
  const wall = wallOf(ms, zone);
  const asUtc = Date.UTC(wall.y, wall.m - 1, wall.d, 0, wall.minute);
  return asUtc - Math.floor(ms / MINUTE_MS) * MINUTE_MS;
}

function sameWall(a: Wall, b: Wall): boolean {
  return a.y === b.y && a.m === b.m && a.d === b.d && a.minute === b.minute;
}

/**
 * The instant of a local wall-clock time. A time that does not exist (the hour skipped when
 * daylight saving time starts) is the next valid minute; one that exists twice is the first
 * instance, as in the controller.
 */
export function instantOf(y: number, m: number, d: number, minute: number, zone: string): number {
  for (let extra = 0; extra <= GAP_SEARCH_MINUTES; extra += 1) {
    const naive = Date.UTC(y, m - 1, d, 0, minute + extra);
    const wanted = wallFromUtcFields(naive);
    const candidates = new Set([
      naive - offsetAt(naive - DAY_MS, zone),
      naive - offsetAt(naive + DAY_MS, zone),
    ]);
    const valid = [...candidates].filter((ms) => sameWall(wallOf(ms, zone), wanted));
    if (valid.length > 0) return Math.min(...valid);
  }
  throw new Error(`no valid local time near ${y}-${m}-${d} ${minute} in ${zone}`);
}

function wallFromUtcFields(ms: number): Wall {
  const date = new Date(ms);
  return {
    y: date.getUTCFullYear(),
    m: date.getUTCMonth() + 1,
    d: date.getUTCDate(),
    minute: date.getUTCHours() * 60 + date.getUTCMinutes(),
  };
}

interface LocalDay {
  y: number;
  m: number;
  d: number;
}

function addDays(day: LocalDay, n: number): LocalDay {
  const date = new Date(Date.UTC(day.y, day.m - 1, day.d + n));
  return { y: date.getUTCFullYear(), m: date.getUTCMonth() + 1, d: date.getUTCDate() };
}

function weekdayOf(day: LocalDay): number {
  return (new Date(Date.UTC(day.y, day.m - 1, day.d)).getUTCDay() + 6) % 7;
}

function dayNumber(day: LocalDay): number {
  return Math.round(Date.UTC(day.y, day.m - 1, day.d) / DAY_MS);
}

export function minutesOf(time: string): number {
  const [h, m] = time.split(':').map(Number);
  return (h ?? 0) * 60 + (m ?? 0);
}

/**
 * Whether an entry takes part: enabled, and a power entry only while the schedule may switch
 * the pump.
 */
export function usable(entry: ScheduleEntry, context: Pick<ScheduleContext, 'power'>): boolean {
  return entry.enabled && (ACTION_SLOT[entry.action] !== 'power' || context.power);
}

export function hasConditions(entry: ScheduleEntry): boolean {
  return CONDITION_KEYS.some((key) => entry[key] !== null);
}

/**
 * The room target an entry sets, or null for another slot.
 */
export function targetOf(
  entry: ScheduleEntry,
  context: Pick<ScheduleContext, 'comfortC' | 'setbackK'>,
): number | null {
  if (entry.action === 'room_comfort') return context.comfortC;
  if (entry.action === 'room_setback') return context.comfortC - context.setbackK;
  if (entry.action === 'room_target') return entry.value;
  return null;
}

interface Occurrence {
  at: number;
  clock: number;
  position: number;
  entry: ScheduleEntry;
}

function occurrencesIn(
  entry: ScheduleEntry,
  position: number,
  from: number,
  to: number,
  zone: string,
): Occurrence[] {
  const days = new Set(entry.days.map((day) => WEEKDAYS.indexOf(day)));
  const clock = minutesOf(entry.time);
  const first = wallOf(from, zone);
  const last = wallOf(to, zone);
  const end = addDays(last, 1);
  const found: Occurrence[] = [];
  for (
    let day: LocalDay = addDays(first, -1);
    dayNumber(day) <= dayNumber(end);
    day = addDays(day, 1)
  ) {
    if (!days.has(weekdayOf(day))) continue;
    const at = instantOf(day.y, day.m, day.d, clock, zone);
    if (at > from && at <= to) found.push({ at, clock, position, entry });
  }
  return found;
}

function ordered(items: Occurrence[]): Occurrence[] {
  return items.sort((a, b) => a.at - b.at || a.clock - b.clock || a.position - b.position);
}

function allOccurrences(context: ScheduleContext, from: number, to: number): Occurrence[] {
  return ordered(
    context.entries.flatMap((entry, position) =>
      usable(entry, context) ? occurrencesIn(entry, position, from, to, context.zone) : [],
    ),
  );
}

function sameSetting(a: ScheduleEntry | undefined, b: ScheduleEntry): boolean {
  return a !== undefined && a.action === b.action && a.value === b.value;
}

function inEffectAt(context: ScheduleContext, ms: number): Map<ScheduleSlot, Occurrence> {
  const from = ms - (LOOKBACK_DAYS + 2) * DAY_MS;
  const held = new Map<ScheduleSlot, Occurrence>();
  for (const item of allOccurrences(context, from, ms))
    held.set(ACTION_SLOT[item.entry.action], item);
  return held;
}

/**
 * The entry in effect per slot at an instant with the occurrence (UTC ms) in effect.
 */
export function activeAt(
  context: ScheduleContext,
  ms: number,
): Map<ScheduleSlot, { entry: ScheduleEntry; since: number }> {
  return new Map(
    [...inEffectAt(context, ms)].map(([slot, item]) => [
      slot,
      { entry: item.entry, since: item.at },
    ]),
  );
}

/**
 * The entry in effect per slot at an instant (conditional entries count as if they hold).
 */
export function inEffect(context: ScheduleContext, ms: number): Map<ScheduleSlot, ScheduleEntry> {
  return new Map([...inEffectAt(context, ms)].map(([slot, item]) => [slot, item.entry]));
}

/**
 * The coming changes in (from, until], as the controller reports them: an occurrence counts
 * when it sets its slot to something else than the entry in effect before it; a conditional
 * entry always counts.
 */
export function changesBetween(context: ScheduleContext, from: number, until: number): Change[] {
  const current = inEffect(context, from);
  const result: Change[] = [];
  for (const item of allOccurrences(context, from, until)) {
    const { entry } = item;
    const slot = ACTION_SLOT[entry.action];
    const conditional = hasConditions(entry);
    if (conditional || !sameSetting(current.get(slot), entry)) {
      result.push({
        slot,
        entryId: entry.id,
        action: entry.action,
        value: entry.value,
        targetC: targetOf(entry, context),
        conditional,
        atMs: item.at,
      });
    }
    current.set(slot, entry);
  }
  return result;
}

/**
 * The Monday 00:00 (local, as an instant) of the week that holds `ms`, and the next Monday.
 */
export function weekBounds(ms: number, zone: string): { start: number; end: number } {
  const wall = wallOf(ms, zone);
  const monday = addDays(wall, -weekdayOf(wall));
  const next = addDays(monday, 7);
  return {
    start: instantOf(monday.y, monday.m, monday.d, 0, zone),
    end: instantOf(next.y, next.m, next.d, 0, zone),
  };
}

function wallMinuteOfWeek(ms: number, zone: string, monday: LocalDay): number {
  const wall = wallOf(ms, zone);
  return (dayNumber(wall) - dayNumber(monday)) * 1440 + wall.minute;
}

/**
 * The periods every slot has in the week of `ms`, in wall-clock minutes from Monday 00:00.
 * The state is computed as in the controller: per slot the latest occurrence at or before a
 * moment is in effect, looking back across the week boundary. Neighbours that set the same
 * thing are merged; a daylight-saving day keeps its wall-clock grid.
 */
export function weekSegments(context: ScheduleContext, ms: number): Segment[] {
  const { start, end } = weekBounds(ms, context.zone);
  const wall = wallOf(start, context.zone);
  const monday: LocalDay = { y: wall.y, m: wall.m, d: wall.d };
  const items = allOccurrences(context, start - (LOOKBACK_DAYS + 2) * DAY_MS, end);
  const bySlot = new Map<ScheduleSlot, Occurrence[]>();
  for (const item of items) {
    const slot = ACTION_SLOT[item.entry.action];
    bySlot.set(slot, [...(bySlot.get(slot) ?? []), item]);
  }
  const segments: Segment[] = [];
  for (const [slot, list] of bySlot) {
    const slotSegments: Segment[] = [];
    let current: Occurrence | null = null;
    let from = 0;
    const close = (to: number) => {
      if (current === null || to <= from) return;
      const { entry } = current;
      const conditional = hasConditions(entry);
      const last = slotSegments[slotSegments.length - 1];
      if (
        last &&
        last.endMin === from &&
        last.action === entry.action &&
        last.value === entry.value &&
        last.conditional === conditional
      )
        last.endMin = to;
      else
        slotSegments.push({
          slot,
          startMin: from,
          endMin: to,
          entryId: entry.id,
          action: entry.action,
          value: entry.value,
          targetC: targetOf(entry, context),
          conditional,
        });
    };
    for (const item of list) {
      if (item.at <= start) {
        current = item;
        continue;
      }
      const at = wallMinuteOfWeek(item.at, context.zone, monday);
      close(Math.min(Math.max(at, from), WEEK_MINUTES));
      from = Math.min(Math.max(at, from), WEEK_MINUTES);
      current = item;
    }
    close(WEEK_MINUTES);
    segments.push(...slotSegments);
  }
  return segments;
}

/**
 * Where an instant falls in its week, in wall-clock minutes from Monday 00:00.
 */
export function weekMinuteOf(ms: number, zone: string): number {
  const { start } = weekBounds(ms, zone);
  const wall = wallOf(start, zone);
  return wallMinuteOfWeek(ms, zone, { y: wall.y, m: wall.m, d: wall.d });
}
