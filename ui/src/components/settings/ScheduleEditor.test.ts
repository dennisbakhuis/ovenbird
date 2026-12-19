// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { ValidationIssue } from '$lib/core/types';
import { TYPICAL, entry } from '$lib/schedule/fixtures';
import type { ScheduleEntry } from '$lib/schedule/types';
import ScheduleEditor from './ScheduleEditor.svelte';

afterEach(cleanup);

const NOW = Date.parse('2026-12-16T12:00:00Z');

function mount(entries: ScheduleEntry[], extra: Record<string, unknown> = {}) {
  const onchange = vi.fn();
  render(ScheduleEditor, {
    entries,
    onchange,
    enabled: true,
    power: false,
    comfortC: 21,
    setbackK: 2,
    recheckS: 1800,
    zone: 'Europe/Amsterdam',
    saved: false,
    nowMs: NOW,
    ...extra,
  });
  return onchange;
}

describe('ScheduleEditor', () => {
  it('shows the week and one row per entry', () => {
    mount(TYPICAL);
    expect(screen.getByTestId('schedule-week')).toBeTruthy();
    expect(screen.getByTestId('schedule-count').textContent).toBe('6 of 16');
    expect(screen.getByTestId('schedule-summary-2').textContent).toContain('22:30');
    expect(screen.getByTestId('schedule-summary-2').textContent).toContain('setback 19 °C');
  });

  it('adds an entry with a free id', async () => {
    const onchange = mount(TYPICAL);
    await fireEvent.click(screen.getByTestId('schedule-add'));
    const next = onchange.mock.calls[0]![0] as ScheduleEntry[];
    expect(next).toHaveLength(7);
    expect(next[6]).toMatchObject({ id: 7, action: 'room_setback', enabled: true });
    expect(next[6]!.days).toHaveLength(7);
  });

  it('stops at the maximum', () => {
    const many = Array.from({ length: 16 }, (_, i) => entry({ id: i + 1, time: '07:00' }));
    mount(many);
    expect((screen.getByTestId('schedule-add') as HTMLButtonElement).disabled).toBe(true);
  });

  it('duplicates and deletes an entry', async () => {
    const onchange = mount(TYPICAL);
    await fireEvent.click(screen.getByTestId('schedule-dupe-2'));
    const copied = onchange.mock.calls[0]![0] as ScheduleEntry[];
    expect(copied).toHaveLength(7);
    expect(copied[2]).toMatchObject({ id: 7, time: '22:30', action: 'room_setback' });
    await fireEvent.click(screen.getByTestId('schedule-delete-1'));
    expect((onchange.mock.calls[1]![0] as ScheduleEntry[]).map((e) => e.id)).toEqual([
      2, 3, 4, 5, 6,
    ]);
  });

  it('switches an entry off', async () => {
    const onchange = mount(TYPICAL);
    await fireEvent.click(screen.getByTestId('schedule-enabled-1'));
    expect((onchange.mock.calls[0]![0] as ScheduleEntry[])[0]!.enabled).toBe(false);
  });

  it('sets the days with the shortcuts and the chips', async () => {
    const onchange = mount(TYPICAL);
    await fireEvent.click(screen.getByTestId('schedule-preset-weekend-1'));
    expect((onchange.mock.calls[0]![0] as ScheduleEntry[])[0]!.days).toEqual(['sat', 'sun']);
    await fireEvent.click(screen.getByTestId('schedule-day-1-fri'));
    expect((onchange.mock.calls[1]![0] as ScheduleEntry[])[0]!.days).toEqual([
      'mon',
      'tue',
      'wed',
      'thu',
    ]);
  });

  it('takes the value that fits the action', async () => {
    const onchange = mount(TYPICAL);
    const select = within(screen.getByTestId('schedule-entry-1')).getByTestId('schedule-action-1');
    await fireEvent.change(select, { target: { value: 'room_target' } });
    expect((onchange.mock.calls[0]![0] as ScheduleEntry[])[0]).toMatchObject({
      action: 'room_target',
      value: 18,
    });
    expect(screen.getByTestId('schedule-setback-note-2').textContent).toContain('19 °C');
  });

  it('offers pump power only when the schedule may switch the pump', () => {
    mount([entry({ id: 1, action: 'pump_power', value: 0 })]);
    const option = within(screen.getByTestId('schedule-action-1')).getByText('Pump power');
    expect((option as HTMLOptionElement).disabled).toBe(true);
    expect(screen.getByTestId('schedule-power-locked-1')).toBeTruthy();
  });

  it('warns on a power entry that may act', () => {
    mount([entry({ id: 1, action: 'pump_power', value: 0 })], { power: true });
    expect(screen.getByTestId('schedule-power-warning-1').textContent).toContain('wall panel');
  });

  it('puts the service issues on the entry they belong to', () => {
    const issues: ValidationIssue[] = [
      {
        field: 'control_schedule_entries',
        code: 'schedule_clash',
        message: '',
        params: { id: 2, other: 1, path: '1' },
      },
      {
        field: 'control_schedule_entries',
        code: 'schedule_value',
        message: '',
        params: { path: '4' },
      },
    ];
    mount(TYPICAL, { issues });
    expect(
      within(screen.getByTestId('schedule-entry-2')).getByTestId('schedule-issue-2').textContent,
    ).toContain('same time');
    expect(
      within(screen.getByTestId('schedule-entry-5')).getByTestId('schedule-issue-5'),
    ).toBeTruthy();
    expect(screen.queryByTestId('schedule-issue-1')).toBeNull();
  });

  it('puts a room signal issue on the entries with a room condition', () => {
    const entries = [entry({ id: 1, room_below_c: 20 }), entry({ id: 2, time: '08:00' })];
    mount(entries, {
      issues: [
        {
          field: 'control_schedule_entries',
          code: 'room_signal_required',
          message: '',
          params: {},
        },
      ],
    });
    expect(screen.getByTestId('schedule-issue-1').textContent).toContain('room sensor');
    expect(screen.queryByTestId('schedule-issue-2')).toBeNull();
  });

  it('says the schedule is off', () => {
    mount(TYPICAL, { enabled: false });
    expect(screen.getByTestId('schedule-off-note')).toBeTruthy();
  });
});
