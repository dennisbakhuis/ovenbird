import type { Language } from '$lib/i18n';
import { formatNumber } from '$lib/core/format';
import { minus } from '$lib/core/minus';
import { wallOf } from './engine';
import {
  ACTION_SLOT,
  WEEKDAYS,
  WORKDAYS,
  WEEKEND,
  type ScheduleAction,
  type ScheduleEntry,
  type Weekday,
} from './types';

export type Say = (key: string, params?: Record<string, string | number>) => string;

export interface Described {
  action: ScheduleAction;
  value: number | null;
  targetC: number | null;
}

/**
 * The name of a weekday in the UI language (Monday first).
 */
export function weekdayName(
  day: Weekday,
  language: Language,
  style: 'short' | 'long' = 'short',
): string {
  const index = WEEKDAYS.indexOf(day);
  return new Intl.DateTimeFormat(language, { weekday: style, timeZone: 'UTC' }).format(
    new Date(Date.UTC(2024, 0, 1 + index)),
  );
}

function sameDays(a: readonly Weekday[], b: readonly Weekday[]): boolean {
  return a.length === b.length && b.every((day) => a.includes(day));
}

/**
 * Weekdays as text: "every day", "weekdays", "weekend", otherwise the short names.
 */
export function daysText(days: readonly Weekday[], language: Language, say: Say): string {
  if (sameDays(days, WEEKDAYS)) return say('scheduleDaysAll');
  if (sameDays(days, WORKDAYS)) return say('scheduleDaysWork');
  if (sameDays(days, WEEKEND)) return say('scheduleDaysWeekend');
  return WEEKDAYS.filter((day) => days.includes(day))
    .map((day) => weekdayName(day, language))
    .join(', ');
}

/**
 * A temperature as "18 °C" or "18,5 °C".
 */
export function degrees(value: number, language: Language): string {
  return `${minus(formatNumber(value, Number.isInteger(value) ? 0 : 1, language))} °C`;
}

/**
 * What an entry or change sets, as a short phrase: "setback 18 °C", "quiet level 2", "pump off".
 */
export function whatText(item: Described, language: Language, say: Say): string {
  switch (item.action) {
    case 'room_comfort':
    case 'room_setback':
    case 'room_target':
      return say(`scheduleWhat_${item.action}`, {
        c: item.targetC === null ? '–' : degrees(item.targetC, language),
      });
    case 'quiet':
      return say('scheduleWhat_quiet', { level: item.value ?? 0 });
    default:
      return say(`scheduleWhat_${item.action}_${item.value === 1 ? 'on' : 'off'}`);
  }
}

/**
 * When something happens relative to now: "23:00", "tomorrow 06:00", "yesterday 23:00" or
 * "Tue 07:00", in the schedule's zone.
 */
export function whenText(
  atMs: number,
  nowMs: number,
  zone: string,
  language: Language,
  say: Say,
): string {
  const at = wallOf(atMs, zone);
  const now = wallOf(nowMs, zone);
  const time = `${String(Math.floor(at.minute / 60)).padStart(2, '0')}:${String(at.minute % 60).padStart(2, '0')}`;
  const diff =
    Math.round(Date.UTC(at.y, at.m - 1, at.d) / 86_400_000) -
    Math.round(Date.UTC(now.y, now.m - 1, now.d) / 86_400_000);
  if (diff === 0) return time;
  if (diff === 1) return say('scheduleTomorrow', { time });
  if (diff === -1) return say('scheduleYesterday', { time });
  const weekday = WEEKDAYS[(new Date(Date.UTC(at.y, at.m - 1, at.d)).getUTCDay() + 6) % 7]!;
  return `${weekdayName(weekday, language)} ${time}`;
}

export interface NextChange extends Described {
  at: string;
  conditional: boolean;
}

/**
 * The "Next: setback 18 °C at 23:00" line, with the day when it is not today.
 */
export function nextChangeText(
  next: NextChange,
  nowMs: number,
  zone: string,
  language: Language,
  say: Say,
): string {
  const atMs = Date.parse(next.at);
  const when = whenText(atMs, nowMs, zone, language, say);
  const sameDay = /^\d{2}:\d{2}$/.test(when);
  return say(next.conditional ? 'scheduleNextConditional' : 'scheduleNext', {
    what: whatText(next, language, say),
    when: sameDay ? say('scheduleAtTime', { time: when }) : when,
  });
}

