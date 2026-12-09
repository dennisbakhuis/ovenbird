import type { NotificationStatus } from '$lib/system/about';
import { ApiError, type FailureKind } from '$lib/core/api';
import type { Alarm } from '$lib/core/types';

/** Alarm codes of the service for failing notification channels (newer services raise one). */
export const NOTIFY_ALARM_CODES: readonly string[] = ['notify_failing'];

/**
 * Whether the service already raises an alarm for failing notifications: then that alarm is what
 * Home and the strip show, not a second warning of the UI's own.
 */
export function hasNotifyAlarm(alarms: Alarm[]): boolean {
  return alarms.some((alarm) => NOTIFY_ALARM_CODES.includes(alarm.code));
}

/** The notification channels, in the order the service lists them. */
export const CHANNEL_NAMES = ['ntfy', 'telegram', 'home_assistant'] as const;
export type ChannelName = (typeof CHANNEL_NAMES)[number];

/** What a configured channel is doing: its last send arrived, failed, or it never sent yet. */
export type ChannelState = 'working' | 'failing' | 'untested';

export interface ChannelRow {
  name: ChannelName;
  state: ChannelState;
  server: string | null;
  target: string | null;
  sent: number;
  lastSent: { at: string; title: string } | null;
  lastError: { at: string; error: string } | null;
  failuresInRow: number;
  test: { ok: boolean; error: string | null } | null;
}

/**
 * Whether any channel is set up: the service's `configured`, or ntfy's own flag from a service
 * that does not report channels yet.
 */
export function anyConfigured(status: NotificationStatus): boolean {
  return status.configured ?? status.ntfy.configured;
}

function errorOf(
  value: { at: string; error: string } | string | null | undefined,
): { at: string; error: string } | null {
  if (!value) return null;
  return typeof value === 'string' ? { at: '', error: value } : value;
}

/**
 * The configured channels with their state, for the System card. A service without `channels`
 * (older than the Telegram and Home Assistant channels) has only ntfy: a row is made from its
 * ntfy block and the service's delivery verdict.
 */
export function channelRows(status: NotificationStatus): ChannelRow[] {
  const test = status.ntfy.last_test?.channels ?? {};
  if (!status.channels) {
    if (!status.ntfy.configured) return [];
    const failing = deliveryFailing(status);
    const error = errorOf(status.ntfy.last_error);
    return [
      {
        name: 'ntfy',
        state: failing ? 'failing' : status.ntfy.last_sent ? 'working' : 'untested',
        server: status.ntfy.server ?? null,
        target: null,
        sent: status.ntfy.sent ?? 0,
        lastSent: status.ntfy.last_sent ?? null,
        lastError: failing ? error : null,
        failuresInRow: status.health?.failures_in_row ?? 0,
        test: null,
      },
    ];
  }
  const rows: ChannelRow[] = [];
  for (const name of CHANNEL_NAMES) {
    const channel = status.channels[name];
    if (!channel.configured) continue;
    const outcome = test[name] ?? null;
    const failing = channel.failing === true;
    const delivered = (channel.sent ?? 0) > 0 || channel.last_sent != null || outcome?.ok === true;
    rows.push({
      name,
      state: failing ? 'failing' : delivered ? 'working' : 'untested',
      server: channel.server ?? null,
      target: channel.target ?? null,
      sent: channel.sent ?? 0,
      lastSent: channel.last_sent ?? null,
      lastError: errorOf(channel.last_error),
      failuresInRow: channel.failures_in_row ?? 0,
      test: outcome,
    });
  }
  return rows;
}

/**
 * The Home Assistant notify service that is stored but not in use because the Home Assistant
 * connection is missing (the service names it as `target` of an unconfigured channel), or null.
 */
export function haWaitingService(status: NotificationStatus): string | null {
  const channel = status.channels?.home_assistant;
  return channel && !channel.configured ? (channel.target ?? null) : null;
}

