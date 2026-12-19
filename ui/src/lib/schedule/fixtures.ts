import type { ScheduleContext, ScheduleEntry, Weekday } from './types';

const ALL: Weekday[] = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];

export function entry(partial: Partial<ScheduleEntry> & Pick<ScheduleEntry, 'id'>): ScheduleEntry {
  return {
    enabled: true,
    days: ALL,
    time: '07:00',
    action: 'room_comfort',
    value: null,
    outside_above_c: null,
    outside_below_c: null,
    room_above_c: null,
    room_below_c: null,
    ...partial,
  };
}

const WORK: Weekday[] = ['mon', 'tue', 'wed', 'thu', 'fri'];
const REST: Weekday[] = ['sat', 'sun'];

/** The entries the Python core generated `fixtures/core-changes.json` from. */
export const CORE_ENTRIES: ScheduleEntry[] = [
  entry({ id: 1, days: WORK, time: '06:30', action: 'room_comfort' }),
  entry({ id: 2, days: WORK, time: '23:00', action: 'room_setback' }),
  entry({ id: 3, days: REST, time: '08:00', action: 'room_comfort' }),
  entry({ id: 4, days: REST, time: '23:30', action: 'room_setback' }),
  entry({ id: 5, time: '22:00', action: 'quiet', value: 2 }),
  entry({ id: 6, time: '06:00', action: 'quiet', value: 0 }),
  entry({ id: 7, days: ['sun'], time: '02:30', action: 'room_target', value: 17 }),
  entry({ id: 8, time: '01:00', action: 'room_target', value: 16, outside_below_c: 3 }),
  entry({ id: 9, time: '03:00', action: 'pump_power', value: 0 }),
];

export const CORE_CONTEXT: ScheduleContext = {
  entries: CORE_ENTRIES,
  zone: 'Europe/Amsterdam',
  power: true,
  setbackK: 2,
  comfortC: 21,
};

/** A typical week: setback at night, comfort in the morning, a quiet night. */
export const TYPICAL: ScheduleEntry[] = [
  entry({ id: 1, days: WORK, time: '06:30', action: 'room_comfort' }),
  entry({ id: 2, days: WORK, time: '22:30', action: 'room_setback' }),
  entry({ id: 3, days: REST, time: '08:00', action: 'room_comfort' }),
  entry({ id: 4, days: REST, time: '23:30', action: 'room_setback' }),
  entry({ id: 5, time: '22:00', action: 'quiet', value: 2 }),
  entry({ id: 6, time: '07:00', action: 'quiet', value: 0 }),
];
