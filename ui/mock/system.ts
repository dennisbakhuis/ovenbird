import { asCurve, curveWater } from '../src/lib/core/curve.ts';
import type { ConfigDoc } from '../src/lib/core/types';
import { MOCK_ENV_NOTIFY, type ConfigState } from './config.ts';
import { health } from './fixtures.ts';
import { notAdmin, type Scenario } from './scenario.ts';
import type { MockResult } from './trial.ts';

const MINUTE = 60_000;
const HOUR = 3_600_000;
const DAY = 24 * HOUR;
const OUTSIDE_C = 4.2;
const ENVELOPE_RULE_TEXT = [
  'on System#Boot then',
  '  #envelopeStrikes = 0;',
  '  setTimer(3, 60);',
  'end',
  '',
  'on timer=3 then',
  '  setTimer(3, 60);',
  '  if @Heating_Mode == 1 then',
  '    if @Outside_Temp <= -10 then',
  '      $curve = 39;',
  '    elseif @Outside_Temp < 0 then',
  '      $curve = 39 - ((@Outside_Temp + 10) * 5 / 10);',
  '    elseif @Outside_Temp < 15 then',
  '      $curve = 34 - (@Outside_Temp * 9 / 15);',
  '    else',
  '      $curve = 25;',
  '    end',
  '    $high = max(24, min(40, $curve + 5));',
  '    $low = min($high, max(24, $curve - 6));',
  '    if @Z1_Heat_Curve_Target_High_Temp < $low || @Z1_Heat_Curve_Target_High_Temp > $high then',
  '      #envelopeStrikes = #envelopeStrikes + 1;',
  '    else',
  '      #envelopeStrikes = 0;',
  '    end',
  '    if #envelopeStrikes >= 3 then',
  '      #envelopeStrikes = 0;',
  '      $set = min($high, max($low, $curve));',
  "      @SetCurves = concat('{zone1:{heat:{target:{high:', round($set), '}}}}');",
  '    end',
  '  else',
  '    #envelopeStrikes = 0;',
  '  end',
  'end',
  '',
].join('\n');

interface TestRecord {
  at: string;
  ok: boolean;
  error: string | null;
  by: string;
  channels?: Record<string, { ok: boolean; error: string | null }>;
}

const tests = new Map<string, TestRecord>();

const iso = (ms: number) => new Date(ms).toISOString();

function numberField(doc: ConfigDoc, id: string, fallback: number): number {
  const value = doc.fields[id]?.value;
  return typeof value === 'number' ? value : fallback;
}

/**
 * The envelope band around the envelope curve at the mock's outside temperature.
 */
function envelopeNow(doc: ConfigDoc): { outside_c: number; low_c: number; high_c: number } {
  const curve = asCurve(doc.fields['control_envelope_curve']?.value) ?? [
    [-10, 39],
    [0, 34],
    [15, 25],
  ];
  const middle = curveWater(curve, OUTSIDE_C);
  const round = (value: number) => Math.round(value * 10) / 10;
  return {
    outside_c: OUTSIDE_C,
    low_c: round(middle - numberField(doc, 'control_envelope_below_k', 6)),
    high_c: round(middle + numberField(doc, 'control_envelope_above_k', 5)),
  };
}

type ProofAction = { action: 'confirmed'; at: number } | { action: 'cleared' };

const proofs = new Map<string, ProofAction>();

/**
 * `GET system/about`: the installation's facts under the scenario. The envelope rule is declared
 * by default, recorded acting (not yet confirmed) with `envelope:recorded`, proven (recorded and
 * confirmed by an admin) with `envelope:proven` and not declared with `envelope:none`; what the
 * browser `key` confirmed or cleared with `POST trial/envelope-proof` applies on top. `releasing`:
 * a release of control restores the go-live snapshot (the controller is stopped meanwhile).
 */
