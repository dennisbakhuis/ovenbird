import { describe, expect, it } from 'vitest';
import { translateOptional, type Language } from '$lib/i18n';
import { asEntries, defaultValue, nextId, serialize } from './parse';
import {
  activeRoomText,
  daysText,
  entryBrief,
  nextChangesText,
  nextChangeText,
  relevantNext,
  whenText,
  whatText,
} from './text';
import { TYPICAL, entry } from './fixtures';

const say =
  (language: Language) =>
  (key: string, params: Record<string, string | number> = {}) =>
    translateOptional(language, key, params) ?? key;
const ZONE = 'Europe/Amsterdam';
const now = Date.parse('2026-12-16T20:00:00Z');
const sayEn = say('en');
const sayNl = say('nl');

describe('next change text', () => {
  const next = {
    action: 'room_setback' as const,
    value: null,
    targetC: 18,
    conditional: false,
    at: '2026-12-16T22:00:00Z',
  };

  it('names the change and the time, in English and Dutch', () => {
    expect(nextChangeText(next, now, ZONE, 'en', sayEn)).toBe('Next: setback 18 °C at 23:00');
    expect(nextChangeText(next, now, ZONE, 'nl', sayNl)).toBe(
      'Volgende: verlaagd naar 18 °C om 23:00',
    );
  });

  it('adds the day when it is not today', () => {
    const tomorrow = {
      ...next,
      action: 'room_comfort' as const,
      targetC: 21,
      at: '2026-12-17T05:30:00Z',
    };
    expect(nextChangeText(tomorrow, now, ZONE, 'en', sayEn)).toBe(
      'Next: comfort 21 °C tomorrow 06:30',
    );
    const later = { ...tomorrow, at: '2026-12-19T05:30:00Z' };
    expect(nextChangeText(later, now, ZONE, 'en', sayEn)).toBe('Next: comfort 21 °C Sat 06:30');
    expect(nextChangeText(later, now, ZONE, 'nl', sayNl)).toBe('Volgende: comfort 21 °C za 06:30');
  });

  it('says when the change depends on conditions', () => {
    expect(nextChangeText({ ...next, conditional: true }, now, ZONE, 'en', sayEn)).toContain(
      'if its conditions hold',
    );
  });

  it('describes the other actions', () => {
    const what = (action: Parameters<typeof whatText>[0]['action'], value: number | null) =>
      whatText({ action, value, targetC: null }, 'en', sayEn);
    expect(what('quiet', 2)).toBe('quiet level 2');
    expect(what('pump_power', 0)).toBe('pump off');
    expect(what('stove_detection', 1)).toBe('wood-stove detection on');
  });
});

describe('active schedule text', () => {
  const active = {
    slot: 'room',
    action: 'room_setback' as const,
    value: null,
    targetC: 18,
    since: '2026-12-16T22:00:00Z',
    paused: null,
    conditional: false,
  };

  it('says since when the setback holds', () => {
    const later = Date.parse('2026-12-17T06:00:00Z');
    expect(activeRoomText(active, later, ZONE, 'en', sayEn)).toBe(
      'Schedule: setback 18 °C since yesterday 23:00',
    );
    expect(activeRoomText(active, Date.parse('2026-12-16T22:30:00Z'), ZONE, 'en', sayEn)).toBe(
      'Schedule: setback 18 °C since 23:00',
    );
  });

  it('says why a scheduled target waits', () => {
    expect(activeRoomText({ ...active, paused: 'stove' }, now, ZONE, 'en', sayEn)).toBe(
      'Schedule: setback 18 °C waits while the wood stove runs',
    );
    expect(activeRoomText({ ...active, paused: 'summer' }, now, ZONE, 'nl', sayNl)).toContain(
      'zomerstand',
    );
    expect(activeRoomText({ ...active, paused: 'room_target' }, now, ZONE, 'en', sayEn)).toContain(
      'boost or away',
    );
  });
});

describe('days and entries', () => {
  it('names the usual sets of days', () => {
    expect(daysText(['mon', 'tue', 'wed', 'thu', 'fri'], 'en', sayEn)).toBe('weekdays');
    expect(daysText(['sat', 'sun'], 'nl', sayNl)).toBe('weekend');
    expect(daysText(['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'], 'nl', sayNl)).toBe(
      'elke dag',
    );
    expect(daysText(['mon', 'wed'], 'en', sayEn)).toBe('Mon, Wed');
  });

  it('formats the time relative to now in the zone', () => {
    expect(whenText(Date.parse('2026-12-16T22:00:00Z'), now, ZONE, 'en', sayEn)).toBe('23:00');
    expect(whenText(Date.parse('2026-12-15T05:00:00Z'), now, ZONE, 'en', sayEn)).toBe(
      'yesterday 06:00',
    );
  });

  it('writes a line for the review', () => {
    expect(entryBrief(TYPICAL[1]!, 'en', sayEn)).toBe('weekdays 22:30 Setback (lower)');
    expect(entryBrief(TYPICAL[4]!, 'en', sayEn)).toBe('every day 22:00 Quiet level 2');
    expect(
      entryBrief(entry({ id: 9, action: 'pump_power', value: 0, enabled: false }), 'en', sayEn),
    ).toBe('every day 07:00 Pump power off (off)');
  });

  it('reads and writes the settings value', () => {
    const raw = [
      { id: 3, days: ['sat', 'mon'], time: '08:00', action: 'quiet', value: 1 },
      { id: 'x' },
      7,
    ];
    const parsed = asEntries(raw);
    expect(parsed).toHaveLength(1);
    expect(parsed[0]!.days).toEqual(['mon', 'sat']);
    expect(parsed[0]!.enabled).toBe(true);
    expect(serialize(parsed)[0]).toMatchObject({ id: 3, outside_above_c: null });
    expect(nextId(parsed)).toBe(1);
    expect(defaultValue('room_target', 21)).toBe(18);
  });
});

describe('next changes per slot', () => {
  const change = (slot: string, action: 'room_setback' | 'pump_power' | 'quiet', at: string) => ({
    slot,
    action,
    value: action === 'pump_power' ? 0 : action === 'quiet' ? 2 : null,
    targetC: action === 'room_setback' ? 18 : null,
    conditional: false,
    at,
  });
  const room = change('room', 'room_setback', '2026-12-16T22:00:00Z');
  const power = change('power', 'pump_power', '2026-12-16T22:30:00Z');
  const quiet = change('quiet', 'quiet', '2026-12-16T21:00:00Z');

  it('keeps a coming pump-off visible behind a room change', () => {
    const picked = relevantNext([quiet, room, power], quiet);
    expect(picked).toEqual([room, power]);
    expect(nextChangesText(picked, now, ZONE, 'en', sayEn)).toBe(
      'Next: setback 18 °C at 23:00 · pump off at 23:30',
    );
    expect(nextChangesText(picked, now, ZONE, 'nl', sayNl)).toContain(' · ');
  });

  it('is the plain line for one change and falls back to the first change', () => {
    expect(nextChangesText([room], now, ZONE, 'en', sayEn)).toBe('Next: setback 18 °C at 23:00');
    expect(relevantNext([quiet], quiet)).toEqual([quiet]);
    expect(relevantNext([], null)).toEqual([]);
    expect(nextChangesText([], now, ZONE, 'en', sayEn)).toBe('');
  });
});
