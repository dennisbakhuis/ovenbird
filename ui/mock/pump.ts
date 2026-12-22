import type {
  CommandEvent,
  PumpActionInfo,
  PumpSetting,
  PumpSettingsResponse,
  PumpWrite,
} from '../src/lib/core/types';

const iso = (ms: number) => new Date(ms).toISOString();

interface Pending {
  id: string;
  from: number | null;
  to: number;
  at: number;
}

export interface PumpState {
  values: Record<string, number>;
  pending: Pending | null;
  last: Record<string, { at: number; from: number | null; to: number }>;
  error: string | null;
}

/**
 * The mock pump. With `jSeries` it also reports the backup heater's delay and start/stop deltas
 * (J-series only), and with `error` the pump error it reports (scenario `pro:error`).
 */
export const initialPumpState = (
  now = Date.now(),
  { jSeries = false, error = null }: { jSeries?: boolean; error?: string | null } = {},
): PumpState => ({
  values: {
    heat_delta: 5,
    pump_flowrate_mode: 0,
    heating_off_outdoor: 18,
    quiet_mode_priority: 0,
    powerful_mode_time: 0,
    holiday_mode: 0,
    heater_on_outdoor: -5,
    ...(jSeries ? { heater_delay_time: 20, heater_start_delta: -5, heater_stop_delta: -2 } : {}),
  },
  pending: null,
  last: { heat_delta: { at: now - 26 * 3_600_000, from: 4, to: 5 } },
  error,
});

const WRITABLE: Record<string, { min: number; max: number; command: string; signal: string }> = {
  heat_delta: { min: 3, max: 10, command: 'SetFloorHeatDelta', signal: 'main/Heat_Delta' },
  pump_flowrate_mode: {
    min: 0,
    max: 1,
    command: 'SetPumpFlowrateMode',
    signal: 'main/Pump_Flowrate_Mode',
  },
  heating_off_outdoor: {
    min: 10,
    max: 35,
    command: 'SetHeatingOffOutdoorTemp',
    signal: 'main/Heating_Off_Outdoor_Temp',
  },
};

/** The pro settings: writable in pro mode only, read-only rows (`pro: true`) otherwise. */
const PRO: Record<string, { min: number; max: number; command: string }> = {
  quiet_mode_priority: { min: 0, max: 1, command: 'SetQuietModePriority' },
  powerful_mode_time: { min: 0, max: 3, command: 'SetPowerfulMode' },
  holiday_mode: { min: 0, max: 1, command: 'SetHolidayMode' },
  heater_on_outdoor: { min: -15, max: 20, command: 'SetHeaterOnOutdoorTemp' },
  heater_delay_time: { min: 0, max: 60, command: 'SetHeaterDelayTime' },
  heater_start_delta: { min: -10, max: -2, command: 'SetHeaterStartDelta' },
  heater_stop_delta: { min: -8, max: 0, command: 'SetHeaterStopDelta' },
};

const ACTIONS: Record<
  PumpActionInfo['id'],
  Omit<PumpActionInfo, 'available' | 'refusal' | 'last'>
> = {
  force_defrost: {
    id: 'force_defrost',
    command: 'SetForceDefrost',
    signal: 'main/Defrosting_State',
    done: 1,
    timeout_s: 600,
  },
  error_reset: {
    id: 'error_reset',
    command: 'SetReset',
    signal: 'main/Error',
    done: 'No error',
    timeout_s: 300,
  },
};

const FLOW_LABELS = ['delta_t', 'max_flow'];

function progress(state: PumpState, now: number): 'queued' | 'sent' | 'verified' | null {
  const pending = state.pending;
  if (!pending) return null;
  const elapsed = now - pending.at;
  return elapsed < 1500 ? 'queued' : elapsed < 3500 ? 'sent' : 'verified';
}

function settle(state: PumpState, now: number): void {
  if (progress(state, now) !== 'verified' || !state.pending) return;
  const { id, to, from, at } = state.pending;
  if (id === 'error_reset') state.error = 'No error';
  else if (!(id in ACTIONS)) state.values[id] = to;
  state.last[id] = { at, from, to };
  state.pending = null;
}