export function makeAbout(
  now: number,
  scenario: Scenario,
  doc: ConfigDoc,
  paused: boolean,
  releasing = false,
  key = '',
): unknown {
  const shadow = scenario.mode === 'shadow';
  const inShadow = paused || scenario.mode !== undefined;
  const band = envelopeNow(doc);
  const installed = scenario.envelope !== 'none';
  const done = proofs.get(key);
  const seen =
    (scenario.envelope === 'proven' || scenario.envelope === 'recorded') &&
    done?.action !== 'cleared';
  const started = now - 3 * DAY - 5 * HOUR - 12 * MINUTE;
  const correction = (ago: number, from: number) => ({
    at: iso(now - ago),
    from_c: from,
    to_c: Math.round((band.low_c + band.high_c) / 2),
    outside_c: 3.1,
    low_c: band.low_c - 0.6,
    high_c: band.high_c - 0.6,
  });
  const first = seen ? correction(2 * DAY + 5 * HOUR, 46) : null;
  const proof = seen ? correction(2 * DAY + 3 * HOUR, 45) : null;
  const count = seen ? 2 : 0;
  const confirmed = !seen
    ? null
    : done?.action === 'confirmed'
      ? { by: 'admin', at: iso(done.at), count }
      : scenario.envelope === 'proven'
        ? { by: 'admin', at: iso(now - 2 * DAY), count }
        : null;
  const state = !installed
    ? 'not_declared'
    : !seen
      ? 'declared'
      : confirmed
        ? 'proven'
        : 'recorded';
  return {
    version: health.version,
    api_version: health.api_version,
    service_time: iso(now),
    timezone: String(doc.fields['control_timezone']?.value ?? 'UTC'),
    started_at: iso(started),
    uptime_s: Math.round((now - started) / 1000),
    service_starts: 7,
    previous_start: iso(started - 6 * DAY),
    failing_components: {},
    restored_state: true,
    setpoint_register: String(doc.fields['command_setpoint_register']?.value ?? ''),
    control_interval_s: numberField(doc, 'control_interval_s', 60),
    control: {
      mode: inShadow || releasing ? 'shadow' : 'auto',
      configured_mode: shadow ? 'shadow' : 'auto',
      interval_s: numberField(doc, 'control_interval_s', 60),
      ticks: Math.round((now - started) / MINUTE),
      last_tick_at: iso(Math.floor(now / MINUTE) * MINUTE),
      publishing: !inShadow,
      paused: paused || scenario.mode === 'paused',
      releasing,
      restored_state: true,
    },
    connections: {
      mqtt: {
        connected: true,
        tls: false,
        heishamon_base: 'panasonic_heat_pump',
        heishamon_alive: true,
      },
      ha: { configured: true, connected: true },
      integration_token: false,
    },
    admin_password_short: false,
    simulation: scenario.simulation === 'on',
    clock_speed: scenario.simulation === 'on' ? 60 : 1,
    safety_net: {
      envelope_rule: {
        installed,
        state,
        count,
        first_at: first?.at ?? null,
        first,
        last: proof,
        confirmed,
        adopted: inShadow ? null : proof ? 1 : 0,
      },
      envelope_now: band,
      max_supply_c: numberField(doc, 'control_max_supply_c', 40),
      min_setpoint_c: numberField(doc, 'control_min_setpoint_c', 24),
      envelope_below_k: numberField(doc, 'control_envelope_below_k', 6),
      envelope_above_k: numberField(doc, 'control_envelope_above_k', 5),
      ovenbird_corrections: { recent: 0, limit: 3, window_s: 3600, total: 0 },
      rule_text: ENVELOPE_RULE_TEXT,
    },
  };
}

/**
 * `POST trial/envelope-proof` for a browser's scenario key: `{action: confirm}` confirms the
 * recorded corrections (409 without any), `{action: clear}` forgets them and the confirmation.
 * A viewer gets 403. Answers the envelope rule as `system/about` then reports it.
 */
