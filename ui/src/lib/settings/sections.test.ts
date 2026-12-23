import { describe, expect, it } from 'vitest';
import schemaJson from '$mock/fixtures/schema.json';
import { SECTIONS } from '$lib/core/schema';
import type { ConfigSchema } from '$lib/core/types';
import {
  CONDITIONAL_FIELDS,
  fieldHash,
  hiddenField,
  fixedFields,
  GROUP_SECTION,
  isFixed,
  isInstallationField,
  sectionChanges,
  sectionFields,
  sectionOfField,
  visibleFixedFields,
} from './sections';

const schema = schemaJson as unknown as ConfigSchema;
const all = schema.groups.flatMap((group) => group.fields);
const editable = all.filter((id) => !isFixed(schema, id));

describe('field to section mapping', () => {
  it('puts every editable schema field in exactly one section and loses none', () => {
    const seen = new Map<string, string[]>();
    for (const { id } of SECTIONS)
      for (const field of sectionFields(schema, id))
        seen.set(field, [...(seen.get(field) ?? []), id]);
    for (const field of editable) expect(seen.get(field), field).toHaveLength(1);
    expect([...seen.keys()].sort()).toEqual([...editable].sort());
  });

  it('maps every schema group with editable fields to a section', () => {
    for (const group of schema.groups) {
      if (group.fields.every((id) => isFixed(schema, id))) continue;
      expect(Object.hasOwn(GROUP_SECTION, group.id), group.id).toBe(true);
    }
  });

  it('lists every fixed field read-only in one section, and only there', () => {
    const fixed = all.filter((id) => isFixed(schema, id));
    const listed = SECTIONS.flatMap(({ id }) => fixedFields(schema, id));
    expect([...listed].sort()).toEqual([...fixed].sort());
    expect(sectionOfField(schema, 'control_mode')).toBe('protection');
    expect(sectionOfField(schema, 'allow_commands')).toBe('protection');
    expect(sectionOfField(schema, 'command_daily_budget')).toBe('protection');
    expect(sectionOfField(schema, 'safety_min_flow_lpm')).toBe('protection');
    expect(sectionOfField(schema, 'notify_ntfy_url')).toBe('alerts');
    expect(sectionOfField(schema, 'notify_deadman_url')).toBe('alerts');
    expect(sectionOfField(schema, 'control_envelope_curve')).toBe('heating');
    expect(sectionOfField(schema, 'history_queue_size')).toBe('data');
  });

  it('shows the environment and installation options without expert view, in their section', () => {
    const view = { expert: false, simulation: false };
    const shown = SECTIONS.flatMap(({ id }) => visibleFixedFields(schema, id, view));
    for (const id of [
      'allow_commands',
      'command_brokers',
      'simulation',
      'operate_token',
      'read_token',
      'auth',
      'admin_username',
      'admin_password',
      'http_host',
      'http_port',
      'http_allowed_origins',
      'trusted_proxies',
      'ingress',
      'log_level',
      'data_dir',
      'ui_dir',
      'config_seed',
      'envelope_rule_installed',
      'control_mode',
    ])
      expect(shown, id).toContain(id);
    for (const id of ['command_daily_budget', 'safety_min_flow_lpm', 'control_envelope_curve'])
      expect(shown, id).not.toContain(id);
    expect(shown).not.toContain('clock_speed');
    expect(visibleFixedFields(schema, 'data', { expert: false, simulation: true })).toEqual(
      expect.arrayContaining(['clock_speed', 'clock_start', 'weather_sim_file']),
    );
    expect(sectionOfField(schema, 'auth')).toBe('connections');
    expect(sectionOfField(schema, 'trusted_proxies')).toBe('connections');
    expect(sectionOfField(schema, 'envelope_rule_installed')).toBe('heating');
    expect(isInstallationField('http_port', false)).toBe(true);
    expect(isInstallationField('clock_speed', false)).toBe(false);
    expect(visibleFixedFields(schema, 'protection', { expert: true, simulation: false })).toContain(
      'command_daily_budget',
    );
  });

  it('follows the plan: each section holds what its table row says', () => {
    const where: Record<string, string> = {
      control_comfort_c: 'comfort',
      control_boost_default_s: 'comfort',
      control_away_target_c: 'comfort',
      control_away_comfort_lead_s: 'comfort',
      control_summer_off_c: 'comfort',
      control_summer_hysteresis_k: 'comfort',
      control_quiet_enabled: 'quiet',
      control_quiet_windows: 'quiet',
      control_quiet_start_enabled: 'quiet',
      control_timezone: 'quiet',
      control_stove_enabled: 'stove',
      control_stove_rise_k: 'stove',
      control_stove_power_off: 'stove',
      control_stove_power_mode: 'stove',
      control_stove_power_off_c: 'stove',
      control_stove_power_min_off_s: 'stove',
      control_summer_power_off: 'comfort',
      notify_telegram_token: 'alerts',
      notify_min_severity: 'alerts',
      safety_room_floor_k: 'alerts',
      safety_starts_alarm_enabled: 'alerts',
      safety_defrost_low_flow: 'alerts',
      house_floor_area_m2: 'house',
      house_basics_enabled: 'house',
      hot_water: 'house',
      weather_enabled: 'house',
      weather_latitude: 'house',
      control_emitter: 'heating',
      control_weather_compensation: 'heating',
      control_curve: 'heating',
      control_fixed_water_c: 'heating',
      control_outside_signal: 'heating',
      control_outside_filter_s: 'heating',
      control_feedback_enabled: 'heating',
      control_feedback_kp: 'heating',
      control_dayshift_use: 'heating',
      control_room_signal: 'sensors',
      control_room_profile: 'sensors',
      control_room_crosscheck_signal: 'sensors',
      mqtt_inputs: 'sensors',
      control_min_setpoint_c: 'protection',
      control_deadband_k: 'protection',
      control_dwell_s: 'protection',
      control_ramp_enabled: 'protection',
      control_cycling_min_run_s: 'protection',
      control_pump_duty: 'protection',
      control_pump_duty_idle: 'protection',
      mqtt_host: 'connections',
      heishamon_base: 'connections',
      ha_url: 'connections',
      ha_token: 'connections',
      history_raw_days: 'data',
      history_archive_enabled: 'data',
    };
    for (const [field, section] of Object.entries(where))
      expect(sectionOfField(schema, field), field).toBe(section);
    expect(sectionFields(schema, 'app')).toEqual([]);
    expect(sectionOfField(schema, 'nope')).toBeUndefined();
  });

  it('counts draft changes per section', () => {
    const changes = { control_comfort_c: 22, control_feedback_kp: 1.5, control_curve: [] };
    expect(sectionChanges(schema, changes, 'comfort')).toBe(1);
    expect(sectionChanges(schema, changes, 'heating')).toBe(2);
    expect(sectionChanges(schema, changes, 'sensors')).toBe(0);
    expect(sectionChanges(null, changes, 'comfort')).toBe(0);
  });

  it('links a field to its section with ?field=', () => {
    expect(fieldHash(schema, 'control_away_target_c')).toBe(
      '#/settings/comfort?field=control_away_target_c',
    );
    expect(fieldHash(schema, 'control_curve')).toBe('#/settings/heating?field=control_curve');
    expect(fieldHash(null, 'control_curve')).toBe('#/settings?field=control_curve');
  });
});