function lastWrite(state: PumpState, id: string, phase: string | null): PumpWrite | null {
  const pending = state.pending?.id === id ? state.pending : null;
  const last = state.last[id];
  if (pending)
    return {
      at: iso(pending.at),
      by: 'admin from 127.0.0.1',
      from: pending.from,
      to: pending.to,
      status: phase ?? 'queued',
    };
  if (!last) return null;
  return {
    at: iso(last.at),
    by: id in WRITABLE ? 'admin from 192.168.1.20' : 'admin from 127.0.0.1',
    from: last.from,
    to: last.to,
    status: 'verified',
  };
}

const UNITS: Record<string, string | null> = {
  heat_delta: 'K',
  pump_flowrate_mode: null,
  heating_off_outdoor: '°C',
};

interface ReadSpec {
  id: string;
  signal: string;
  owner: PumpSetting['owner'];
  unit?: string | null;
  value: number | null;
  labels?: string[];
}

const READ: ReadSpec[] = [
  { id: 'max_pump_duty', signal: 'main/Max_Pump_Duty', owner: 'controller', value: 159 },
  {
    id: 'quiet_mode_level',
    signal: 'main/Quiet_Mode_Level',
    owner: 'controller',
    value: 1,
    labels: ['off', 'level_1', 'level_2', 'level_3'],
  },
  {
    id: 'quiet_mode_priority',
    signal: 'main/Quiet_Mode_Priority',
    owner: 'operator',
    value: 0,
    labels: ['sound', 'capacity'],
  },
  {
    id: 'powerful_mode_time',
    signal: 'main/Powerful_Mode_Time',
    owner: 'operator',
    value: 0,
    labels: ['off', '30_min', '60_min', '90_min'],
  },
  {
    id: 'holiday_mode',
    signal: 'main/Holiday_Mode_State',
    owner: 'operator',
    value: 0,
    labels: ['off', 'scheduled', 'active'],
  },
  {
    id: 'heating_control',
    signal: 'main/Heating_Control',
    owner: 'operator',
    value: 0,
    labels: ['comfort', 'efficiency'],
  },
  {
    id: 'heater_on_outdoor',
    signal: 'main/Heater_On_Outdoor_Temp',
    owner: 'operator',
    unit: '°C',
    value: -5,
  },
  {
    id: 'heater_delay_time',
    signal: 'main/Heater_Delay_Time',
    owner: 'operator',
    unit: 'min',
    value: null,
  },
  {
    id: 'heater_start_delta',
    signal: 'main/Heater_Start_Delta',
    owner: 'operator',
    unit: 'K',
    value: null,
  },
  {
    id: 'heater_stop_delta',
    signal: 'main/Heater_Stop_Delta',
    owner: 'operator',
    unit: 'K',
    value: null,
  },
  {
    id: 'room_heater_state',
    signal: 'main/Room_Heater_State',
    owner: 'operator',
    value: 0,
    labels: ['blocked', 'free'],
  },
  {
    id: 'heating_mode',
    signal: 'main/Heating_Mode',
    owner: 'operator',
    value: 1,
    labels: ['compensation_curve', 'direct'],
  },
  {
    id: 'z1_curve_target_high',
    signal: 'main/Z1_Heat_Curve_Target_High_Temp',
    owner: 'operator',
    unit: '°C',
    value: null,
  },
  {
    id: 'z1_curve_target_low',
    signal: 'main/Z1_Heat_Curve_Target_Low_Temp',
    owner: 'operator',
    unit: '°C',
    value: null,
  },
  {
    id: 'z1_curve_outside_high',
    signal: 'main/Z1_Heat_Curve_Outside_High_Temp',
    owner: 'operator',
    unit: '°C',
    value: null,
  },
  {
    id: 'z1_curve_outside_low',
    signal: 'main/Z1_Heat_Curve_Outside_Low_Temp',
    owner: 'operator',
    unit: '°C',
    value: null,
  },
  {
    id: 'operating_mode_state',
    signal: 'main/Operating_Mode_State',
    owner: 'pump',
    value: 0,
    labels: ['heat'],
  },
  { id: 'zones_state', signal: 'main/Zones_State', owner: 'pump', value: null },
  { id: 'pump_duty', signal: 'main/Pump_Duty', owner: 'pump', value: null },
  { id: 'pump_flow', signal: 'main/Pump_Flow', owner: 'pump', unit: 'l/min', value: null },
  { id: 'internal_heater_state', signal: 'main/Internal_Heater_State', owner: 'pump', value: null },
  { id: 'error', signal: 'main/Error', owner: 'pump', value: null },
];