export function envelopeProof(
  key: string,
  body: Record<string, unknown>,
  now: number,
  scenario: Scenario,
  doc: ConfigDoc,
  paused: boolean,
): MockResult {
  if (notAdmin(scenario))
    return { status: 403, body: { detail: 'this action needs the admin role' } };
  const action = body['action'];
  if (action !== 'confirm' && action !== 'clear')
    return { status: 400, body: { detail: 'action must be confirm or clear' } };
  const rule = () =>
    (
      makeAbout(now, scenario, doc, paused, false, key) as {
        safety_net: { envelope_rule: unknown };
      }
    ).safety_net.envelope_rule as { count: number };
  if (action === 'confirm') {
    if (rule().count <= 0)
      return { status: 409, body: { detail: 'no envelope rule correction is recorded' } };
    proofs.set(key, { action: 'confirmed', at: now });
  } else proofs.set(key, { action: 'cleared' });
  return { status: 200, body: { envelope_rule: rule() } };
}

const FAILED_SENDS = 3;
const FAILING_SINCE_MS = 70 * MINUTE;

/**
 * Since when notifications fail under `notify:failing` (the `notify_failing` alarm's start).
 */
export function notifyFailingSince(now: number): string {
  return iso(now - FAILING_SINCE_MS);
}

/** The `notify_failing` alarm message under `notify:failing`. */
export const NOTIFY_FAILING_MESSAGE = `the last ${FAILED_SENDS} notifications could not be sent: HTTP 403`;

/**
 * What the notification channels set in the app need to be told apart from the scenario: the chat
 * id and the notify service as stored (or set by `notify:env`) and whether the Home Assistant
 * connection (address and token) exists.
 */
export interface NotifyInputs {
  telegramChat: string | null;
  haService: string | null;
  haReady: boolean;
}

export const NO_NOTIFY_INPUTS: NotifyInputs = {
  telegramChat: null,
  haService: null,
  haReady: false,
};

/**
 * The inputs of a browser's configuration: Telegram counts when the token and the chat id are
 * both stored (or the environment sets them under `notify:env`), Home Assistant when the service
 * is stored; it only sends when the connection exists too.
 */
export function notifyInputs(state: ConfigState, scenario: Scenario): NotifyInputs {
  const env = scenario.notify === 'env';
  const chat = env
    ? MOCK_ENV_NOTIFY.notify_telegram_chat_id
    : state.notify.telegram_token
      ? state.notify.telegram_chat_id
      : null;
  return {
    telegramChat: chat,
    haService: state.notify.ha_service,
    haReady: Boolean(state.ha.url && state.ha.token),
  };
}

const MIXED_SERVICE = 'notify.mobile_app_phone';
const TELEGRAM_ERROR = 'OSError: HTTP Error 401: Unauthorized';
const LABEL = { ntfy: 'ntfy', telegram: 'Telegram', home_assistant: 'Home Assistant' } as const;
type ChannelId = keyof typeof LABEL;

interface ChannelSpec {
  configured: boolean;
  server: string | null;
  target: string | null;
  failing: boolean;
  error: string | null;
}

function channelSpecs(scenario: Scenario, inputs: NotifyInputs): Record<ChannelId, ChannelSpec> {
  const mixed = scenario.notify === 'mixed';
  const chat = mixed ? '…321' : inputs.telegramChat ? `…${inputs.telegramChat.slice(-3)}` : null;
  const service = mixed ? MIXED_SERVICE : inputs.haService;
  const haOn = mixed || (inputs.haService !== null && inputs.haReady);
  return {
    ntfy: {
      configured: scenario.notify !== 'off',
      server: scenario.notify === 'off' ? null : 'ntfy.sh',
      target: null,
      failing: scenario.notify === 'failing',
      error: scenario.notify === 'failing' ? 'HTTP 403 from ntfy.sh' : null,
    },
    telegram: {
      configured: chat !== null,
      server: chat !== null ? 'api.telegram.org' : null,
      target: chat,
      failing: mixed,
      error: mixed ? TELEGRAM_ERROR : null,
    },
    home_assistant: {
      configured: haOn,
      server: haOn ? 'homeassistant.local' : null,
      target: service,
      failing: false,
      error: null,
    },
  };
}

