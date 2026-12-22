import { describe, expect, it } from 'vitest';
import { scheduleIssues, schedulePreview, scheduleStatus, WEEK_ENTRIES } from '$mock/schedule';
import type { ConfigDoc } from '$lib/core/types';

const doc = (values: Record<string, unknown>) =>
  ({
    fields: Object.fromEntries(Object.entries(values).map(([k, value]) => [k, { value }])),
  }) as unknown as ConfigDoc;
const NOW = Date.parse('2026-12-16T12:00:00Z');
const ENABLED = doc({
  control_schedule_enabled: true,
  control_schedule_entries: WEEK_ENTRIES,
  control_timezone: 'Europe/Amsterdam',
});

describe('mock schedule', () => {
  it('refuses an entry without a weekday like the service', () => {
    const entries = WEEK_ENTRIES.map((e, i) => (i === 1 ? { ...e, days: [] } : e));
    const found = scheduleIssues(entries, true, true, 'sensor');
    expect(found).toContainEqual(
      expect.objectContaining({ code: 'too_few', params: { path: '1.days', min_length: 1 } }),
    );
  });

  it('is empty while the schedule is off', () => {
    const off = doc({ control_schedule_enabled: false, control_schedule_entries: WEEK_ENTRIES });
    expect(scheduleStatus(off, {}, NOW, false)).toMatchObject({
      enabled: false,
      active: [],
      next: null,
    });
    expect(schedulePreview(off, NOW, 7).changes).toEqual([]);
  });

  it('reports the same next change in the status and the preview', () => {
    const status = scheduleStatus(ENABLED, { schedule: 'week' }, NOW, false);
    const preview = schedulePreview(ENABLED, NOW, 7);
    expect(status.next).toEqual(preview.changes[0]);
    expect(status.active.map((a) => a.slot)).toEqual(['quiet', 'room']);
  });

  it('pauses the setback under a wood stove', () => {
    const status = scheduleStatus(ENABLED, { schedule: 'paused', stove: 'active' }, NOW, true);
    expect(status.active.find((a) => a.slot === 'room')).toMatchObject({
      action: 'room_setback',
      paused: 'stove',
    });
  });

  it('finds the same problems as the service', () => {
    const clash = [
      { ...WEEK_ENTRIES[1]!, id: 20, time: '06:30', action: 'room_setback' },
      WEEK_ENTRIES[0]!,
    ];
    expect(
      scheduleIssues(clash, true, false, 'ha/room').map((i) => [i.code, i.params['path']]),
    ).toEqual([['schedule_clash', '1']]);
    const bad = [
      { ...WEEK_ENTRIES[4]!, value: 4 },
      { ...WEEK_ENTRIES[0]!, outside_above_c: 5, outside_below_c: 2 },
    ];
    expect(scheduleIssues(bad, false, false, null).map((i) => [i.code, i.params['path']])).toEqual([
      ['schedule_value', '0'],
      ['schedule_condition', '1'],
    ]);
    const power = [
      { ...WEEK_ENTRIES[0]!, action: 'pump_power', value: 0 },
      { ...WEEK_ENTRIES[5]!, room_below_c: 19 },
    ];
    expect(scheduleIssues(power, true, false, null).map((i) => i.code)).toEqual([
      'schedule_power_off',
      'room_signal_required',
    ]);
    expect(
      scheduleIssues([WEEK_ENTRIES[0], WEEK_ENTRIES[0]], true, false, null).map((i) => i.code),
    ).toContain('schedule_id_repeated');
  });
});
