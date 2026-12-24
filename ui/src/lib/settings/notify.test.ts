import { describe, expect, it } from 'vitest';
import configJson from '$mock/fixtures/config.json';
import schemaJson from '$mock/fixtures/schema.json';
import { configDoc, initialConfigState, setNotify, validate, withNotifyEnv } from '$mock/config';
import { CONNECTION_FIELDS, SECTIONS, sectionOf } from '$lib/core/schema';
import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
import {
  chatProblem,
  deadmanBody,
  deadmanMinutes,
  deadmanUrlProblem,
  haConnectionSet,
  ntfyBody,
  ntfyTopicProblem,
  ntfyUrlProblem,
  removeDeadman,
  removeNtfy,
  secretIsSet,
  serviceProblem,
  storedText,
  telegramBody,
  tokenIsSet,
  tokenProblem,
} from './notify';

const FAKE_TOKEN = '123456:fake-token-for-tests_0123456789abcdef';
const schema = schemaJson as unknown as ConfigSchema;
const docOf = () => configJson as unknown as ConfigDoc;
const NOW = Date.parse('2026-12-09T12:00:00Z');

describe('notification field checks', () => {
  it('accepts what BotFather gives and what Telegram numbers look like', () => {
    expect(tokenProblem(FAKE_TOKEN)).toBeNull();
    expect(tokenProblem('  ')).toBeNull();
    expect(tokenProblem('not a token')).toBe('token');
    expect(chatProblem('-1001234567890')).toBeNull();
    expect(chatProblem('123456789')).toBeNull();
    expect(chatProblem('@mychannel')).toBeNull();
    expect(chatProblem('my chat')).toBe('chat');
    expect(serviceProblem('notify.mobile_app_phone')).toBeNull();
    expect(serviceProblem('mobile_app_phone')).toBe('service');
    expect(serviceProblem('notify.Mobile')).toBe('service');
  });

  it('sends only what changed', () => {
    const doc = docOf();
    expect(telegramBody(doc, '123456789', '')).toEqual({ telegram_chat_id: '123456789' });
    expect(telegramBody(doc, '123456789', FAKE_TOKEN)).toEqual({
      telegram_chat_id: '123456789',
      telegram_token: FAKE_TOKEN,
    });
    expect(telegramBody(doc, '', '')).toEqual({});
  });

  it('reads the stored state from the configuration document', () => {
    const state = initialConfigState(NOW);
    expect(tokenIsSet(configDoc(state, false))).toBe(false);
    expect(storedText(configDoc(state, false), 'notify_ha_service')).toBe('');
    expect(haConnectionSet(configDoc(state, false))).toBe(true);
    state.ha = { url: null, token: null };
    expect(haConnectionSet(configDoc(state, false))).toBe(false);
  });
});

