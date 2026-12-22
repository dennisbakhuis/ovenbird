import type {
  Alarm,
  ConfigDoc,
  ControlStatus,
  Decision,
  PowerStatus,
} from '../src/lib/core/types.ts';
import type { Scenario } from './scenario.ts';

const MINUTE = 60_000;

/**
 * How far back the switched-off scenarios rewrite decisions, the same window `pump:*` forces.
 */
export const OFF_WINDOW_MS = 15 * MINUTE;

const OFF_SINCE_MS = 45 * MINUTE;

/**
 * The time schedule's cause of the power-off rule (off: the mock has no schedule). Spread in, so
 * the block also type-checks against API types generated before the schedule existed.
 */
const SCHEDULE_CAUSE = { schedule: false };

/**
 * The `power` block of a pump that is on with the power-off rule switched off.
 */
export const POWER_OFF_RULE: PowerStatus = {
  ...SCHEDULE_CAUSE,
  enabled: false,
  stove: false,
  summer: false,
  mode: 'absolute',
  off_c: 23,
  on_c: 22.5,
  off_k: 2,
  on_k: 1.5,
  min_off_s: 1200,
  min_on_s: 1800,
  pump: 'on',
  owner: null,
  shadow: false,
  wall_override: false,
  switching: null,
  since: null,
};

/**
 * The control status' `power` block: the rule's configuration from the stored values (default:
 * off, pump on), and under `pump:off-panel` or `pump:off-stove` the pump's state.
 */
export function powerStatus(scenario: Scenario, doc: ConfigDoc, now: number): PowerStatus {
  const value = (id: string) => doc.fields[id]?.value;
  const number = (id: string, fallback: number) => {
    const found = value(id);
    return typeof found === 'number' ? found : fallback;
  };
  const stove = value('control_stove_power_off') === true;
  const summer = value('control_summer_power_off') === true;
  const offStove = scenario.pump === 'off-stove';
  const offPanel = scenario.pump === 'off-panel';
  const scheduled = value('control_schedule_power') === true;
  const nightOff = scenario.schedule === 'power' && scheduled && !offStove && !offPanel;
  return {
    ...SCHEDULE_CAUSE,
    schedule: scheduled,
    enabled: stove || summer || offStove || scheduled,
    stove: stove || offStove,
    summer,
    mode: value('control_stove_power_mode') === 'relative' ? 'relative' : 'absolute',
    off_c: number('control_stove_power_off_c', 23),
    on_c: number('control_stove_power_on_c', 22.5),
    off_k: number('control_stove_power_off_k', 2),
    on_k: number('control_stove_power_on_k', 1.5),
    min_off_s: number('control_stove_power_min_off_s', 1200),
    min_on_s: number('control_stove_power_min_on_s', 1800),
    pump: offPanel ? 'off_panel' : offStove ? 'off_ovenbird' : 'on',
    owner: offStove ? 'stove' : nightOff ? 'schedule' : null,
    shadow: false,
    wall_override: nightOff,
    switching: null,
    since: offStove || nightOff ? new Date(now - OFF_SINCE_MS).toISOString() : null,
  };
}

/**
 * The info alarm `pump_off_panel` while the pump is off at the panel.
 */
export function panelAlarm(now: number): Alarm {
  return {
    code: 'pump_off_panel',
    severity: 'info',
    message: 'the pump is switched off at the wall panel',
    since: new Date(now - OFF_SINCE_MS).toISOString(),
    detail: {},
  };
}

/**
 * A control status under `pump:off-panel`: the panel alarm is active.
 */
export function withPowerAlarms(control: ControlStatus, scenario: Scenario, now: number) {
  if (scenario.pump !== 'off-panel' || scenario.alarms === 'none') return control;
  return { ...control, alarms: [panelAlarm(now), ...control.alarms] };
}

/**
 * A decision under the switched-off scenarios, for the last minutes only: a refusal with reason
 * `pump_off_panel` (no setpoint, no intents), or the wood-stove decision with the off intent
 * `pump_power` 0 (reason `stove`) next to the water setpoint.
 */
export function withPumpOff(
  decision: Decision,
  scenario: Scenario,
  ms: number,
  now: number,
): Decision {
  if (now - ms > OFF_WINDOW_MS) return decision;
  if (scenario.pump === 'off-panel')
    return {
      ...decision,
      ladder: 'refuse',
      reason: 'pump_off_panel',
      setpoint: null,
      note: 'the pump is switched off at the wall panel',
      arbiter: [],
      commands: [],
      record: {
        ...decision.record,
        ladder: 'refuse',
        reason: 'pump_off_panel',
        binding: null,
        setpoint: null,
        pre_round: null,
        terms: [],
        intents: [],
        note: 'the pump is switched off at the wall panel',
        controller_state: {
          ...decision.record.controller_state,
          pump_power: 'off_panel',
          power_sent: false,
          frozen_by: 'pump_off_panel',
        },
      },
    };
  if (scenario.pump === 'off-stove')
    return {
      ...decision,
      arbiter: [
        ...decision.arbiter,
        {
          kind: 'pump_power',
          intent: 0,
          actual: 0,
          action: 'none',
          reason: 'already applied',
        },
      ],
      record: {
        ...decision.record,
        intents: [...decision.record.intents, { kind: 'pump_power', value: 0, reason: 'stove' }],
        controller_state: {
          ...decision.record.controller_state,
          pump_power: 'off_ovenbird',
          power_owner: 'stove',
          power_sent: true,
          power_mode: 'absolute',
          power_off_c: 23,
          power_on_c: 22.5,
        },
      },
    };
  return decision;
}
