import { describe, expect, it } from 'vitest';
import configJson from '$mock/fixtures/config.json';
import schemaJson from '$mock/fixtures/schema.json';
import type { ConfigDoc, ConfigSchema, ValidateResult } from '$lib/core/types';
import {
  QUICK_FIELDS,
  DAILY_RECHECK_MS,
  RESUME_MAX_AGE_MS,
  appliedFields,
  dailyActive,
  marked,
  queueBlock,
  resumable,
  rateOutcome,
  retryAfter,
  secondsLeft,
  serverCheck,
  undoChanges,
  type QueueInput,
} from './quicksave';

const schema = schemaJson as unknown as ConfigSchema;
const config = configJson as unknown as ConfigDoc;
const COMFORT = 'control_comfort_c';
const active = config.fields[COMFORT]?.value as number;

const input = (patch: Partial<QueueInput> = {}): QueueInput => ({
  changes: { [COMFORT]: active + 0.5 },
  admin: true,
  schema,
  config,
  ...patch,
});

const result = (errors = 0, warnings = 0, field = COMFORT): ValidateResult =>
  ({
    valid: errors === 0,
    errors: Array.from({ length: errors }, () => ({ field, code: 'x', message: '' })),
    warnings: Array.from({ length: warnings }, (_, i) => ({ field, code: `w${i}`, message: '' })),
  }) as unknown as ValidateResult;

describe('quick apply queue: may the draft go now', () => {
  it('applies a quick-only draft for an admin when the values are in range', () => {
    expect(queueBlock(input())).toBeNull();
  });

  it('covers exactly the owner’s list, every one a field of the schema', () => {
    expect([...QUICK_FIELDS].sort()).toEqual(
      [
        'control_away_comfort_lead_s',
        'control_away_target_c',
        'control_boost_default_k',
        'control_boost_default_s',
        'control_comfort_c',
        'control_quiet_enabled',
        'control_quiet_windows',
        'control_stove_enabled',
        'control_summer_off_c',
        'notify_events',
        'notify_house_curve_proposal',
        'notify_language',
        'notify_min_severity',
      ].sort(),
    );
    for (const id of QUICK_FIELDS) expect(schema.fields[id], id).toBeDefined();
  });

  it('applies several quick fields together, and leaves a draft with any other field to the review', () => {
    expect(
      queueBlock(input({ changes: { [COMFORT]: active + 0.5, control_stove_enabled: false } })),
    ).toBeNull();
    expect(
      queueBlock(input({ changes: { [COMFORT]: active + 0.5, control_feedback_kp: 1.5 } })),
    ).toBe('other_changes');
  });

  it('waits for the review when the user is not an admin or that is not known', () => {
    expect(queueBlock(input({ admin: false }))).toBe('not_admin');
    expect(queueBlock(input({ admin: null }))).toBe('admin_unknown');
  });

  it('stops once the day’s applies are used up', () => {
    expect(queueBlock(input({ daily: true }))).toBe('daily_limit');
  });

  it('leaves a value outside the soft range to the review, unless it is an undo', () => {
    expect(queueBlock(input({ changes: { [COMFORT]: 25 } }))).toBe('outside_soft_range');
    expect(queueBlock(input({ changes: { [COMFORT]: 17.5 } }))).toBe('outside_soft_range');
    expect(queueBlock(input({ changes: { [COMFORT]: 25 }, undo: new Set([COMFORT]) }))).toBeNull();
  });

  it('refuses an invalid value, also for an undo', () => {
    expect(queueBlock(input({ changes: { [COMFORT]: 99 } }))).toBe('invalid');
    expect(queueBlock(input({ changes: { [COMFORT]: 'warm' } }))).toBe('invalid');
    expect(queueBlock(input({ changes: { [COMFORT]: 99 }, undo: new Set([COMFORT]) }))).toBe(
      'invalid',
    );
  });

  it('has nothing to do for an empty draft or one that equals the active values', () => {
    expect(queueBlock(input({ changes: {} }))).toBe('no_change');
    expect(queueBlock(input({ changes: { [COMFORT]: active } }))).toBe('no_change');
  });

  it('respects a locked field and needs a schema and configuration', () => {
    const locked: ConfigDoc = {
      ...config,
      fields: { ...config.fields, [COMFORT]: { ...config.fields[COMFORT]!, locked: true } },
    };
    expect(queueBlock(input({ config: locked }))).toBe('locked');
    expect(queueBlock(input({ schema: null }))).toBe('failed');
    expect(queueBlock(input({ config: null }))).toBe('failed');
  });

  it('checks a reset to the default against the default value', () => {
    const unset: ConfigDoc = {
      ...config,
      fields: { ...config.fields, [COMFORT]: { ...config.fields[COMFORT]!, stored: null } },
    };
    expect(queueBlock(input({ changes: { [COMFORT]: null } }))).toBeNull();
    expect(queueBlock(input({ config: unset, changes: { [COMFORT]: null } }))).toBe('no_change');
  });
});