const SENT_TITLE = 'ovenbird warning: foreign_writer';

/**
 * `GET notifications/status`: ntfy configured and healthy by default; `notify:off` has no ntfy,
 * `notify:failing` a failed ntfy (last test failed, last sends failed, unhealthy dead-man ping),
 * `notify:mixed` a working ntfy next to a failing Telegram and a Home Assistant service that
 * never sent, `notify:legacy` the answer of a service older than the channels (no `channels`,
 * `configured` or `failing_channels`). Telegram and Home Assistant also follow what this
 * browser saved (`inputs`) and `notify:env`. `health` is the service's one verdict (the System
 * tile and the trial checklist). A test sent from this browser (`POST notifications/test`) shows
 * up as the last test.
 */
export function makeNotifications(
  now: number,
  scenario: Scenario,
  key: string,
  inputs: NotifyInputs = NO_NOTIFY_INPUTS,
): unknown {
  const specs = channelSpecs(scenario, inputs);
  const names = Object.keys(specs) as ChannelId[];
  const configured = names.filter((name) => specs[name].configured);
  const legacy = scenario.notify === 'legacy';
  const failing = scenario.notify === 'failing';
  const testFailing = names.filter((name) => specs[name].configured && specs[name].failing);
  const recorded = tests.get(key);
  const test: TestRecord | null =
    recorded ??
    (specs.ntfy.configured
      ? {
          at: iso(now - 26 * HOUR),
          ok: !failing,
          error: failing ? 'HTTP 403 from ntfy.sh' : null,
          by: 'admin from 192.168.1.20',
        }
      : null);
  const sentBefore = (name: ChannelId): boolean =>
    name === 'ntfy' || (recorded?.channels?.[name]?.ok ?? false);
  const channelStatus = (name: ChannelId) => {
    const spec = specs[name];
    const sent = spec.configured && name === 'ntfy' ? (failing ? 1 : 4) : 0;
    return {
      configured: spec.configured,
      server: spec.server,
      target: spec.target,
      sent,
      last_sent:
        spec.configured && name === 'ntfy'
          ? { at: iso(now - 2 * HOUR - 14 * MINUTE), title: SENT_TITLE }
          : null,
      last_error: spec.failing
        ? { at: iso(now - 40 * MINUTE), error: spec.error ?? 'failed' }
        : null,
      failures_in_row: spec.failing ? FAILED_SENDS : 0,
      failing_since: spec.failing ? notifyFailingSince(now) : null,
      failing: spec.configured && spec.failing,
    };
  };
  const untried = configured.filter((name) => !sentBefore(name) && !specs[name].failing);
  const lastError = testFailing.length
    ? {
        at: iso(now - 40 * MINUTE),
        error: testFailing.map((name) => `${LABEL[name]}: ${specs[name].error}`).join('; '),
        channel: testFailing[0],
      }
    : null;
  const state =
    configured.length === 0
      ? 'not_configured'
      : testFailing.length > 0
        ? 'failing'
        : untried.length > 0
          ? 'untested'
          : 'ok';
  const reason =
    state === 'not_configured'
      ? 'no notification channel is configured'
      : state === 'failing'
        ? testFailing
            .map(
              (name) =>
                `${LABEL[name]}: the last ${FAILED_SENDS} sends failed: ${specs[name].error}`,
            )
            .join('; ')
        : state === 'untested'
          ? `nothing sent to ${untried.map((name) => LABEL[name]).join(', ')} yet`
          : null;
  const status: Record<string, unknown> = {
    configured: configured.length > 0,
    ntfy: {
      configured: specs.ntfy.configured,
      server: specs.ntfy.server,
      token: specs.ntfy.configured,
      min_severity: 'warning',
      events: false,
      sent: specs.ntfy.configured ? (failing ? 1 : 4) : 0,
      suppressed: specs.ntfy.configured ? 1 : 0,
      dropped: failing ? FAILED_SENDS : 0,
      queued: 0,
      last_sent: specs.ntfy.configured
        ? { at: iso(now - 2 * HOUR - 14 * MINUTE), title: SENT_TITLE }
        : null,
      last_error: lastError,
      last_test: test && (legacy ? { ...test, channels: undefined } : test),
      rate_limit_per_hour: 20,
    },
    channels: Object.fromEntries(names.map((name) => [name, channelStatus(name)])),
    deadman:
      scenario.notify === 'off'
        ? {
            configured: false,
            server: null,
            interval_s: 300,
            pings: 0,
            last_ok: null,
            last_error: null,
            last_skip: null,
            healthy: false,
            unhealthy_reason: 'not configured',
          }
        : {
            configured: true,
            server: 'hc-ping.com',
            interval_s: 300,
            pings: failing ? 12 : 288,
            last_ok: iso(now - (failing ? 3 * HOUR : 3 * MINUTE)),
            last_error: failing ? { at: iso(now - 2 * MINUTE), error: 'timeout after 10 s' } : null,
            last_skip: null,
            healthy: !failing,
            unhealthy_reason: failing ? 'no successful ping for 3 h' : null,
          },
    health: {
      state,
      reason,
      failing_since: testFailing.length ? notifyFailingSince(now) : null,
      failures_in_row: testFailing.length ? FAILED_SENDS : 0,
      failing_channels: testFailing,
      pending: [],
      deadman_state: scenario.notify === 'off' ? 'not_configured' : failing ? 'failing' : 'ok',
    },
  };
  if (legacy) {
    delete status['configured'];
    delete status['channels'];
    delete (status['health'] as Record<string, unknown>)['failing_channels'];
  }
  return status;
}

