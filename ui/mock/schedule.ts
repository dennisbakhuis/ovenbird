import { activeAt, changesBetween } from '../src/lib/schedule/engine.ts';
import { asEntries } from '../src/lib/schedule/parse.ts';
import {
  ACTION_SLOT,
  MAX_ENTRIES,
  type Change,
  type ScheduleContext,
  type ScheduleEntry,
} from '../src/lib/schedule/types.ts';
import type { ConfigDoc, ControlStatus, Decision, ValidationIssue } from '../src/lib/core/types.ts';
import type { Scenario } from './scenario.ts';

const MINUTE = 60_000;
const DAY = 86_400_000;
const ZONE = 'Europe/Amsterdam';
const WORK = ['mon', 'tue', 'wed', 'thu', 'fri'] as const;
const REST = ['sat', 'sun'] as const;
const ALL = [...WORK, ...REST] as const;

type ScheduleStatus = NonNullable<ControlStatus['schedule']>;
type Active = ScheduleStatus['active'][number];
type Next = NonNullable<ScheduleStatus['next']>;

const entry = (partial: Partial<ScheduleEntry> & Pick<ScheduleEntry, 'id'>): ScheduleEntry => ({
  enabled: true,
  days: [...ALL],
  time: '07:00',
  action: 'room_comfort',
  value: null,
  outside_above_c: null,
  outside_below_c: null,
  room_above_c: null,
  room_below_c: null,
  ...partial,
});

/** A typical week: a weekday and weekend setback and a quiet night. */
export const WEEK_ENTRIES: ScheduleEntry[] = [
  entry({ id: 1, days: [...WORK], time: '06:30', action: 'room_comfort' }),
  entry({ id: 2, days: [...WORK], time: '22:30', action: 'room_setback' }),
  entry({ id: 3, days: [...REST], time: '08:00', action: 'room_comfort' }),
  entry({ id: 4, days: [...REST], time: '23:30', action: 'room_setback' }),
  entry({ id: 5, time: '22:00', action: 'quiet', value: 2 }),
  entry({ id: 6, time: '07:00', action: 'quiet', value: 0 }),
  entry({
    id: 7,
    days: [...WORK],
    time: '13:00',
    action: 'room_target',
    value: 19.5,
    outside_above_c: 12,
  }),
];

/** A scheduled night power-off. */
export const POWER_ENTRIES: ScheduleEntry[] = [
  ...WEEK_ENTRIES.slice(0, 4),
  entry({ id: 5, time: '01:30', action: 'pump_power', value: 0 }),
  entry({ id: 6, time: '05:30', action: 'pump_power', value: 1 }),
];

/**
 * The stored values a schedule scenario starts the configuration with.
 */
export function scheduleStored(scenario: Scenario): Record<string, unknown> {
  if (!scenario.schedule) return {};
  const entries = scenario.schedule === 'power' ? POWER_ENTRIES : WEEK_ENTRIES;
  return {
    control_schedule_enabled: true,
    control_schedule_entries: entries,
    control_schedule_power: scenario.schedule === 'power',
    control_timezone: ZONE,
  };
}

function value(doc: ConfigDoc, id: string): unknown {
  return doc.fields[id]?.value;
}

function contextOf(doc: ConfigDoc): ScheduleContext {
  const zone = value(doc, 'control_timezone');
  const comfort = value(doc, 'control_comfort_c');
  const setback = value(doc, 'control_schedule_setback_k');
  return {
    entries: asEntries(value(doc, 'control_schedule_entries')),
    zone: typeof zone === 'string' && zone !== '' ? zone : ZONE,
    power: value(doc, 'control_schedule_power') === true,
    setbackK: typeof setback === 'number' ? setback : 2,
    comfortC: typeof comfort === 'number' ? comfort : 21,
  };
}

function localText(atMs: number, nowMs: number, zone: string): string {
  const clock = new Intl.DateTimeFormat('en-GB', {
    timeZone: zone,
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });
  const day = new Intl.DateTimeFormat('en-GB', { timeZone: zone, weekday: 'short' });
  const date = (ms: number) => new Intl.DateTimeFormat('en-CA', { timeZone: zone }).format(ms);
  return date(atMs) === date(nowMs)
    ? clock.format(atMs)
    : `${day.format(atMs)} ${clock.format(atMs)}`;
}

