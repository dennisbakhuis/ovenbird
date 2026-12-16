import type { ConfigDoc, ConfigVersion, Health, RoomStatus } from '$lib/core/types';
import type { NotifyVerdict } from '$lib/notify/notify';

export const SETUP_STEPS = [
  'connect',
  'ha',
  'room',
  'emitter',
  'curve',
  'weather',
  'notify',
  'comfort',
] as const;
export type SetupStepId = (typeof SETUP_STEPS)[number];

export type SetupState = 'done' | 'todo' | 'optional' | 'skipped';

export interface SetupStep {
  id: SetupStepId;
  required: boolean;
  state: SetupState;
}

export interface SetupInputs {
  health: Health | null;
  config: ConfigDoc | null;
  room: Pick<RoomStatus, 'fresh'> | null;
  versions: readonly Pick<ConfigVersion, 'changed'>[] | null;
  notify: NotifyVerdict | null;
  skipped: readonly string[];
  curveReviewed: boolean;
}

const REQUIRED: ReadonlySet<SetupStepId> = new Set(['connect', 'room', 'emitter', 'curve']);

/** The settings page of each step, as `[section, field]`; the field is opened and highlighted. */
export const SETUP_TARGET: Readonly<Record<SetupStepId, readonly [string, string | undefined]>> = {
  connect: ['connections', 'mqtt_host'],
  ha: ['connections', 'ha_url'],
  room: ['sensors', 'control_room_signal'],
  emitter: ['heating', 'control_emitter'],
  curve: ['heating', 'control_curve'],
  weather: ['house', 'weather_enabled'],
  notify: ['alerts', undefined],
  comfort: ['comfort', 'control_comfort_c'],
};

function stored(config: ConfigDoc | null, id: string): unknown {
  return config?.fields[id]?.stored ?? null;
}

function value(config: ConfigDoc | null, id: string): unknown {
  return config?.fields[id]?.value ?? null;
}

function curveDone(inputs: SetupInputs): boolean {
  if (inputs.curveReviewed || stored(inputs.config, 'control_curve') !== null) return true;
  return (inputs.versions ?? []).some((version) =>
    version.changed.some((change) => change.field === 'control_curve'),
  );
}

function weatherDone(config: ConfigDoc | null): boolean {
  return (
    value(config, 'weather_enabled') === true &&
    value(config, 'weather_latitude') !== null &&
    value(config, 'weather_longitude') !== null
  );
}

function comfortDone(config: ConfigDoc | null): boolean {
  const windows = value(config, 'control_quiet_windows');
  return (
    stored(config, 'control_comfort_c') !== null || (Array.isArray(windows) && windows.length > 0)
  );
}

function notifyDone(verdict: NotifyVerdict | null): boolean {
  return (
    verdict !== null &&
    verdict.key !== 'notifyVerdictOff' &&
    verdict.key !== 'notifyVerdictUntested'
  );
}

function isDone(id: SetupStepId, inputs: SetupInputs): boolean {
  switch (id) {
    case 'connect':
      return inputs.health?.checks.heishamon === 'alive';
    case 'ha':
      return inputs.health?.checks.ha === 'connected';
    case 'room':
      return value(inputs.config, 'control_room_signal') !== null && inputs.room?.fresh === true;
    case 'emitter':
      return stored(inputs.config, 'control_emitter') !== null;
    case 'curve':
      return curveDone(inputs);
    case 'weather':
      return weatherDone(inputs.config);
    case 'notify':
      return notifyDone(inputs.notify);
    case 'comfort':
      return comfortDone(inputs.config);
  }
}

/**
 * The setup guide's eight steps with their state: done by the facts, skipped by the user
 * (optional steps only), otherwise to do (required) or optional.
 */
export function setupSteps(inputs: SetupInputs): SetupStep[] {
  return SETUP_STEPS.map((id) => {
    const required = REQUIRED.has(id);
    const state: SetupState = isDone(id, inputs)
      ? 'done'
      : !required && inputs.skipped.includes(id)
        ? 'skipped'
        : required
          ? 'todo'
          : 'optional';
    return { id, required, state };
  });
}

export interface SetupSummary {
  done: number;
  total: number;
  requiredLeft: number;
}

/**
 * How far the guide is: steps done or skipped out of all, and the required ones still open.
 */
export function setupSummary(steps: readonly SetupStep[]): SetupSummary {
  return {
    done: steps.filter((step) => step.state === 'done' || step.state === 'skipped').length,
    total: steps.length,
    requiredLeft: steps.filter((step) => step.required && step.state !== 'done').length,
  };
}

export type SetupPhase = 'watching' | 'trial' | 'control';

/**
 * Where ovenbird stands on the way to taking over: watching (not sending), the trial run (in
 * control, the trial still running or ended early) or in control.
 */
export function setupPhase(
  mode: 'auto' | 'shadow' | 'paused' | 'off' | 'manual' | 'unknown',
  trialState: string | null,
): SetupPhase {
  if (mode !== 'auto') return 'watching';
  return trialState === 'running' || trialState === 'ended_early' ? 'trial' : 'control';
}

/**
 * The hash of a step's settings page, returning to the setup guide afterwards.
 */
export function stepTarget(id: SetupStepId): { section: string; field?: string } {
  const [section, field] = SETUP_TARGET[id];
  return field === undefined ? { section } : { section, field };
}