describe('ntfy and watchdog field checks', () => {
  it('checks an ntfy server and topic as the service does', () => {
    expect(ntfyUrlProblem('https://ntfy.sh')).toBeNull();
    expect(ntfyUrlProblem('http://192.168.1.5:8080/')).toBeNull();
    expect(ntfyUrlProblem('')).toBeNull();
    expect(ntfyUrlProblem('ntfy.sh')).toBe('ntfy_url');
    expect(ntfyUrlProblem('https://ntfy.sh/?x=1')).toBe('ntfy_url');
    expect(ntfyUrlProblem('https://me:pw@ntfy.sh')).toBe('ntfy_credentials');
    expect(ntfyTopicProblem('ovenbird-x_1')).toBeNull();
    expect(ntfyTopicProblem('a b')).toBe('ntfy_topic');
    expect(ntfyTopicProblem('x'.repeat(65))).toBe('ntfy_topic');
  });

  it('checks a watchdog address: https unless http is allowed, no credentials', () => {
    expect(deadmanUrlProblem('https://hc-ping.com/abc', false)).toBeNull();
    expect(deadmanUrlProblem('http://ha.local:8123/api/webhook/x', false)).toBe('deadman_http');
    expect(deadmanUrlProblem('http://ha.local:8123/api/webhook/x', true)).toBeNull();
    expect(deadmanUrlProblem('https://u:p@hc-ping.com/x', false)).toBe('deadman_credentials');
    expect(deadmanUrlProblem('https://hc-ping.com/a b', false)).toBe('deadman_url');
    expect(deadmanUrlProblem('ftp://hc-ping.com/x', true)).toBe('deadman_url');
  });

  it('sends only what changed, and removes only what is stored and unlocked', () => {
    const state = initialConfigState(NOW);
    const doc = configDoc(state, false);
    expect(secretIsSet(doc, 'notify_ntfy_topic')).toBe(true);
    expect(ntfyBody(doc, 'https://ntfy.sh/', '', '')).toEqual({});
    expect(ntfyBody(doc, 'https://ntfy.example', 'topic-1', '')).toEqual({
      ntfy_url: 'https://ntfy.example',
      ntfy_topic: 'topic-1',
    });
    expect(deadmanMinutes(doc)).toBe(5);
    expect(deadmanBody(doc, '', 5, false)).toEqual({});
    expect(deadmanBody(doc, ' https://hc-ping.com/new ', 10, true)).toEqual({
      deadman_url: 'https://hc-ping.com/new',
      deadman_interval_s: 600,
      deadman_allow_http: true,
    });
    expect(removeNtfy(doc)).toEqual({ ntfy_url: null, ntfy_topic: null, ntfy_token: null });
    expect(removeDeadman(doc)).toEqual({ deadman_url: null });
    expect(removeDeadman(withNotifyEnv(doc, true))).toEqual({});
  });
});

describe('the settings registry', () => {
  it('has an Alerts section and keeps the connection fields out of drafts', () => {
    expect(sectionOf('alerts')).toMatchObject({ icon: 'bell' });
    expect(SECTIONS.map((s) => s.id)).toContain('alerts');
    for (const id of [
      'notify_telegram_token',
      'notify_telegram_chat_id',
      'notify_ha_service',
      'notify_ntfy_url',
      'notify_ntfy_topic',
      'notify_ntfy_token',
      'notify_deadman_url',
      'notify_deadman_interval_s',
      'notify_deadman_allow_http',
    ])
      expect(CONNECTION_FIELDS.has(id), id).toBe(true);
    expect(CONNECTION_FIELDS.has('notify_min_severity')).toBe(false);
  });
});