describe('conditionally shown fields', () => {
  const values =
    (set: Record<string, unknown>) =>
    (id: string): unknown =>
      set[id];

  it('names fields of the schema only', () => {
    for (const id of Object.keys(CONDITIONAL_FIELDS)) {
      expect(schema.fields[id], id).toBeDefined();
      expect(schema.fields[CONDITIONAL_FIELDS[id]!.on], id).toBeDefined();
    }
  });

  it('says when the fixed water temperature and the curve are shown', () => {
    const war = values({ control_weather_compensation: true });
    const fixed = values({ control_weather_compensation: false });
    expect(hiddenField('control_fixed_water_c', war)).toBe('fieldShownWhenCurveOff');
    expect(hiddenField('control_fixed_water_c', fixed)).toBeNull();
    expect(hiddenField('control_curve', fixed)).toBe('fieldShownWhenCurveOn');
    expect(hiddenField('control_outside_signal', war)).toBeNull();
  });

  it('follows the room sensor profile, periodic when unset', () => {
    const unset = values({});
    const onChange = values({ control_room_profile: 'on_change' });
    expect(hiddenField('control_room_report_interval_s', unset)).toBeNull();
    expect(hiddenField('control_room_report_interval_s', onChange)).toBe('fieldShownWhenPeriodic');
    expect(hiddenField('control_room_step_k', unset)).toBe('fieldShownWhenOnChange');
    expect(hiddenField('control_room_step_k', onChange)).toBeNull();
  });

  it('leaves every other field alone', () => {
    expect(hiddenField('control_comfort_c', values({}))).toBeNull();
  });
});