export type NotifyTone = 'good' | 'warn' | 'bad';

export type NotifyVerdictKey =
  | 'notifyVerdictOk'
  | 'notifyVerdictOff'
  | 'notifyVerdictTestFailed'
  | 'notifyVerdictDelivery'
  | 'notifyVerdictDeadman'
  | 'notifyVerdictUntested'
  | 'notifyVerdictNoDeadman';

export interface NotifyVerdict {
  tone: NotifyTone;
  key: NotifyVerdictKey;
  /** Alerts are set up but do not reach anyone: shown on Home and in the strip too. */
  failing: boolean;
}

function errorAt(value: { at: string; error: string } | string | null | undefined): number | null {
  if (!value || typeof value === 'string') return null;
  const at = Date.parse(value.at);
  return Number.isFinite(at) ? at : null;
}

/**
 * Whether the last deliveries of ntfy failed: the service's own health when it reports one
 * (`health.state` failing with sends that failed in a row), otherwise a `last_error` newer than
 * the last message that went out.
 */
export function deliveryFailing(status: NotificationStatus): boolean {
  const health = status.health;
  if (health) return health.state === 'failing' && (health.failures_in_row ?? 0) > 0;
  const failed = errorAt(status.ntfy.last_error);
  if (failed === null) return false;
  const sent = status.ntfy.last_sent ? Date.parse(status.ntfy.last_sent.at) : NaN;
  return !Number.isFinite(sent) || failed > sent;
}

function testFailed(status: NotificationStatus): boolean {
  const test = status.ntfy.last_test;
  if (!test || test.ok) return false;
  if (status.health) return status.health.state === 'failing';
  return true;
}

/**
 * One verdict on the notification channels, shared by the System tile, the trial checklist and
 * the Home/strip warning so they never disagree: no channel (bad, not "failing": nothing was set
 * up), the last test failed or the last message did not go out (bad), the dead-man ping is
 * unhealthy (warn), never tested, or all good. No dead-man ping is fine (good): it is only
 * recommended, so its text just says what it would add. `failing` marks the states in which
 * alerts are set up but do not reach anyone.
 */
export function notifyVerdict(status: NotificationStatus | null | undefined): NotifyVerdict | null {
  if (!status) return null;
  const { deadman, health } = status;
  if (!anyConfigured(status) || health?.state === 'not_configured')
    return { tone: 'bad', key: 'notifyVerdictOff', failing: false };
  if (deliveryFailing(status)) return { tone: 'bad', key: 'notifyVerdictDelivery', failing: true };
  if (testFailed(status)) return { tone: 'bad', key: 'notifyVerdictTestFailed', failing: true };
  if (health?.state === 'failing')
    return { tone: 'bad', key: 'notifyVerdictDelivery', failing: true };
  if (deadman.configured && !deadman.healthy)
    return { tone: 'warn', key: 'notifyVerdictDeadman', failing: true };
  if (health ? health.state === 'untested' : !status.ntfy.last_test)
    return { tone: 'warn', key: 'notifyVerdictUntested', failing: false };
  if (!deadman.configured) return { tone: 'good', key: 'notifyVerdictNoDeadman', failing: false };
  return { tone: 'good', key: 'notifyVerdictOk', failing: false };
}

/** Why "Send test" did not send: the failure kind and, when rate-limited, the seconds to wait. */
export interface TestFailure {
  kind: FailureKind;
  retryS: number | null;
}

/**
 * The seconds to wait from a `429` of the service (`detail.retry_after_s`), or null.
 */
export function retryAfter(error: unknown): number | null {
  if (!(error instanceof ApiError) || error.status !== 429) return null;
  const detail = (error.body as { detail?: { retry_after_s?: unknown } } | null)?.detail;
  const seconds = Number(detail?.retry_after_s);
  return Number.isFinite(seconds) && seconds >= 0 ? Math.ceil(seconds) : null;
}
