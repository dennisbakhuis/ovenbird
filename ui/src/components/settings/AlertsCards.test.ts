// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import schemaJson from '$mock/fixtures/schema.json';
import {
  MOCK_NOTIFY_OFF,
  configDoc,
  initialConfigState,
  setNotify,
  withNotifyEnv,
  type ConfigState,
} from '$mock/config';
import { SCENARIO_COOKIE, parseScenario } from '$mock/scenario';
import { notifyInputs, testNotification } from '$mock/system';
import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
import NotifyConnectionCard from './NotifyConnectionCard.svelte';
import NtfyCard from './NtfyCard.svelte';
import WatchdogCard from './WatchdogCard.svelte';

const schema = schemaJson as unknown as ConfigSchema;
const TOPIC = 'ovenbird-topic-from-the-test';
const WEBHOOK = 'http://homeassistant.local:8123/api/webhook/a-long-random-id';

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

let state: ConfigState;
let calls: { path: string; method: string; body: Record<string, unknown> }[];

/** Answer the notify routes from the mock service, recording every request. */
function serve(cookie = ''): void {
  const scenario = parseScenario(cookie ? `${SCENARIO_COOKIE}=${cookie}` : undefined);
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      const body = JSON.parse(String(init.body ?? '{}')) as Record<string, unknown>;
      const method = init.method ?? 'GET';
      calls.push({ path, method, body });
      if (path === 'api/v1/config/notify') {
        const result = setNotify(state, body, false, scenario.notify === 'env');
        return json(result.body, result.status);
      }
      if (path === 'api/v1/notifications/test') {
        const result = testNotification(
          Date.now(),
          scenario,
          `test-${calls.length}`,
          notifyInputs(state, scenario),
          body['channel'] ?? null,
        );
        return json(result.body, result.status);
      }
      return json({ detail: 'not found' }, 404);
    }),
  );
}

const doc = (): ConfigDoc => configDoc(state, false);