describe('mock PUT config/notify', () => {
  const codes = (result: { body: unknown }) =>
    ((result.body as { errors: { field: string | null; code: string }[] }).errors ?? []).map(
      (e) => `${e.field}:${e.code}`,
    );

  it('stores Telegram write-only and the service, and removes them again', () => {
    const state = initialConfigState(NOW);
    const done = setNotify(
      state,
      { telegram_token: FAKE_TOKEN, telegram_chat_id: '-100123', ha_service: 'notify.phone' },
      false,
    );
    expect(done.status).toBe(200);
    const fields = (done.body as { config: ConfigDoc }).config.fields;
    expect(fields['notify_telegram_token']).toMatchObject({ value: 'set', source: 'store' });
    expect(fields['notify_telegram_chat_id']?.value).toBe('-100123');
    expect(fields['notify_ha_service']?.value).toBe('notify.phone');
    expect(JSON.stringify(done.body)).not.toContain(FAKE_TOKEN);
    const gone = setNotify(
      state,
      { telegram_token: null, telegram_chat_id: '', ha_service: null },
      false,
    );
    expect(gone.status).toBe(200);
    expect((gone.body as { config: ConfigDoc }).config.fields['notify_telegram_token']?.value).toBe(
      'unset',
    );
  });

  it('refuses a token without chat id, the reverse, nothing changed and bad values', () => {
    const state = initialConfigState(NOW);
    expect(codes(setNotify(state, { telegram_token: FAKE_TOKEN }, false))).toEqual([
      'notify_telegram_chat_id:missing',
    ]);
    expect(codes(setNotify(state, { telegram_chat_id: '123' }, false))).toEqual([
      'notify_telegram_token:missing',
    ]);
    expect(codes(setNotify(state, { ha_service: null }, false))).toEqual(['null:no_change']);
    expect(codes(setNotify(state, { ha_service: 'phone' }, false))).toEqual([
      'notify_ha_service:invalid',
    ]);
    expect(codes(setNotify(state, { ha_service: 5 }, false))).toEqual(['notify_ha_service:type']);
    expect(setNotify(state, { other: 'x' }, false).status).toBe(400);
    expect(setNotify(state, {}, false).status).toBe(400);
  });

  it('locks the Telegram pair under the environment and lets the service through', () => {
    const state = initialConfigState(NOW);
    expect(codes(setNotify(state, { telegram_chat_id: '123' }, false, true))).toEqual([
      'notify_telegram_chat_id:locked',
    ]);
    expect(setNotify(state, { ha_service: 'notify.phone' }, false, true).status).toBe(200);
    const locked = withNotifyEnv(configDoc(state, false), true).fields['notify_telegram_token'];
    expect(locked).toMatchObject({ locked: true, source: 'env', value: 'set' });
  });

  it('sends the notification fields to PUT config/notify, not to a configuration change', () => {
    const state = initialConfigState(NOW);
    const result = validate(state, { notify_ha_service: 'notify.phone', notify_events: true });
    expect(result.errors.map((e) => `${e.field}:${e.code}`)).toEqual([
      'notify_ha_service:connection_field',
    ]);
    expect(result.errors[0]?.message).toContain('config/notify');
  });

  it('stores ntfy and the watchdog write-only and refuses what the service refuses', () => {
    const state = initialConfigState(NOW);
    const done = setNotify(
      state,
      {
        ntfy_topic: 'a-new-secret-topic',
        deadman_url: 'http://ha.local:8123/api/webhook/hidden-id',
        deadman_allow_http: true,
        deadman_interval_s: 600,
      },
      false,
    );
    expect(done.status).toBe(200);
    const fields = (done.body as { config: ConfigDoc }).config.fields;
    expect(fields['notify_ntfy_topic']).toMatchObject({ value: 'set', stored: 'set' });
    expect(fields['notify_deadman_url']).toMatchObject({ value: 'set', source: 'store' });
    expect(fields['notify_deadman_interval_s']?.value).toBe(600);
    expect(JSON.stringify(done.body)).not.toContain('hidden-id');
    expect(JSON.stringify(done.body)).not.toContain('a-new-secret-topic');
    expect(codes(setNotify(state, { deadman_allow_http: false }, false))).toEqual([
      'notify_deadman_url:https_required',
    ]);
    expect(codes(setNotify(state, { ntfy_topic: null }, false))).toEqual([
      'notify_ntfy_topic:missing',
    ]);
    expect(codes(setNotify(state, { deadman_interval_s: 30 }, false))).toEqual([
      'notify_deadman_interval_s:below_min',
    ]);
    expect(codes(setNotify(state, { deadman_interval_s: '300' }, false))).toEqual([
      'notify_deadman_interval_s:type',
    ]);
    expect(codes(setNotify(state, { ntfy_url: 'https://u:p@x.test' }, false))).toEqual([
      'notify_ntfy_url:invalid',
    ]);
    expect(codes(setNotify(state, { deadman_url: 'https://x.test/' }, false, true))).toEqual([
      'notify_deadman_url:locked',
    ]);
    const locked = withNotifyEnv(configDoc(state, false), true).fields['notify_deadman_url'];
    expect(locked).toMatchObject({ locked: true, source: 'env', value: 'set' });
  });

  it('keeps the schema texts in step: the plain settings are editable in the notify group', () => {
    for (const id of [
      'notify_min_severity',
      'notify_events',
      'notify_house_curve_proposal',
      'notify_language',
    ])
      expect(schema.fields[id]).toMatchObject({ group: 'notify', editable: true });
    for (const id of ['notify_ntfy_topic', 'notify_ntfy_token', 'notify_deadman_url'])
      expect(schema.fields[id]).toMatchObject({ group: 'notify', editable: true, type: 'secret' });
  });
});