describe('quick apply queue: the server’s check', () => {
  it('goes ahead without warnings and stops on errors', () => {
    expect(serverCheck(result())).toEqual({ acknowledge: [] });
    expect(serverCheck(result(1))).toEqual({ block: 'invalid' });
  });

  it('sends a warning to the review, but acknowledges it for an undo', () => {
    expect(serverCheck(result(0, 1))).toEqual({ block: 'outside_soft_range' });
    expect(serverCheck(result(0, 2), new Set([COMFORT]))).toEqual({ acknowledge: ['w0', 'w1'] });
    expect(serverCheck(result(0, 1, 'control_stove_enabled'), new Set([COMFORT]))).toEqual({
      block: 'outside_soft_range',
    });
  });
});

describe('quick apply queue: the service’s limits', () => {
  it('reads the wait of a refused apply', () => {
    expect(retryAfter({ detail: 'x', retry_after: 42.5 })).toBe(42.5);
    expect(retryAfter({ detail: 'x' })).toBeNull();
    expect(retryAfter(null)).toBeNull();
    expect(retryAfter({ retry_after: -1 })).toBeNull();
  });

  it('waits on the spacing and stops for the day without a retry time', () => {
    expect(rateOutcome({ detail: 'x', retry_after: 12 })).toEqual({ wait: 12 });
    expect(rateOutcome({ detail: 'at most 30 applies per day' })).toBe('daily');
  });

  it('counts whole seconds down to the apply', () => {
    expect(secondsLeft(10_000, 0)).toBe(10);
    expect(secondsLeft(10_000, 9_900)).toBe(1);
    expect(secondsLeft(10_000, 10_000)).toBe(0);
    expect(secondsLeft(10_000, 12_000)).toBe(0);
  });
});

describe('quick apply queue: what an apply took care of', () => {
  it('keeps a field edited again while the apply ran', () => {
    expect(appliedFields({ a: 1, b: [1, 2] }, { a: 1, b: [1, 2] })).toEqual(['a', 'b']);
    expect(appliedFields({ a: 1, b: 2 }, { a: 3, b: 2 })).toEqual(['b']);
    expect(appliedFields({ a: 1 }, {})).toEqual([]);
  });
});

describe('quick save undo', () => {
  it('puts the stored value back, or resets a field that had none', () => {
    const before: ConfigDoc = {
      ...config,
      fields: {
        ...config.fields,
        [COMFORT]: { ...config.fields[COMFORT]!, stored: 21.5 },
        control_stove_enabled: { ...config.fields['control_stove_enabled']!, stored: null },
      },
    };
    expect(undoChanges([COMFORT, 'control_stove_enabled'], before)).toEqual({
      [COMFORT]: 21.5,
      control_stove_enabled: null,
    });
  });
});

describe('quick apply queue: marks and timing', () => {
  it('counts a mark only while the draft holds the marked value', () => {
    const marks = new Map<string, unknown>([
      [COMFORT, 22],
      ['control_quiet_windows', [{ start: '22:00', end: '07:00', level: 2 }]],
    ]);
    expect(
      marked(marks, {
        [COMFORT]: 22,
        control_quiet_windows: [{ start: '22:00', end: '07:00', level: 2 }],
      }),
    ).toEqual(new Set([COMFORT, 'control_quiet_windows']));
    expect(marked(marks, { [COMFORT]: 22.5 })).toEqual(new Set());
  });

  it('applies only fields the user quick-committed', () => {
    expect(queueBlock(input({ queued: new Set([COMFORT]) }))).toBeNull();
    expect(queueBlock(input({ queued: new Set() }))).toBe('other_changes');
    expect(
      queueBlock(
        input({
          changes: { [COMFORT]: active + 0.5, control_stove_enabled: true },
          queued: new Set([COMFORT]),
        }),
      ),
    ).toBe('other_changes');
  });

  it('holds back for an hour after the daily limit', () => {
    expect(dailyActive(null, 0)).toBe(false);
    expect(dailyActive(1000, 1000 + DAILY_RECHECK_MS - 1)).toBe(true);
    expect(dailyActive(1000, 1000 + DAILY_RECHECK_MS)).toBe(false);
  });

  it('resumes a recent queue against the same version only', () => {
    expect(resumable(1000, 1000 + RESUME_MAX_AGE_MS - 1, 3, 3)).toBe(true);
    expect(resumable(1000, 1000 + RESUME_MAX_AGE_MS, 3, 3)).toBe(false);
    expect(resumable(1000, 2000, 3, 4)).toBe(false);
    expect(resumable(1000, 2000, null, 3)).toBe(false);
    expect(resumable(null, 2000, 3, 3)).toBe(false);
    expect(resumable(5000, 2000, 3, 3)).toBe(false);
  });
});