/**
 * `POST notifications/test` for a browser: 409 without any channel; otherwise the test goes to
 * every configured channel and is recorded: `notify:failing` fails ntfy, `notify:mixed` fails
 * Telegram, and `ok` is true only when every channel accepted it.
 */
export function testNotification(
  now: number,
  scenario: Scenario,
  key: string,
  inputs: NotifyInputs = NO_NOTIFY_INPUTS,
): MockResult {
  const specs = channelSpecs(scenario, inputs);
  const names = (Object.keys(specs) as ChannelId[]).filter((name) => specs[name].configured);
  if (names.length === 0)
    return { status: 409, body: { detail: 'notifications are not configured' } };
  const channels = Object.fromEntries(
    names.map((name) => [name, { ok: !specs[name].failing, error: specs[name].error }]),
  );
  const failed = names.filter((name) => specs[name].failing);
  const test: TestRecord = {
    at: iso(now),
    ok: failed.length === 0,
    error: failed.length
      ? failed.map((name) => `${LABEL[name]}: ${specs[name].error}`).join('; ')
      : null,
    by: 'admin',
    ...(scenario.notify === 'legacy' ? {} : { channels }),
  };
  tests.set(key, test);
  return { status: 200, body: { test, status: makeNotifications(now, scenario, key, inputs) } };
}

/**
 * Forget the last test of a browser: a channel whose values changed starts afresh.
 */
export function forgetNotifyTest(key: string): void {
  tests.delete(key);
}

/**
 * `GET diagnostics?format=json`: a small redacted bundle.
 */
export function makeDiagnostics(now: number, scenario: Scenario): unknown {
  return {
    version: health.version,
    generated: iso(now),
    health,
    notifications: makeNotifications(now, scenario, ''),
    config: { effective: { notify_ntfy_topic: 'set', notify_deadman_url: 'set' } },
    decisions: [],
    commands: [],
    alarms: [],
  };
}