const KNOWN_MODEL = '32 D4 0B 88 84 73 90 0C 85 84';
const KNOWN_PROFILE = {
  name: 'WH-MXC12J9E8',
  source:
    'Panasonic service manual PAPAMY2110029CE (WH-MXC09J3E8/WH-MXC12J9E8), 14.2.2 Deice Operation',
};

/**
 * `GET pump/settings` as the service answers it: the three writable rows first, then the
 * read-only ones in the service's order. Rows the model does not report are `supported: false`
 * with `value`/`age` null and `fresh` false. `label` is the catalogue meaning, not translated.
 * With `known` the model is the WH-MXC12J9E8 and its profile is named (scenario `deice`). The
 * seven pro rows carry `pro: true` and are writable only with `pro`; the one-shot actions follow.
 */
export function pumpSettings(
  state: PumpState,
  now: number,
  paused: boolean,
  known = false,
  pro = false,
): PumpSettingsResponse {
  settle(state, now);
  const phase = progress(state, now);
  const settings: PumpSetting[] = Object.entries(WRITABLE).map(([id, spec]) => {
    const value = state.values[id] ?? null;
    return {
      id,
      signal: spec.signal,
      value,
      unit: UNITS[id] ?? null,
      label: id === 'pump_flowrate_mode' && value !== null ? (FLOW_LABELS[value] ?? null) : null,
      fresh: true,
      age: 12.0,
      supported: true,
      access: 'write',
      owner: 'operator',
      command: spec.command,
      min: spec.min,
      max: spec.max,
      last_write: lastWrite(state, id, phase),
    };
  });
  for (const row of READ) {
    const proSpec = PRO[row.id];
    const value = proSpec ? (state.values[row.id] ?? null) : row.value;
    const supported = value !== null;
    const base: PumpSetting = {
      id: row.id,
      signal: row.signal,
      value: row.id === 'error' ? state.error : value,
      unit: row.unit ?? null,
      label: value !== null ? (row.labels?.[value] ?? null) : null,
      fresh: supported,
      age: supported ? 40.0 : null,
      supported,
      access: 'read',
      owner: row.owner,
    };
    if (row.id === 'error' && state.error !== null) {
      settings.push({ ...base, fresh: true, age: 40.0, supported: true });
      continue;
    }
    if (!proSpec) {
      settings.push(base);
      continue;
    }
    settings.push(
      pro
        ? {
            ...base,
            access: 'write',
            command: proSpec.command,
            min: proSpec.min,
            max: proSpec.max,
            last_write: lastWrite(state, row.id, phase),
            pro: true,
          }
        : { ...base, pro: true },
    );
  }
  const inFlight = state.pending !== null;
  const refusals = paused
    ? ['control is paused']
    : inFlight
      ? [`a write of ${state.pending?.id} is in progress`]
      : [];
  const actions = (Object.keys(ACTIONS) as PumpActionInfo['id'][]).map((id) => {
    const refusal = actionRefusal(state, id, paused, pro);
    return {
      ...ACTIONS[id],
      available: refusal === null,
      refusal,
      last: lastWrite(state, id, phase),
    };
  });
  return {
    writable: refusals.length === 0,
    refusals,
    model: known ? KNOWN_MODEL : 'C2 D3 0B 33 65 B2 D3 0B 94 65',
    profile: known ? KNOWN_PROFILE : null,
    pro,
    settings,
    actions,
  };
}

function actionRefusal(
  state: PumpState,
  id: PumpActionInfo['id'],
  paused: boolean,
  pro: boolean,
): { code: string; message: string } | null {
  if (!pro) return { code: 'pro_disabled', message: `${id} needs pro mode (pump_pro_enabled)` };
  if (paused) return { code: 'not_publishing', message: 'control is paused' };
  if (id === 'error_reset' && state.error === null)
    return { code: 'not_fresh', message: 'Error is not freshly reported by the pump' };
  if (id === 'error_reset' && state.error === 'No error')
    return { code: 'no_error', message: 'the pump reports no error to reset' };
  if (state.pending)
    return { code: 'in_flight', message: `a request of ${state.pending.id} is in progress` };
  return null;
}

/**
 * `POST pump/actions/{id}` as the service answers it: `202 {command}` or a refusal, checked in
 * the service's order (unknown, comment, confirmation, pro mode, pause, pump state, one at a
 * time).
 */