const changeBody = (change: Change, nowMs: number, zone: string): Next => ({
  slot: change.slot,
  entry_id: change.entryId,
  action: change.action,
  value: change.value,
  target_c: change.targetC,
  conditional: change.conditional,
  at: new Date(change.atMs).toISOString(),
  local: localText(change.atMs, nowMs, zone),
});

/**
 * The control status' `schedule` block computed from the stored schedule, the way the service
 * does (`schedule:power` pins the power slot to a night off in progress, so the scenario reads
 * the same at any time of day).
 */
export function scheduleStatus(
  doc: ConfigDoc,
  scenario: Scenario,
  now: number,
  stoveOn: boolean,
): ScheduleStatus {
  const context = contextOf(doc);
  const enabled = value(doc, 'control_schedule_enabled') === true && context.entries.length > 0;
  if (!enabled)
    return {
      enabled: false,
      power: context.power,
      setback_k: null,
      timezone: null,
      active: [],
      next: null,
    };
  const pin = scenario.schedule === 'power' && context.power;
  let active: Active[] = [...activeAt(context, now)]
    .map(([slot, item]) => ({
      slot,
      entry_id: item.entry.id,
      action: item.entry.action,
      value: item.entry.value,
      target_c:
        item.entry.action === 'room_comfort'
          ? context.comfortC
          : item.entry.action === 'room_setback'
            ? context.comfortC - context.setbackK
            : item.entry.action === 'room_target'
              ? item.entry.value
              : null,
      conditional:
        item.entry.outside_above_c !== null ||
        item.entry.outside_below_c !== null ||
        item.entry.room_above_c !== null ||
        item.entry.room_below_c !== null,
      since: new Date(item.since).toISOString(),
      paused:
        slot === 'room' && stoveOn && item.entry.action !== 'room_comfort'
          ? ('stove' as const)
          : null,
    }))
    .sort((a, b) => a.slot.localeCompare(b.slot));
  const setback = context.entries.find((e) => e.action === 'room_setback');
  if (scenario.schedule === 'paused' && setback) {
    active = active.filter((a) => a.slot !== 'room');
    active.push({
      slot: 'room',
      entry_id: setback.id,
      action: 'room_setback',
      value: null,
      target_c: context.comfortC - context.setbackK,
      conditional: false,
      since: new Date(now - 60 * MINUTE).toISOString(),
      paused: stoveOn ? 'stove' : null,
    });
  }
  if (pin) {
    const off = context.entries.find((e) => e.action === 'pump_power' && e.value === 0)!;
    active = active.filter((a) => a.slot !== 'power');
    active.push({
      slot: 'power',
      entry_id: off.id,
      action: 'pump_power',
      value: 0,
      target_c: null,
      conditional: false,
      since: new Date(now - 45 * MINUTE).toISOString(),
      paused: null,
    });
  }
  const upcoming = changesBetween(context, now, now + 8 * DAY)[0];
  return {
    enabled: true,
    power: context.power,
    setback_k: context.setbackK,
    timezone: context.zone,
    active,
    next: upcoming ? changeBody(upcoming, now, context.zone) : null,
  };
}

/**
 * `GET control/schedule/preview?days=`: the coming changes, empty while the schedule is off.
 */
export function schedulePreview(doc: ConfigDoc, now: number, days: number) {
  const context = contextOf(doc);
  const enabled = value(doc, 'control_schedule_enabled') === true && context.entries.length > 0;
  return {
    from: new Date(now).toISOString(),
    to: new Date(now + days * DAY).toISOString(),
    timezone: enabled ? context.zone : null,
    changes: enabled
      ? changesBetween(context, now, now + days * DAY).map((c) => changeBody(c, now, context.zone))
      : [],
  };
}

/**
 * The service's rules for the schedule entries in a candidate configuration: per entry value and
 * conditions (path = position), repeated ids, two enabled entries of one slot at one time on a
 * common day, pump entries without the power switch, room conditions without a room sensor.
 */
