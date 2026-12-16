import { describe, expect, it } from 'vitest';
import type { ConfigDoc, Health } from '$lib/core/types';
import { setupPhase, setupSteps, setupSummary, stepTarget, type SetupInputs } from './steps';

function config(fields: Record<string, { value: unknown; stored?: unknown }>): ConfigDoc {
  return {
    fields: Object.fromEntries(
      Object.entries(fields).map(([id, field]) => [
        id,
        { default: null, locked: false, source: 'store', stored: field.stored ?? null, ...field },
      ]),
    ),
  } as unknown as ConfigDoc;
}

const health = (checks: Partial<Health['checks']>): Health =>
  ({ checks: { heishamon: 'alive', mqtt: 'connected', ha: 'disabled', ...checks } }) as Health;

const empty: SetupInputs = {
  health: null,
  config: null,
  room: null,
  versions: null,
  notify: null,
  skipped: [],
  curveReviewed: false,
};

const stateOf = (inputs: SetupInputs) =>
  Object.fromEntries(setupSteps(inputs).map((step) => [step.id, step.state]));

describe('setup steps', () => {
  it('lists the eight steps with four required ones', () => {
    const steps = setupSteps(empty);
    expect(steps.map((step) => step.id)).toEqual([
      'connect',
      'ha',
      'room',
      'emitter',
      'curve',
      'weather',
      'notify',
      'comfort',
    ]);
    expect(steps.filter((step) => step.required).map((step) => step.id)).toEqual([
      'connect',
      'room',
      'emitter',
      'curve',
    ]);
    expect(stateOf(empty)).toEqual({
      connect: 'todo',
      ha: 'optional',
      room: 'todo',
      emitter: 'todo',
      curve: 'todo',
      weather: 'optional',
      notify: 'optional',
      comfort: 'optional',
    });
  });

  it('is done by the facts', () => {
    const state = stateOf({
      health: health({ ha: 'connected' }),
      config: config({
        control_room_signal: { value: 'ha/sensor.room', stored: 'ha/sensor.room' },
        control_emitter: { value: 'floor', stored: 'floor' },
        weather_enabled: { value: true },
        weather_latitude: { value: 52.1 },
        weather_longitude: { value: 5.1 },
        control_comfort_c: { value: 21.5, stored: 21.5 },
      }),
      room: { fresh: true },
      versions: [{ changed: [{ field: 'control_curve', from: null, to: [] }] }],
      notify: { tone: 'good', key: 'notifyVerdictOk', failing: false },
      skipped: [],
      curveReviewed: false,
    });
    expect(Object.values(state).every((value) => value === 'done')).toBe(true);
  });

  it('needs the room sensor to be fresh and the heating type to be chosen', () => {
    const base = {
      ...empty,
      config: config({
        control_room_signal: { value: 'x', stored: 'x' },
        control_emitter: { value: 'mixed', stored: null },
      }),
    };
    expect(stateOf({ ...base, room: { fresh: false } })['room']).toBe('todo');
    expect(stateOf({ ...base, room: { fresh: true } })['room']).toBe('done');
    expect(stateOf(base)['emitter']).toBe('todo');
  });

  it('counts the curve as reviewed when ticked, stored or changed in a version', () => {
    expect(stateOf(empty)['curve']).toBe('todo');
    expect(stateOf({ ...empty, curveReviewed: true })['curve']).toBe('done');
    expect(
      stateOf({ ...empty, config: config({ control_curve: { value: [], stored: [] } }) })['curve'],
    ).toBe('done');
    expect(
      stateOf({
        ...empty,
        versions: [{ changed: [{ field: 'control_comfort_c', from: 1, to: 2 }] }],
      })['curve'],
    ).toBe('todo');
  });

  it('skips optional steps only, and a fact wins over a skip', () => {
    const skipped = ['ha', 'weather', 'curve', 'connect'];
    const state = stateOf({ ...empty, skipped });
    expect(state['ha']).toBe('skipped');
    expect(state['weather']).toBe('skipped');
    expect(state['curve']).toBe('todo');
    expect(state['connect']).toBe('todo');
    expect(stateOf({ ...empty, skipped, health: health({ ha: 'connected' }) })['ha']).toBe('done');
  });

  it('wants a tested notification channel', () => {
    const notify = (key: 'notifyVerdictOff' | 'notifyVerdictUntested' | 'notifyVerdictOk') => ({
      tone: 'good' as const,
      key,
      failing: false,
    });
    expect(stateOf({ ...empty, notify: notify('notifyVerdictOff') })['notify']).toBe('optional');
    expect(stateOf({ ...empty, notify: notify('notifyVerdictUntested') })['notify']).toBe(
      'optional',
    );
    expect(stateOf({ ...empty, notify: notify('notifyVerdictOk') })['notify']).toBe('done');
  });

  it('summarises done and skipped steps and the required ones left', () => {
    const steps = setupSteps({
      ...empty,
      health: health({}),
      skipped: ['ha', 'weather'],
    });
    expect(setupSummary(steps)).toEqual({ done: 3, total: 8, requiredLeft: 3 });
  });
});

describe('setup phase and targets', () => {
  it('follows the mode and the trial state', () => {
    expect(setupPhase('shadow', null)).toBe('watching');
    expect(setupPhase('paused', 'running')).toBe('watching');
    expect(setupPhase('auto', 'running')).toBe('trial');
    expect(setupPhase('auto', 'ended_early')).toBe('trial');
    expect(setupPhase('auto', 'complete')).toBe('control');
    expect(setupPhase('auto', null)).toBe('control');
  });

  it('points each step at its setting', () => {
    expect(stepTarget('room')).toEqual({ section: 'sensors', field: 'control_room_signal' });
    expect(stepTarget('notify')).toEqual({ section: 'alerts' });
  });
});
