import type { Schemas } from '$lib/core/types';
import { getOptional, postJson } from '$lib/core/api';

export type EnvelopeRuleState = Schemas['EnvelopeStateName'];
export type EnvelopeEvidence = Schemas['EnvelopeEvidence'];
export type SafetyNet = Schemas['SafetyNet'];
export type SystemAbout = Schemas['SystemAbout'];
export type NotifyTest = Schemas['NotifyTest'];
export type NotificationStatus = Schemas['NotificationStatus'];
export type NotifyHealthState = Schemas['NotifyHealth'];

/**
 * Facts about this installation; null when the backend does not have the endpoint.
 */
export function fetchAbout(signal?: AbortSignal): Promise<SystemAbout | null> {
  return getOptional<SystemAbout>('api/v1/system/about', signal);
}

/**
 * Whether the service reports an admin password shorter than it recommends; false for an
 * older service that does not report it.
 */
export function adminPasswordShort(about: SystemAbout | null | undefined): boolean {
  return about != null && 'admin_password_short' in about && about.admin_password_short === true;
}

/**
 * The notification channels; null when the backend does not have the endpoint.
 */
export function fetchNotifications(signal?: AbortSignal): Promise<NotificationStatus | null> {
  return getOptional<NotificationStatus>('api/v1/notifications/status', signal);
}

/** What a test goes to: one channel, or `deadman` for one watchdog ping. */
export type NotifyTestTarget = Schemas['NotifyTestTarget'];

/**
 * Send a test notification now (operate): to every configured channel, or only to `channel`
 * (`deadman` sends one watchdog ping).
 */
export function sendTestNotification(
  channel?: NotifyTestTarget,
): Promise<{ test: NotifyTest; status: NotificationStatus }> {
  return postJson('api/v1/notifications/test', channel ? { channel } : {});
}
