import {
  ACTIONS,
  CONDITION_KEYS,
  MAX_ID,
  WEEKDAYS,
  type ScheduleAction,
  type ScheduleEntry,
  type Weekday,
} from './types';

function numberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

/**
 * Read the settings value of `control_schedule_entries` into entries; anything that is not an
 * entry is left out.
 */
export function asEntries(value: unknown): ScheduleEntry[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((raw): ScheduleEntry[] => {
    if (typeof raw !== 'object' || raw === null) return [];
    const item = raw as Record<string, unknown>;
    const action = ACTIONS.find((a) => a === item['action']);
    const id = numberOrNull(item['id']);
    if (!action || id === null) return [];
    const days = WEEKDAYS.filter(
      (day) => Array.isArray(item['days']) && (item['days'] as unknown[]).includes(day),
    );
    const entry: ScheduleEntry = {
      id,
      enabled: item['enabled'] !== false,
      days,
      time: typeof item['time'] === 'string' ? item['time'] : '07:00',
      action,
      value: numberOrNull(item['value']),
      outside_above_c: null,
      outside_below_c: null,
      room_above_c: null,
      room_below_c: null,
    };
    for (const key of CONDITION_KEYS) entry[key] = numberOrNull(item[key]);
    return [entry];
  });
}

/**
 * A fresh id: the smallest unused one from 1 to 99.
 */
export function nextId(entries: readonly ScheduleEntry[]): number {
  const used = new Set(entries.map((e) => e.id));
  for (let id = 1; id <= MAX_ID; id += 1) if (!used.has(id)) return id;
  return MAX_ID;
}

/**
 * The value a new action starts with.
 */
export function defaultValue(action: ScheduleAction, comfortC: number): number | null {
  if (action === 'room_target') return Math.round(comfortC - 3);
  if (action === 'quiet') return 1;
  if (action === 'room_comfort' || action === 'room_setback') return null;
  return 0;
}

/**
 * Entries as the settings document stores them: weekdays Monday first, no unknown keys.
 */
export function serialize(entries: readonly ScheduleEntry[]): ScheduleEntry[] {
  return entries.map((entry) => ({
    id: entry.id,
    enabled: entry.enabled,
    days: WEEKDAYS.filter((day: Weekday) => entry.days.includes(day)),
    time: entry.time,
    action: entry.action,
    value: entry.value,
    outside_above_c: entry.outside_above_c,
    outside_below_c: entry.outside_below_c,
    room_above_c: entry.room_above_c,
    room_below_c: entry.room_below_c,
  }));
}
