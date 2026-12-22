import type { ModeKey } from '$lib/core/mode';
import type { Alarm, ConfigVersion, Severity } from '$lib/core/types';

export type ProblemKind = 'alarm' | 'hold' | 'link' | 'live' | 'notify' | 'setup';

export type ProblemAction =
  'release' | 'pause' | 'resume' | 'undo' | 'diagnostics' | 'help' | 'setup';

export interface Problem {
  id: string;
  kind: ProblemKind;
  severity: Severity;
  /** The alarm code, the hold reason or the failing health check. */
  code: string | null;
  /** The setting that drives it, when known. */
  field: string | null;
  actions: ProblemAction[];
}

export interface HoldFact {
  reason: string;
  latched: boolean;
}

/** The hold reasons the service sets for a foreign writer and for a failed verification. */
export const HOLD_REASONS = ['foreign writer', 'verification failed'] as const;

/**
 * The command hold of the adapter, or null. `adapter.hold` also carries the mode and board
 * problems, which are not holds one can release (their own alarm explains them): a hold is a
 * foreign-writer or verification hold, or one with an end or a latch.
 */
export function holdFact(
  adapter: { hold: string | null; hold_latched: boolean; hold_until: string | null } | null,
): HoldFact | null {
  if (adapter === null || adapter.hold === null) return null;
  const known = (HOLD_REASONS as readonly string[]).includes(adapter.hold);
  if (!known && !adapter.hold_latched && adapter.hold_until === null) return null;
  return { reason: known ? adapter.hold : 'other', latched: adapter.hold_latched };
}

export interface SetupFact {
  done: number;
  total: number;
  requiredLeft: number;
}

export interface ProblemInput {
  alarms: readonly Pick<Alarm, 'code' | 'severity'>[];
  hold: HoldFact | null;
  checks: Record<string, string> | null;
  liveLost: boolean;
  notifyFailing: boolean;
  mode: ModeKey;
  setup: SetupFact | null;
}

/** The setting behind an alarm's threshold or source, by alarm code. */
export const ALARM_FIELD: Readonly<Record<string, string>> = {
  outlet_overshoot: 'control_max_supply_c',
  setpoint_above_max: 'control_max_supply_c',
  correction_failed: 'control_max_supply_c',
  low_flow_defrost: 'safety_defrost_low_flow',
  room_below_floor: 'safety_room_floor_k',
  room_sensor_silent: 'control_room_signal',
  room_sensor_quiet: 'control_room_signal',
  room_report_overdue: 'control_room_signal',
  room_implausible: 'control_room_signal',
  outside_sensor_stale: 'control_outside_signal',
  outside_sensor_implausible: 'control_outside_signal',
  ha_link_down: 'ha_url',
  mqtt_connection_reverted: 'mqtt_host',
  mqtt_revert_failed: 'mqtt_host',
  notify_failing: 'notify_min_severity',
  foreign_writer: 'command_hold_s',
  hold_latched: 'command_latch_after',
};

const HOLD_ALARMS: ReadonlySet<string> = new Set(['command_hold', 'hold_latched']);
const ORDER: Record<Severity, number> = { critical: 0, warning: 1, info: 2 };

/** Health checks that make a problem card when they are not fine, and how serious it is. */
const CHECK_SEVERITY: Readonly<Record<string, Severity>> = {
  heishamon: 'critical',
  mqtt: 'critical',
  history: 'warning',
  ha: 'warning',
};
const CHECK_FINE: ReadonlySet<string> = new Set([
  'alive',
  'connected',
  'ok',
  'disabled',
  'starting',
]);
const CHECK_FIELD: Readonly<Record<string, string>> = {
  heishamon: 'heishamon_base',
  mqtt: 'mqtt_host',
  ha: 'ha_url',
};

function alarmActions(code: string, severity: Severity): ProblemAction[] {
  const actions: ProblemAction[] = [];
  if (severity === 'critical') actions.push('pause');
  if (severity !== 'info') actions.push('undo');
  if (severity !== 'info') actions.push('diagnostics');
  actions.push('help');
  return code === 'hold_latched' ? ['release', ...actions] : actions;
}

/**
 * The problems to show on Status, most serious first: active alarms, the command hold, health
 * checks that fail, a lost live connection, failing notifications and an unfinished setup. A
 * hold card replaces the alarms that only repeat it; a notification card is left out when the
 * alarm for it is active.
 */