export function triggerAction(
  state: PumpState,
  id: string,
  body: Record<string, unknown>,
  now: number,
  paused: boolean,
  pro: boolean,
): { status: number; body: unknown } {
  settle(state, now);
  const error = (status: number, code: string, message: string) => ({
    status,
    body: { detail: { code, message, params: {} } },
  });
  if (!(id in ACTIONS)) return error(404, 'unknown_action', `'${id}' is not a pump action`);
  const action = id as PumpActionInfo['id'];
  const comment = body['comment'];
  if (
    comment !== undefined &&
    comment !== null &&
    (typeof comment !== 'string' || comment.length > 200)
  )
    return error(400, 'bad_comment', 'comment must be a string of at most 200 characters');
  if (body['confirm'] !== true)
    return error(422, 'confirm_required', 'a pump action needs "confirm": true');
  const refusal = actionRefusal(state, action, paused, pro);
  if (refusal) return error(409, refusal.code, refusal.message);
  state.pending = { id, from: null, to: 1, at: now };
  const spec = ACTIONS[action];
  const note = typeof comment === 'string' && comment.trim() ? ` (${comment.trim()})` : '';
  const command: CommandEvent = {
    at: iso(now),
    kind: id,
    value: 1,
    status: 'queued',
    attempt: 0,
    detail: `operator: admin from 127.0.0.1: ${id} (waits up to ${spec.timeout_s / 60} min for ${spec.signal.replace('main/', '')} ${spec.done})${note}`,
    topic: `panasonic_heat_pump/commands/${spec.command}`,
    payload: '1',
  };
  return { status: 202, body: { command } };
}

/**
 * `POST pump/settings/{id}` as the service answers it: `202 {command}` or a refusal
 * `{"detail": {code, message, params}}`, checked in the service's order.
 */
export function writeSetting(
  state: PumpState,
  id: string,
  body: Record<string, unknown>,
  now: number,
  paused: boolean,
  pro = false,
): { status: number; body: unknown } {
  settle(state, now);
  const proSpec = PRO[id];
  const spec = WRITABLE[id] ?? (proSpec ? { ...proSpec, signal: '' } : undefined);
  const error = (
    status: number,
    code: string,
    message: string,
    params: Record<string, unknown> = {},
  ) => ({ status, body: { detail: { code, message, params } } });
  if (!spec) return error(404, 'unknown_setting', `'${id}' is not a writable pump setting`);
  const comment = body['comment'];
  if (
    comment !== undefined &&
    comment !== null &&
    (typeof comment !== 'string' || comment.length > 200)
  )
    return error(400, 'bad_comment', 'comment must be a string of at most 200 characters');
  if (proSpec && !pro) return error(409, 'pro_disabled', `${id} needs pro mode (pump_pro_enabled)`);
  const value = body['value'];
  if (typeof value !== 'number' || !Number.isInteger(value))
    return error(422, 'not_an_integer', 'value must be an integer');
  if (value < spec.min || value > spec.max)
    return error(422, 'out_of_range', `${id} must lie within [${spec.min}, ${spec.max}]`, {
      min: spec.min,
      max: spec.max,
    });
  const expect = body['expect'];
  if (typeof expect !== 'number' || !Number.isInteger(expect))
    return error(422, 'expect_required', 'expect must be the reported value');
  if (paused) return error(409, 'not_publishing', 'control is paused');
  const current = state.values[id] ?? null;
  if (current === null) return error(409, 'not_fresh', `${id} is not freshly reported by the pump`);
  if (expect !== current)
    return error(409, 'value_changed', `the pump reports ${current}, not ${expect}`, {
      reported: current,
    });
  const stands = id === 'holiday_mode' && current === 2 ? 1 : current;
  if (value === stands) return error(409, 'unchanged', `the pump already reports ${current}`);
  if (state.pending)
    return error(409, 'in_flight', `a request of ${state.pending.id} is still in progress`);
  state.pending = { id, from: current, to: value, at: now };
  const note = typeof comment === 'string' && comment.trim() ? ` (${comment.trim()})` : '';
  const command: CommandEvent = {
    at: iso(now),
    kind: id,
    value,
    status: 'queued',
    attempt: 0,
    detail: `operator: admin from 127.0.0.1: ${id} ${current} → ${value}${note}`,
    topic: `panasonic_heat_pump/commands/${spec.command}`,
    payload: String(value),
  };
  return { status: 202, body: { command } };
}
