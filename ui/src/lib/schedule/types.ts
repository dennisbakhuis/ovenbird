import type { Schemas } from '$lib/core/types';

export type ScheduleAction = Schemas['ScheduleActionName'];
export type ScheduleSlot = Schemas['ScheduleSlotName'];
export type Weekday = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun';

export const WEEKDAYS: readonly Weekday[] = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
export const WORKDAYS: readonly Weekday[] = ['mon', 'tue', 'wed', 'thu', 'fri'];
export const WEEKEND: readonly Weekday[] = ['sat', 'sun'];
export const MAX_ENTRIES = 16;
export const MIN_ID = 1;
export const MAX_ID = 99;
export const ROOM_TARGET_MIN_C = 10;
export const ROOM_TARGET_MAX_C = 25;
export const MAX_QUIET_LEVEL = 3;
export const LOOKBACK_DAYS = 8;
export const WEEK_MINUTES = 7 * 1440;

export const ACTIONS: readonly ScheduleAction[] = [
  'room_comfort',
  'room_setback',
  'room_target',
  'quiet',
  'pump_power',
  'stove_detection',
  'summer_switch',
  'day_shift',
];

export const ACTION_SLOT: Readonly<Record<ScheduleAction, ScheduleSlot>> = {
  room_comfort: 'room',
  room_setback: 'room',
  room_target: 'room',
  quiet: 'quiet',
  pump_power: 'power',
  stove_detection: 'stove',
  summer_switch: 'summer',
  day_shift: 'day_shift',
};

export const SLOTS: readonly ScheduleSlot[] = [
  'room',
  'quiet',
  'power',
  'stove',
  'summer',
  'day_shift',
];

export const SWITCH_ACTIONS: ReadonlySet<ScheduleAction> = new Set([
  'pump_power',
  'stove_detection',
  'summer_switch',
  'day_shift',
]);

export type ConditionKey = 'outside_above_c' | 'outside_below_c' | 'room_above_c' | 'room_below_c';
export const CONDITION_KEYS: readonly ConditionKey[] = [
  'outside_above_c',
  'outside_below_c',
  'room_above_c',
  'room_below_c',
];

/** One schedule entry as the settings document holds it (`control_schedule_entries`). */
export interface ScheduleEntry {
  id: number;
  enabled: boolean;
  days: Weekday[];
  time: string;
  action: ScheduleAction;
  value: number | null;
  outside_above_c: number | null;
  outside_below_c: number | null;
  room_above_c: number | null;
  room_below_c: number | null;
}

/** What the engine needs besides the entries. */
export interface ScheduleContext {
  entries: readonly ScheduleEntry[];
  zone: string;
  power: boolean;
  setbackK: number;
  comfortC: number;
}

/** A period of one slot in the week view, in wall-clock minutes from Monday 00:00. */
export interface Segment {
  slot: ScheduleSlot;
  startMin: number;
  endMin: number;
  entryId: number;
  action: ScheduleAction;
  value: number | null;
  targetC: number | null;
  conditional: boolean;
}

/** A coming change, as `GET control/schedule/preview` reports it (without the zone text). */
export interface Change {
  slot: ScheduleSlot;
  entryId: number;
  action: ScheduleAction;
  value: number | null;
  targetC: number | null;
  conditional: boolean;
  atMs: number;
}
