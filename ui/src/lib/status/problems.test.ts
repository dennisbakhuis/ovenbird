import { describe, expect, it } from 'vitest';
import {
  deriveProblems,
  headline,
  undoTarget,
  UNDO_WINDOW_MS,
  type ProblemInput,
} from './problems';

const calm: ProblemInput = {
  alarms: [],
  hold: null,
  checks: { mqtt: 'connected', heishamon: 'alive', ha: 'disabled', history: 'ok', alarms: 'ok' },
  liveLost: false,
  notifyFailing: false,
  mode: 'auto',
  setup: { done: 3, total: 8, requiredLeft: 1 },
};

const kinds = (input: Partial<ProblemInput>) =>
  deriveProblems({ ...calm, ...input }).map((problem) => problem.id);

describe('problem derivation', () => {
  it('has nothing to show when everything is fine', () => {
    expect(kinds({})).toEqual([]);
  });

  it('orders alarms by severity and keeps the order of equal ones', () => {
    const ids = kinds({
      alarms: [
        { code: 'heishamon_restarted', severity: 'info' },
        { code: 'low_flow', severity: 'critical' },
        { code: 'room_sensor_quiet', severity: 'warning' },
        { code: 'pump_error', severity: 'critical' },
      ],
    });
    expect(ids).toEqual([
      'alarm:low_flow',
      'alarm:pump_error',
      'alarm:room_sensor_quiet',
      'alarm:heishamon_restarted',
    ]);
  });

  it('gives an alarm its setting and the actions that fit', () => {
    const [problem] = deriveProblems({
      ...calm,
      alarms: [{ code: 'outlet_overshoot', severity: 'critical' }],
    });
    expect(problem?.field).toBe('control_max_supply_c');
    expect(problem?.actions).toEqual(['pause', 'undo', 'diagnostics', 'help']);
    const [info] = deriveProblems({
      ...calm,
      alarms: [{ code: 'heishamon_restarted', severity: 'info' }],
    });
    expect(info?.field).toBeNull();
    expect(info?.actions).not.toContain('diagnostics');
  });

  it('makes one hold card that replaces the alarms repeating it', () => {
    const ids = kinds({
      hold: { reason: 'foreign_writer', latched: false },
      alarms: [
        { code: 'foreign_writer', severity: 'warning' },
        { code: 'command_hold', severity: 'warning' },
        { code: 'hold_latched', severity: 'warning' },
      ],
    });
    expect(ids).toEqual(['alarm:foreign_writer', 'hold']);
    const [hold] = deriveProblems({ ...calm, hold: { reason: 'foreign_writer', latched: true } });
    expect(hold?.actions).toContain('release');
    expect(hold?.field).toBe('command_hold_s');
  });

  it('turns failing health checks and a lost live connection into cards', () => {
    expect(
      kinds({
        checks: { ...calm.checks, heishamon: 'dead', ha: 'disconnected', history: 'error' },
        liveLost: true,
      }),
    ).toEqual(['link:heishamon', 'live', 'link:ha', 'link:history']);
    expect(kinds({ checks: { ...calm.checks, ha: 'disabled', weather: 'stale' } })).toEqual([]);
  });

  it('adds a notification card unless its alarm is already there', () => {
    expect(kinds({ notifyFailing: true })).toEqual(['notify']);
    expect(
      kinds({ notifyFailing: true, alarms: [{ code: 'notify_failing', severity: 'warning' }] }),
    ).toEqual(['alarm:notify_failing']);
  });

  it('shows the setup card only while not in Auto and a required step is open', () => {
    expect(kinds({ mode: 'shadow' })).toEqual(['setup']);
    expect(kinds({ mode: 'paused' })).toEqual(['setup']);
    expect(kinds({ mode: 'auto' })).toEqual([]);
    expect(kinds({ mode: 'unknown' })).toEqual([]);
    expect(kinds({ mode: 'shadow', setup: { done: 8, total: 8, requiredLeft: 0 } })).toEqual([]);
    expect(kinds({ mode: 'shadow', setup: null })).toEqual([]);
  });
});

describe('headline', () => {
  it('counts problems, otherwise says how ovenbird runs', () => {
    const one = deriveProblems({ ...calm, notifyFailing: true });
    expect(headline(one, 'auto')).toBe('one');
    expect(headline([...one, ...one], 'auto')).toBe('many');
    expect(headline([], 'auto')).toBe('allGood');
    expect(headline([], 'shadow')).toBe('watching');
    expect(headline([], 'paused')).toBe('paused');
    expect(headline([], 'off')).toBe('paused');
    expect(headline([], 'unknown')).toBe('loading');
  });
});

describe('undo target', () => {
  const now = Date.parse('2026-12-16T12:00:00Z');
  const hoursAgo = (h: number) => new Date(now - h * 3_600_000).toISOString();

  it('goes back to the version before the newest applied one, within 48 hours', () => {
    const versions = [
      { version: 12, applied_at: hoursAgo(7) },
      { version: 11, applied_at: hoursAgo(30) },
      { version: 10, applied_at: hoursAgo(90) },
    ];
    expect(undoTarget(versions, now)).toEqual({ from: 12, to: 11 });
  });

  it('is null after 48 hours, without an older version or without versions', () => {
    expect(UNDO_WINDOW_MS).toBe(48 * 3_600_000);
    expect(
      undoTarget(
        [
          { version: 12, applied_at: hoursAgo(49) },
          { version: 11, applied_at: hoursAgo(80) },
        ],
        now,
      ),
    ).toBeNull();
    expect(undoTarget([{ version: 1, applied_at: hoursAgo(1) }], now)).toBeNull();
    expect(undoTarget(null, now)).toBeNull();
    expect(undoTarget([], now)).toBeNull();
  });

  it('ignores versions that were never applied', () => {
    const versions = [
      { version: 13, applied_at: null },
      { version: 12, applied_at: hoursAgo(5) },
      { version: 11, applied_at: hoursAgo(9) },
    ];
    expect(undoTarget(versions, now)).toEqual({ from: 12, to: 11 });
  });
});
