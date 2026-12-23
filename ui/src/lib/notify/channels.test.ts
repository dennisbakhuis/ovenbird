import { describe, expect, it } from 'vitest';
import { makeNotifications, NO_NOTIFY_INPUTS, testNotification } from '$mock/system';
import { parseScenario } from '$mock/scenario';
import type { NotificationStatus } from '$lib/system/about';
import { anyConfigured, channelRows, haWaitingService, notifyVerdict } from './notify';

const NOW = Date.parse('2026-12-09T12:00:00Z');
const status = (cookie: string, inputs = NO_NOTIFY_INPUTS, key = 'k'): NotificationStatus =>
  makeNotifications(
    NOW,
    parseScenario(cookie ? `ovenbird_mock=${cookie}` : ''),
    key,
    inputs,
  ) as NotificationStatus;

describe('channelRows', () => {
  it('lists only the configured channels with their state', () => {
    const rows = channelRows(status('notify:mixed', NO_NOTIFY_INPUTS, 'a'));
    expect(rows.map((row) => [row.name, row.state])).toEqual([
      ['ntfy', 'working'],
      ['telegram', 'failing'],
      ['home_assistant', 'untested'],
    ]);
    const telegram = rows.find((row) => row.name === 'telegram');
    expect(telegram).toMatchObject({ server: 'api.telegram.org', target: '…321' });
    expect(telegram?.lastError?.error).toContain('401');
    expect(channelRows(status('notify:off'))).toEqual([]);
  });

  it('shows a channel that was just set up as not tested until a test arrived', () => {
    const inputs = { telegramChat: '123456789', haService: null, haReady: true };
    const before = channelRows(status('notify:off', inputs, 'b'));
    expect(before.map((row) => [row.name, row.state])).toEqual([['telegram', 'untested']]);
    testNotification(NOW, parseScenario('ovenbird_mock=notify:off'), 'b', inputs);
    const after = channelRows(status('notify:off', inputs, 'b'));
    expect(after[0]).toMatchObject({ state: 'working', test: { ok: true } });
  });

  it('makes one ntfy row for a service without channels', () => {
    const legacy = status('notify:legacy');
    expect(legacy.channels).toBeUndefined();
    expect(legacy.configured).toBeUndefined();
    expect(anyConfigured(legacy)).toBe(true);
    expect(channelRows(legacy)).toMatchObject([
      { name: 'ntfy', state: 'working', server: 'ntfy.sh', test: null },
    ]);
  });

  it('names a Home Assistant service that waits for the connection', () => {
    const waiting = status('notify:off', {
      telegramChat: null,
      haService: 'notify.mobile_app_phone',
      haReady: false,
    });
    expect(haWaitingService(waiting)).toBe('notify.mobile_app_phone');
    expect(anyConfigured(waiting)).toBe(false);
    expect(haWaitingService(status('notify:mixed'))).toBeNull();
  });
});

describe('notifyVerdict with channels', () => {
  it('counts any channel, not only ntfy', () => {
    const inputs = { telegramChat: '123456789', haService: null, haReady: true };
    expect(notifyVerdict(status('notify:off', inputs, 'c'))).toMatchObject({
      key: 'notifyVerdictUntested',
      failing: false,
    });
    expect(notifyVerdict(status('notify:off'))).toMatchObject({ key: 'notifyVerdictOff' });
  });

  it('is failing when one channel fails although ntfy works', () => {
    expect(notifyVerdict(status('notify:mixed', NO_NOTIFY_INPUTS, 'd'))).toMatchObject({
      tone: 'bad',
      failing: true,
    });
  });

  it('treats a missing watchdog as fine', () => {
    const noWatchdog = status('');
    noWatchdog.deadman = { ...noWatchdog.deadman, configured: false };
    expect(notifyVerdict(noWatchdog)).toEqual({
      tone: 'good',
      key: 'notifyVerdictNoDeadman',
      failing: false,
    });
  });
});

describe('the mock test of one target', () => {
  const scenario = parseScenario('');
  const inputs = {
    telegramChat: null,
    haService: null,
    haReady: false,
    ntfyServer: 'ntfy.example',
    deadman: { server: 'hc-ping.com', intervalS: 600 },
  };

  it('pings the watchdog once and shows it in the deadman status, not as the last test', () => {
    const before = status('', inputs, 'ping');
    expect(before.deadman).toMatchObject({ configured: true, pings: 0, interval_s: 600 });
    expect(before.health?.deadman_state).toBe('waiting');
    const result = testNotification(NOW, scenario, 'ping', inputs, 'deadman');
    expect(result.status).toBe(200);
    const body = result.body as { test: { ok: boolean; channel: string }; status: unknown };
    expect(body.test).toMatchObject({ ok: true, channel: 'deadman' });
    const after = body.status as NotificationStatus;
    expect(after.deadman.pings).toBe(1);
    expect(after.health?.deadman_state).toBe('ok');
    expect(after.ntfy.last_test?.channel).toBeUndefined();
  });

  it('tests only the named channel and refuses one that is not set up', () => {
    const result = testNotification(NOW, scenario, 'one', inputs, 'ntfy');
    const body = result.body as { test: { channels: Record<string, unknown>; channel: string } };
    expect(Object.keys(body.test.channels)).toEqual(['ntfy']);
    expect(body.test.channel).toBe('ntfy');
    expect(testNotification(NOW, scenario, 'one', inputs, 'telegram').status).toBe(409);
    expect(
      testNotification(NOW, scenario, 'one', { ...inputs, deadman: null }, 'deadman').status,
    ).toBe(409);
    expect(testNotification(NOW, scenario, 'one', inputs, 'pager').status).toBe(400);
  });
});
