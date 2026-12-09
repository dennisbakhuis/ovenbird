import { describe, expect, it } from 'vitest';
import configJson from '$mock/fixtures/config.json';
import schemaJson from '$mock/fixtures/schema.json';
import { configDoc, initialConfigState, setNotify, validate, withNotifyEnv } from '$mock/config';
import { CONNECTION_FIELDS, SECTIONS, sectionOf } from '$lib/core/schema';
import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
import {
  chatProblem,
  haConnectionSet,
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

describe('the settings registry', () => {
  it('has a Notifications section in the notify group and keeps the connection fields out of drafts', () => {
    expect(sectionOf('notify')).toMatchObject({ groups: ['notify'], icon: 'bell' });
    expect(SECTIONS.map((s) => s.id)).toContain('notify');
    for (const id of ['notify_telegram_token', 'notify_telegram_chat_id', 'notify_ha_service'])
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

  it('keeps the schema texts in step: the plain settings are editable in the notify group', () => {
    for (const id of ['notify_min_severity', 'notify_events', 'notify_language'])
      expect(schema.fields[id]).toMatchObject({ group: 'notify', editable: true });
  });
});