beforeEach(() => {
  calls = [];
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('NtfyCard', () => {
  it('shows a stored channel with write-only secrets and tests only ntfy', async () => {
    state = initialConfigState();
    serve();
    const ontested = vi.fn();
    render(NtfyCard, { config: doc(), schema, ontested });
    expect(screen.getByTestId('notify-ntfy-status').textContent).toContain('Set up');
    expect((screen.getByTestId('notify-ntfy-url') as HTMLInputElement).value).toBe(
      'https://ntfy.sh',
    );
    const topic = screen.getByTestId('notify-ntfy-topic') as HTMLInputElement;
    expect(topic.type).toBe('password');
    expect(topic.value).toBe('');
    expect(screen.getByTestId('notify-ntfy-topic-row').textContent).toContain('A value is stored');
    expect(screen.getByTestId('notify-ntfy-save')).toHaveProperty('disabled', true);
    await fireEvent.click(screen.getByTestId('notify-ntfy-test'));
    await waitFor(() =>
      expect(screen.getByTestId('notify-ntfy-test-outcome').textContent).toContain('Test arrived'),
    );
    expect(calls.at(-1)).toMatchObject({
      path: 'api/v1/notifications/test',
      method: 'POST',
      body: { channel: 'ntfy' },
    });
    expect(ontested).toHaveBeenCalled();
  });

  it('saves a new server and topic, checking them as typed', async () => {
    state = initialConfigState(Date.now(), {}, MOCK_NOTIFY_OFF);
    serve();
    const onsaved = vi.fn();
    render(NtfyCard, { config: doc(), schema, onsaved });
    expect(screen.getByTestId('notify-ntfy-status').textContent).toContain('Not set up');
    expect(screen.getByTestId('notify-ntfy-test')).toHaveProperty('disabled', true);
    await fireEvent.input(screen.getByTestId('notify-ntfy-url'), {
      target: { value: 'https://me:pw@ntfy.example' },
    });
    expect(screen.getByTestId('notify-ntfy-url-row').textContent).toContain('access token');
    expect(screen.getByTestId('notify-ntfy-save')).toHaveProperty('disabled', true);
    await fireEvent.input(screen.getByTestId('notify-ntfy-url'), {
      target: { value: 'https://ntfy.example/' },
    });
    await fireEvent.input(screen.getByTestId('notify-ntfy-topic'), {
      target: { value: 'not a topic' },
    });
    expect(screen.getByTestId('notify-ntfy-topic-row').textContent).toContain('1 to 64');
    await fireEvent.input(screen.getByTestId('notify-ntfy-topic'), { target: { value: TOPIC } });
    await fireEvent.click(screen.getByTestId('notify-ntfy-save'));
    await waitFor(() => expect(onsaved).toHaveBeenCalled());
    expect(calls[0]?.body).toEqual({ ntfy_url: 'https://ntfy.example/', ntfy_topic: TOPIC });
    const saved = onsaved.mock.calls[0]?.[0] as ConfigDoc;
    expect(saved.fields['notify_ntfy_topic']?.value).toBe('set');
    expect(JSON.stringify(saved)).not.toContain(TOPIC);
    expect(screen.getByTestId('notify-ntfy-notice').textContent).toContain('ntfy now');
  });

  it('lists the reasons of a refused change', async () => {
    state = initialConfigState(Date.now(), {}, MOCK_NOTIFY_OFF);
    serve();
    render(NtfyCard, { config: doc(), schema });
    await fireEvent.input(screen.getByTestId('notify-ntfy-url'), {
      target: { value: 'https://ntfy.sh' },
    });
    await fireEvent.click(screen.getByTestId('notify-ntfy-save'));
    await waitFor(() => expect(screen.getByTestId('notify-ntfy-failure')).toBeTruthy());
    expect(screen.getByTestId('notify-ntfy-failure').textContent).toContain('Topic');
  });

  it('removes the stored channel', async () => {
    state = initialConfigState();
    serve();
    const onsaved = vi.fn();
    render(NtfyCard, { config: doc(), schema, onsaved });
    await fireEvent.click(screen.getByTestId('notify-ntfy-remove'));
    await waitFor(() => expect(onsaved).toHaveBeenCalled());
    expect(calls[0]?.body).toEqual({ ntfy_url: null, ntfy_topic: null, ntfy_token: null });
    expect(state.notify.ntfy_topic).toBeNull();
  });
});

describe('WatchdogCard', () => {
  it('explains itself in one line with a why, and pings once on a test', async () => {
    state = initialConfigState();
    serve();
    const ontested = vi.fn();
    render(WatchdogCard, { config: doc(), schema, ontested });
    expect(screen.getByTestId('notify-deadman-intro').textContent).toContain('when the calls stop');
    await fireEvent.click(screen.getByRole('button', { name: 'Why a watchdog ping?' }));
    expect(screen.getByTestId('notify-deadman-why').textContent).toContain('healthchecks.io');
    expect(screen.getByTestId('notify-deadman-status').textContent).toContain('Set up');
    expect(screen.getByTestId('notify-deadman-url-row').textContent).toContain('never shown again');
    await fireEvent.click(screen.getByTestId('notify-deadman-test'));
    await waitFor(() =>
      expect(screen.getByTestId('notify-deadman-test-outcome').textContent).toContain(
        'the address answered',
      ),
    );
    expect(calls.at(-1)?.body).toEqual({ channel: 'deadman' });
    const status = ontested.mock.calls[0]?.[0] as { deadman: { pings: number } };
    expect(status.deadman.pings).toBeGreaterThan(0);
  });

  it('needs plain http allowed for an http webhook, then saves it write-only', async () => {
    state = initialConfigState(Date.now(), {}, MOCK_NOTIFY_OFF);
    serve();
    const onsaved = vi.fn();
    render(WatchdogCard, { config: doc(), schema, onsaved });
    expect(screen.getByTestId('notify-deadman-status').textContent).toContain('Optional');
    expect(screen.getByTestId('notify-deadman-test')).toHaveProperty('disabled', true);
    await fireEvent.input(screen.getByTestId('notify-deadman-url'), {
      target: { value: WEBHOOK },
    });
    expect(screen.getByTestId('notify-deadman-url-row').textContent).toContain('Allow plain http');
    expect(screen.getByTestId('notify-deadman-save')).toHaveProperty('disabled', true);
    await fireEvent.click(screen.getByTestId('notify-deadman-http'));
    await fireEvent.click(screen.getByTestId('notify-deadman-interval-inc'));
    await fireEvent.click(screen.getByTestId('notify-deadman-save'));
    await waitFor(() => expect(onsaved).toHaveBeenCalled());
    expect(calls[0]?.body).toEqual({
      deadman_url: WEBHOOK,
      deadman_interval_s: 360,
      deadman_allow_http: true,
    });
    const saved = onsaved.mock.calls[0]?.[0] as ConfigDoc;
    expect(saved.fields['notify_deadman_url']?.value).toBe('set');
    expect(saved.fields['notify_deadman_interval_s']?.value).toBe(360);
    expect(JSON.stringify(saved)).not.toContain('a-long-random-id');
  });

  it('refuses a user name or password in the address', async () => {
    state = initialConfigState(Date.now(), {}, MOCK_NOTIFY_OFF);
    serve();
    render(WatchdogCard, { config: doc(), schema });
    await fireEvent.input(screen.getByTestId('notify-deadman-url'), {
      target: { value: 'https://me:secret@hc-ping.com/x' },
    });
    expect(screen.getByTestId('notify-deadman-url-row').textContent).toContain(
      'user name or password',
    );
    expect(screen.getByTestId('notify-deadman-save')).toHaveProperty('disabled', true);
  });

  it('locks what the installation sets and names the variable', () => {
    state = initialConfigState();
    serve('notify:env');
    render(WatchdogCard, { config: withNotifyEnv(doc(), true), schema });
    expect(screen.getByTestId('notify-deadman-url')).toHaveProperty('disabled', true);
    expect(screen.getByTestId('notify-deadman-http')).toHaveProperty('disabled', true);
    expect(screen.getByTestId('notify-deadman-url-row').textContent).toContain(
      'OVENBIRD_NOTIFY_DEADMAN_URL',
    );
    expect(screen.getByTestId('notify-deadman-http-row').textContent).toContain(
      'OVENBIRD_NOTIFY_DEADMAN_ALLOW_HTTP',
    );
    expect(screen.getByTestId('notify-deadman-test')).toHaveProperty('disabled', false);
    expect(setNotify(state, { deadman_url: 'https://hc-ping.com/other' }, false, true).status).toBe(
      422,
    );
  });

  it('says to save first when the service has no watchdog to test', async () => {
    state = initialConfigState(Date.now(), {}, MOCK_NOTIFY_OFF);
    serve();
    const set = configDoc(initialConfigState(), false);
    render(WatchdogCard, { config: set, schema });
    await fireEvent.click(screen.getByTestId('notify-deadman-test'));
    await waitFor(() =>
      expect(screen.getByTestId('notify-deadman-test-outcome').textContent).toContain(
        'save this first',
      ),
    );
  });
});

describe('NotifyConnectionCard', () => {
  it('tests Telegram on its own once it is set up', async () => {
    state = initialConfigState();
    serve();
    setNotify(
      state,
      { telegram_token: '123456:fake-token-for-tests_0123456789abcdef', telegram_chat_id: '42' },
      false,
    );
    render(NotifyConnectionCard, { channel: 'telegram', config: doc(), schema });
    await fireEvent.click(screen.getByTestId('notify-telegram-test'));
    await waitFor(() =>
      expect(screen.getByTestId('notify-telegram-test-outcome').textContent).toContain(
        'Test arrived',
      ),
    );
    expect(calls.at(-1)?.body).toEqual({ channel: 'telegram' });
  });
});
