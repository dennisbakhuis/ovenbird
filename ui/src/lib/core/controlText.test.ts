import { describe, expect, it } from 'vitest';
import { initialState, makeControl, makeDecision } from '$mock/decisions';
import { firstWriteText, notSendingNote, refusalFor, sentenceFor } from './controlText';
import { powerStatus } from '$mock/power';
import { controlFact, pumpOffBy } from './mode';
import type { ConfigDoc, ControlStatus, Decision } from './types';
import config from '$mock/fixtures/config.json';

const decision = (water: [number, number | null], duty: [number, number]): Decision => ({
  ...makeDecision(0, 0),
  arbiter: [
    { kind: 'water_setpoint', intent: water[0], actual: water[1], action: 'send', reason: '' },
    { kind: 'max_pump_duty', intent: duty[0], actual: duty[1], action: 'send', reason: '' },
  ],
});

describe('firstWriteText', () => {
  it('names each value the resume would write next to what the pump has', () => {
    expect(firstWriteText(decision([26, 31], [159, 120]), 'en')).toBe(
      'First, ovenbird will set the water temperature to 26 °C (the pump uses 31 °C) and the pump duty to 159 (the pump uses 120).',
    );
    expect(firstWriteText(decision([26, 31], [159, 159]), 'nl')).toBe(
      'Eerst zet ovenbird de watertemperatuur op 26 °C (de pomp gebruikt 31 °C).',
    );
  });

  it('says when nothing needs to be written', () => {
    expect(firstWriteText(decision([31, 31], [159, 159]), 'en')).toMatch(/already has/);
    expect(firstWriteText(decision([29, null], [159, 159]), 'en')).toBe(
      'First, ovenbird will set the water temperature to 29 °C.',
    );
  });
});

describe('notSendingNote', () => {
  const at = Date.parse('2026-11-18T12:00:00Z');

  it('adds nothing while ovenbird sends', () => {
    const control = makeControl(at, { paused: false, holdReleased: true });
    const fact = controlFact({ control, decision: null, config: null });
    expect(notSendingNote(fact, 'en', at)).toBeNull();
  });

  it('says until when nothing is sent during a hold, and while switched off', () => {
    const held = controlFact({
      control: makeControl(at, initialState()),
      decision: null,
      config: null,
    });
    expect(notSendingNote(held, 'en', at)).toMatch(
      /^But ovenbird sends nothing to the pump until today \d/,
    );
    const paused = controlFact({
      control: { ...makeControl(at, initialState()), paused: true, publishing: false },
      decision: null,
      config: null,
    });
    expect(notSendingNote(paused, 'nl', at)).toBe(
      'Maar ovenbird stuurt niets naar de pomp zolang hij uitgezet is.',
    );
  });

  it('translates the refusal', () => {
    expect(refusalFor('control mode is shadow, not auto', 'en')).toBe('the mode is Shadow');
  });
});

describe('the pump switched off', () => {
  const doc = config as unknown as ConfigDoc;
  const control = (pump: 'off-panel' | 'off-stove'): ControlStatus => ({
    ...makeControl(0, { paused: false, holdReleased: true }),
    power: powerStatus({ pump }, doc, 0),
  });
  const fact = (status: ControlStatus, latest: Decision | null = null) =>
    controlFact({ control: status, decision: latest, config: doc });

  it('says the pump is off at the panel', () => {
    const off = fact(control('off-panel'));
    expect(off).toMatchObject({ kind: 'pump_off', sending: false, tone: 'info' });
    expect(sentenceFor(off, 'en', 0)).toBe(
      'The pump is switched off at the panel: ovenbird waits and sends nothing',
    );
    expect(sentenceFor(off, 'nl', 0)).toMatch(/bedieningspaneel/);
  });

  it('knows the panel from a refusal when the status has no power block', () => {
    const withPower = makeControl(0, { paused: false, holdReleased: true });
    const plain = { ...withPower, power: undefined } as unknown as typeof withPower;
    const refused = { ...makeDecision(0, 0), reason: 'pump_off_panel' };
    expect(fact(plain, refused).kind).toBe('pump_off');
    expect(fact(plain).kind).not.toBe('pump_off');
  });

  it('names the cause when ovenbird switched the pump off', () => {
    const off = fact(control('off-stove'));
    expect(off.power).toMatchObject({ by: 'ovenbird', owner: 'stove' });
    expect(sentenceFor(off, 'en', 0)).toBe('ovenbird switched the pump off (wood stove)');
    expect(sentenceFor(off, 'nl', 0)).toBe('ovenbird heeft de pomp uitgezet (houtkachel)');
    const summer = control('off-stove');
    const owned = { ...summer, power: { ...summer.power!, owner: 'summer' as const } };
    expect(sentenceFor(fact(owned), 'en', 0)).toBe('ovenbird switched the pump off (summer)');
  });

  it('keeps paused and off ahead of the pump state', () => {
    const paused = { ...control('off-panel'), paused: true, mode: 'shadow' as const };
    expect(fact(paused).kind).toBe('paused');
  });

  it('says what is being switched and the wall override while ovenbird controls', () => {
    const on = control('off-stove');
    const switching = {
      ...on,
      power: { ...on.power!, pump: 'on' as const, switching: 'off' as const },
    };
    expect(sentenceFor(fact(switching), 'en', 0)).toBe('ovenbird is switching the pump off');
    const wall = { ...on, power: { ...on.power!, pump: 'on' as const, wall_override: true } };
    expect(sentenceFor(fact(wall), 'en', 0)).toMatch(
      /switched the pump on at the panel.*wood-stove episode/,
    );
  });

  it('adds a note to a saved version', () => {
    const note = notSendingNote(fact(control('off-panel')), 'en', 0);
    expect(note).toBe('But the pump is switched off, so nothing is sent to it now.');
  });
});

describe('the pump off while ovenbird is not controlling', () => {
  const doc = config as unknown as ConfigDoc;
  const base = (pump: 'off-panel' | 'off-stove'): ControlStatus => ({
    ...makeControl(0, { paused: false, holdReleased: true }),
    power: powerStatus({ pump }, doc, 0),
  });

  it('still reports who switched the pump off when paused', () => {
    const paused = { ...base('off-stove'), paused: true, mode: 'shadow' as const };
    expect(controlFact({ control: paused, decision: null, config: doc }).kind).toBe('paused');
    expect(pumpOffBy(paused, null)).toBe('ovenbird');
  });

  it('still reports the panel when ovenbird is off', () => {
    const off = { ...base('off-panel'), mode: 'off' as const };
    expect(controlFact({ control: off, decision: null, config: doc }).kind).toBe('off');
    expect(pumpOffBy(off, null)).toBe('panel');
  });

  it('still reports ovenbird as the cause while only watching', () => {
    const watching = { ...base('off-stove'), configured_mode: 'shadow' as const };
    expect(controlFact({ control: watching, decision: null, config: doc }).kind).toBe('watching');
    expect(pumpOffBy(watching, null)).toBe('ovenbird');
  });

  it('reports nothing while the pump is on', () => {
    const on = base('off-stove');
    expect(pumpOffBy({ ...on, power: { ...on.power!, pump: 'on' as const } }, null)).toBeNull();
  });
});
