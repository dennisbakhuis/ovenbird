import { describe, expect, it } from 'vitest';
import type { DecisionRecord } from '$lib/core/types';
import { numberFormats, scheduleFacts } from './explain';
import { termField } from './settingLinks';

const record = (state: Record<string, unknown>) =>
  ({ controller_state: state, terms: [], note: '' }) as unknown as DecisionRecord;

describe('scheduleFacts', () => {
  const fmt = numberFormats('en');

  it('has one fact per slot that has an entry, with the entry id', () => {
    const facts = scheduleFacts(
      record({
        schedule_room_entry: 2,
        schedule_room: 19,
        schedule_room_paused: null,
        schedule_quiet_entry: 5,
        schedule_quiet: 2,
      }),
      fmt,
    );
    expect(facts.map((f) => [f.params['slot'], f.params['entry'], f.params['value']])).toEqual([
      ['room', 2, '19'],
      ['quiet', 5, '2'],
    ]);
    expect(facts[0]!.params['paused']).toBe('');
  });

  it('carries why a room target waits', () => {
    const [fact] = scheduleFacts(
      record({ schedule_room_entry: 2, schedule_room: 19, schedule_room_paused: 'stove' }),
      fmt,
    );
    expect(fact!.params['paused']).toBe('stove');
  });

  it('has no facts without a schedule, and the term links to the entries', () => {
    expect(scheduleFacts(record({}), fmt)).toEqual([]);
    expect(termField('schedule')).toBe('control_schedule_entries');
  });
});