export function deriveProblems(input: ProblemInput): Problem[] {
  const found: Problem[] = [];
  const hold = input.hold;
  for (const alarm of input.alarms) {
    if (hold !== null && HOLD_ALARMS.has(alarm.code)) continue;
    found.push({
      id: `alarm:${alarm.code}`,
      kind: 'alarm',
      severity: alarm.severity,
      code: alarm.code,
      field: ALARM_FIELD[alarm.code] ?? null,
      actions: alarmActions(alarm.code, alarm.severity),
    });
  }
  if (hold !== null) {
    found.push({
      id: 'hold',
      kind: 'hold',
      severity: 'warning',
      code: hold.reason,
      field: ALARM_FIELD['foreign_writer'] ?? null,
      actions: ['release', 'pause', 'undo', 'diagnostics', 'help'],
    });
  }
  if (input.liveLost) {
    found.push({
      id: 'live',
      kind: 'live',
      severity: 'warning',
      code: null,
      field: null,
      actions: ['help'],
    });
  }
  for (const [name, state] of Object.entries(input.checks ?? {})) {
    const severity = CHECK_SEVERITY[name];
    if (severity === undefined || CHECK_FINE.has(state)) continue;
    found.push({
      id: `link:${name}`,
      kind: 'link',
      severity,
      code: name,
      field: CHECK_FIELD[name] ?? null,
      actions: ['undo', 'diagnostics', 'help'],
    });
  }
  const notifyAlarm = input.alarms.some((alarm) => alarm.code === 'notify_failing');
  if (input.notifyFailing && !notifyAlarm) {
    found.push({
      id: 'notify',
      kind: 'notify',
      severity: 'warning',
      code: null,
      field: 'notify_min_severity',
      actions: ['diagnostics', 'help'],
    });
  }
  const notInAuto = input.mode !== 'auto' && input.mode !== 'unknown';
  if (notInAuto && input.setup !== null && input.setup.requiredLeft > 0) {
    found.push({
      id: 'setup',
      kind: 'setup',
      severity: 'info',
      code: null,
      field: null,
      actions: ['setup', 'help'],
    });
  }
  return found
    .map((problem, index) => ({ problem, index }))
    .sort((a, b) => ORDER[a.problem.severity] - ORDER[b.problem.severity] || a.index - b.index)
    .map(({ problem }) => problem);
}

/**
 * The problems that count in the headline: an info-severity card (a notice such as a board
 * restart, or the unfinished setup) is shown but is not a problem.
 */
export function countedProblems(problems: readonly Problem[]): Problem[] {
  return problems.filter((problem) => problem.severity !== 'info');
}

export type Headline = 'allGood' | 'watching' | 'paused' | 'loading' | 'one' | 'many';

/**
 * What the headline says: the problem count when there are problems, otherwise how ovenbird is
 * running (info cards do not count; all good in Auto, watching only in Shadow, paused or off).
 */
export function headline(problems: readonly Problem[], mode: ModeKey): Headline {
  const real = countedProblems(problems).length;
  if (real === 1) return 'one';
  if (real > 1) return 'many';
  if (mode === 'unknown') return 'loading';
  if (mode === 'shadow') return 'watching';
  return mode === 'auto' ? 'allGood' : 'paused';
}

export const UNDO_WINDOW_MS = 48 * 3_600_000;

export interface UndoTarget {
  from: number;
  to: number;
}

/**
 * The version "Undo last settings change" goes back to: its parent, offered only while the newest
 * version is a change made in the app (not a rollback, reset or seed) from the last 48 hours.
 * The newest version counts whether or not it has taken effect yet, so right after saving the
 * undo never reaches past it.
 */
export function undoTarget(
  versions:
    readonly Pick<ConfigVersion, 'version' | 'origin' | 'created_at' | 'applied_at'>[] | null,
  nowMs: number,
): UndoTarget | null {
  const [latest, parent] = [...(versions ?? [])].sort((a, b) => b.version - a.version);
  if (!latest || !parent || latest.origin !== 'ui') return null;
  const at = Date.parse(latest.applied_at ?? latest.created_at);
  if (!Number.isFinite(at) || nowMs - at > UNDO_WINDOW_MS || nowMs < at - 60_000) return null;
  return { from: latest.version, to: parent.version };
}