export interface SlottedChange extends NextChange {
  slot: string;
}

const RELEVANT_SLOTS: readonly string[] = ['room', 'power'];

/**
 * The changes worth naming on Home: the next room change and the next pump power change, in
 * time order, so a coming pump-off does not hide behind a room change. Without either, the
 * first change of any slot.
 */
export function relevantNext(
  changes: readonly SlottedChange[],
  first: SlottedChange | null,
): SlottedChange[] {
  const ordered = [...changes].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const picked = RELEVANT_SLOTS.map((slot) => ordered.find((c) => c.slot === slot)).filter(
    (c): c is SlottedChange => c !== undefined,
  );
  if (picked.length > 0) return picked.sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const any = ordered[0] ?? first;
  return any === null || any === undefined ? [] : [any];
}

/**
 * "Next: setback 18 °C at 23:00 · pump off at 23:30" for several changes, the plain
 * "Next: …" line for one, an empty string for none.
 */
export function nextChangesText(
  items: readonly NextChange[],
  nowMs: number,
  zone: string,
  language: Language,
  say: Say,
): string {
  const [only] = items;
  if (only === undefined) return '';
  if (items.length === 1) return nextChangeText(only, nowMs, zone, language, say);
  const list = items
    .map((item) => {
      const when = whenText(Date.parse(item.at), nowMs, zone, language, say);
      const at = /^\d{2}:\d{2}$/.test(when) ? say('scheduleAtTime', { time: when }) : when;
      const base = `${whatText(item, language, say)} ${at}`;
      return item.conditional ? `${base} ${say('scheduleIfConditions')}` : base;
    })
    .join(' · ');
  return say('scheduleNextList', { list });
}

export interface ActiveItem extends Described {
  slot: string;
  since: string;
  paused: 'stove' | 'summer' | 'room_target' | null;
  conditional: boolean;
}

/**
 * The line that explains the room target: "Schedule: setback 18 °C since 23:00", or why a
 * scheduled target waits (wood stove, summer switch, boost or away).
 */
export function activeRoomText(
  active: ActiveItem,
  nowMs: number,
  zone: string,
  language: Language,
  say: Say,
): string {
  const what = whatText(active, language, say);
  if (active.paused) return say(`schedulePaused_${active.paused}`, { what });
  const since = whenText(Date.parse(active.since), nowMs, zone, language, say);
  return say('scheduleSince', { what, since });
}

/**
 * One entry as a line for the review: "Weekdays 23:00 setback 19 °C (entry 2)".
 */
export function entryLine(
  entry: ScheduleEntry,
  context: { comfortC: number; setbackK: number },
  language: Language,
  say: Say,
): string {
  const target =
    entry.action === 'room_comfort'
      ? context.comfortC
      : entry.action === 'room_setback'
        ? context.comfortC - context.setbackK
        : entry.action === 'room_target'
          ? entry.value
          : null;
  const what = whatText(
    { action: entry.action, value: entry.value, targetC: target },
    language,
    say,
  );
  const off = entry.enabled ? '' : ` ${say('scheduleEntryOffShort')}`;
  return `${daysText(entry.days, language, say)} ${entry.time} ${what}${off}`;
}

export function slotOf(action: ScheduleAction) {
  return ACTION_SLOT[action];
}

/**
 * One entry in a few words for the review of changes: "weekdays 23:00 Setback (lower)",
 * "every day 22:00 Quiet level 2", "every day 01:30 Pump power off".
 */
export function entryBrief(entry: ScheduleEntry, language: Language, say: Say): string {
  const value =
    entry.action === 'room_target' && entry.value !== null
      ? ` ${degrees(entry.value, language)}`
      : entry.action === 'quiet'
        ? ` ${entry.value ?? 0}`
        : entry.action !== 'room_comfort' && entry.action !== 'room_setback'
          ? ` ${say(entry.value === 1 ? 'scheduleOn' : 'scheduleOff').toLowerCase()}`
          : '';
  const off = entry.enabled ? '' : ` ${say('scheduleEntryOffShort')}`;
  return `${daysText(entry.days, language, say)} ${entry.time} ${say(`scheduleAction_${entry.action}`)}${value}${off}`;
}