export function scheduleIssues(
  raw: unknown,
  enabled: boolean,
  power: boolean,
  roomSignal: unknown,
): ValidationIssue[] {
  const field = 'control_schedule_entries';
  if (!Array.isArray(raw)) return [];
  const issues: ValidationIssue[] = [];
  const issue = (code: string, message: string, params: Record<string, unknown>) =>
    issues.push({ field, code, message, params });
  if (raw.length > MAX_ENTRIES) issue('too_many', 'too many entries', { max: MAX_ENTRIES });
  const entries = asEntries(raw);
  entries.forEach((e, index) => {
    const path = String(index);
    if (e.days.length === 0)
      issue('too_few', 'List should have at least 1 item', { path: `${path}.days`, min_length: 1 });
    const bad =
      e.action === 'room_target'
        ? e.value === null || e.value < 10 || e.value > 25
        : e.action === 'quiet'
          ? e.value === null || ![0, 1, 2, 3].includes(e.value)
          : e.action === 'room_comfort' || e.action === 'room_setback'
            ? e.value !== null
            : e.value !== 0 && e.value !== 1;
    if (bad) issue('schedule_value', 'the value does not fit the action', { path });
    const bands: [number | null, number | null][] = [
      [e.outside_above_c, e.outside_below_c],
      [e.room_above_c, e.room_below_c],
    ];
    if (bands.some(([low, high]) => low !== null && high !== null && low >= high))
      issue('schedule_condition', 'the conditions leave no band', { path });
  });
  if (!enabled) return issues;
  const seen = new Set<number>();
  entries.forEach((e, index) => {
    if (seen.has(e.id))
      issue('schedule_id_repeated', 'id used twice', { id: e.id, path: String(index) });
    seen.add(e.id);
  });
  const live = entries.map((e, index) => ({ e, index })).filter(({ e }) => e.enabled);
  live.forEach(({ e, index }, position) => {
    const clash = live
      .slice(0, position)
      .find(
        ({ e: o }) =>
          ACTION_SLOT[o.action] === ACTION_SLOT[e.action] &&
          o.time === e.time &&
          o.days.some((d) => e.days.includes(d)),
      );
    if (clash)
      issue('schedule_clash', 'two entries at the same time', {
        id: e.id,
        other: clash.e.id,
        path: String(index),
      });
    if (e.action === 'pump_power' && !power)
      issue('schedule_power_off', 'needs control_schedule_power', {
        id: e.id,
        path: String(index),
      });
    if ((e.room_above_c !== null || e.room_below_c !== null) && !roomSignal)
      issue('room_signal_required', 'a room condition needs a room sensor', {});
  });
  return issues;
}

/**
 * A decision under a schedule scenario: the schedule's keys in the controller state and its
 * clause in the note, for the entries in effect now.
 */
export function withScheduleDecision(decision: Decision, status: ScheduleStatus): Decision {
  if (!status.enabled || status.active.length === 0) return decision;
  const state: Record<string, string | number | boolean | null> = {};
  let clause = '';
  for (const item of status.active) {
    state[`schedule_${item.slot}_entry`] = item.entry_id;
    state[`schedule_${item.slot}`] =
      item.slot === 'room'
        ? (item.target_c ?? 0)
        : item.slot === 'quiet'
          ? (item.value ?? 0)
          : (item.value ?? 0);
    if (item.slot === 'room') {
      state['schedule_room_paused'] = item.paused;
      if (item.paused === null && item.action !== 'room_comfort')
        clause = `schedule: ${item.action === 'room_setback' ? 'setback' : 'room target'} ${(item.target_c ?? 0).toFixed(1)} °C since ${new Date(item.since).toISOString().slice(11, 16)} (entry ${item.entry_id})`;
    }
  }
  return {
    ...decision,
    note: clause ? `${clause}; ${decision.note}` : decision.note,
    record: {
      ...decision.record,
      controller_state: { ...decision.record.controller_state, ...state },
      note: clause ? `${clause}; ${decision.record.note}` : decision.record.note,
    },
  };
}
