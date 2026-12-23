import type { ConfigDoc } from '$lib/core/types';

export const TELEGRAM_TOKEN_RE = /^[0-9]{1,20}:[A-Za-z0-9_-]{20,128}$/;
export const TELEGRAM_CHAT_RE = /^(-?[0-9]{1,20}|@[A-Za-z][A-Za-z0-9_]{4,31})$/;
export const HA_SERVICE_RE = /^notify\.[a-z0-9_]{1,128}$/;
export const NTFY_TOPIC_RE = /^[A-Za-z0-9_-]{1,64}$/;

/** The dead-man interval the service takes, in seconds (60 to 3600, 300 by default). */
export const DEADMAN_INTERVAL = { min: 60, max: 3600, fallback: 300 } as const;

/** Body of `PUT config/notify`: a key left out keeps its value, `null` removes it. */
export interface NotifyBody {
  telegram_token?: string | null;
  telegram_chat_id?: string | null;
  ha_service?: string | null;
  ntfy_url?: string | null;
  ntfy_topic?: string | null;
  ntfy_token?: string | null;
  deadman_url?: string | null;
  deadman_interval_s?: number | null;
  deadman_allow_http?: boolean | null;
}

export type NotifyProblem =
  | 'token'
  | 'chat'
  | 'service'
  | 'ntfy_url'
  | 'ntfy_credentials'
  | 'ntfy_topic'
  | 'deadman_url'
  | 'deadman_credentials'
  | 'deadman_http';

/**
 * What is wrong with a bot token as typed, mirroring the service's check (null when it passes or
 * is empty). The service has the final word.
 */
export function tokenProblem(text: string): NotifyProblem | null {
  const value = text.trim();
  return value && !TELEGRAM_TOKEN_RE.test(value) ? 'token' : null;
}

/**
 * What is wrong with a chat id as typed: a number (negative for a group) or `@channelname`.
 */
export function chatProblem(text: string): NotifyProblem | null {
  const value = text.trim();
  return value && !TELEGRAM_CHAT_RE.test(value) ? 'chat' : null;
}

/**
 * What is wrong with a Home Assistant notify service as typed: `notify.<name>`.
 */
export function serviceProblem(text: string): NotifyProblem | null {
  const value = text.trim();
  return value && !HA_SERVICE_RE.test(value) ? 'service' : null;
}

/**
 * The stored text of a plain notification field (the chat id or the notify service), '' when unset.
 */
export function storedText(config: ConfigDoc | null, id: string): string {
  const value = config?.fields[id]?.value;
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

/**
 * Whether the write-only bot token is set (the service only says `set` or `unset`).
 */
export function tokenIsSet(config: ConfigDoc | null): boolean {
  return secretIsSet(config, 'notify_telegram_token');
}

/**
 * Whether a write-only notification secret (bot token, ntfy topic or token, dead-man URL) is
 * set: the service only says `set` or `unset`.
 */
export function secretIsSet(config: ConfigDoc | null, id: string): boolean {
  return config?.fields[id]?.value === 'set';
}

function parsed(text: string): URL | null {
  try {
    return new URL(text);
  } catch {
    return null;
  }
}

/**
 * What is wrong with an ntfy server address as typed: an http(s) address without a user name,
 * password, query or fragment (null when it passes or is empty).
 */
export function ntfyUrlProblem(text: string): NotifyProblem | null {
  const value = text.trim();
  if (!value) return null;
  const url = parsed(value);
  if (!url || !['http:', 'https:'].includes(url.protocol) || !url.hostname) return 'ntfy_url';
  if (url.username || url.password || value.includes('@')) return 'ntfy_credentials';
  if (url.search || url.hash) return 'ntfy_url';
  return null;
}

/**
 * What is wrong with an ntfy topic as typed: 1 to 64 letters, digits, `-` or `_`.
 */
export function ntfyTopicProblem(text: string): NotifyProblem | null {
  const value = text.trim();
  return value && !NTFY_TOPIC_RE.test(value) ? 'ntfy_topic' : null;
}

/**
 * What is wrong with a dead-man address as typed, mirroring the service: an http(s) address with
 * a host, no spaces, no user name or password, and https unless plain http is allowed.
 */
export function deadmanUrlProblem(text: string, allowHttp: boolean): NotifyProblem | null {
  const value = text.trim();
  if (!value) return null;
  if (/\s/.test(value)) return 'deadman_url';
  const url = parsed(value);
  if (!url || !['http:', 'https:'].includes(url.protocol) || !url.hostname) return 'deadman_url';
  if (url.username || url.password) return 'deadman_credentials';
  if (url.protocol === 'http:' && !allowHttp) return 'deadman_http';
  return null;
}

/**
 * The dead-man interval in whole minutes, from the configuration (5 when it says nothing).
 */
export function deadmanMinutes(config: ConfigDoc | null): number {
  const value = Number(config?.fields['notify_deadman_interval_s']?.value);
  return Math.round((Number.isFinite(value) ? value : DEADMAN_INTERVAL.fallback) / 60);
}

/**
 * Whether plain http is allowed for the dead-man address, from the configuration.
 */
export function deadmanAllowsHttp(config: ConfigDoc | null): boolean {
  return config?.fields['notify_deadman_allow_http']?.value === true;
}

/**
 * Whether the Home Assistant connection (address and token) is set, which the notify service
 * needs: without it the Home Assistant channel stays out of use.
 */
export function haConnectionSet(config: ConfigDoc | null): boolean {
  return storedText(config, 'ha_url') !== '' && config?.fields['ha_token']?.value === 'set';
}

/**
 * Body for saving Telegram: the chat id when it changed, the token when one was typed.
 */
export function telegramBody(config: ConfigDoc | null, chat: string, token: string): NotifyBody {
  const body: NotifyBody = {};
  if (chat.trim() !== storedText(config, 'notify_telegram_chat_id'))
    body.telegram_chat_id = chat.trim() || null;
  if (token.trim()) body.telegram_token = token.trim();
  return body;
}

/**
 * Body for saving ntfy: the server when it changed, the topic and the token when one was typed.
 */
export function ntfyBody(
  config: ConfigDoc | null,
  url: string,
  topic: string,
  token: string,
): NotifyBody {
  const body: NotifyBody = {};
  if (url.trim().replace(/\/+$/, '') !== storedText(config, 'notify_ntfy_url'))
    body.ntfy_url = url.trim() || null;
  if (topic.trim()) body.ntfy_topic = topic.trim();
  if (token.trim()) body.ntfy_token = token.trim();
  return body;
}

/**
 * Body for saving the dead-man ping: the address when one was typed, the interval (given in
 * minutes) and the http switch when they changed.
 */
export function deadmanBody(
  config: ConfigDoc | null,
  url: string,
  minutes: number,
  allowHttp: boolean,
): NotifyBody {
  const body: NotifyBody = {};
  if (url.trim()) body.deadman_url = url.trim();
  if (minutes !== deadmanMinutes(config)) body.deadman_interval_s = minutes * 60;
  if (allowHttp !== deadmanAllowsHttp(config)) body.deadman_allow_http = allowHttp;
  return body;
}

/**
 * Body that removes ntfy: the server, the topic and the token, leaving out what the
 * installation sets (a locked field is refused).
 */
export function removeNtfy(config: ConfigDoc | null): NotifyBody {
  return unlockedNulls(config, {
    notify_ntfy_url: 'ntfy_url',
    notify_ntfy_topic: 'ntfy_topic',
    notify_ntfy_token: 'ntfy_token',
  });
}

/**
 * Body that removes the dead-man ping: the address, and the interval and the http switch back to
 * their defaults, leaving out what the installation sets.
 */
export function removeDeadman(config: ConfigDoc | null): NotifyBody {
  return unlockedNulls(config, {
    notify_deadman_url: 'deadman_url',
    notify_deadman_interval_s: 'deadman_interval_s',
    notify_deadman_allow_http: 'deadman_allow_http',
  });
}

function unlockedNulls(
  config: ConfigDoc | null,
  keys: Record<string, keyof NotifyBody>,
): NotifyBody {
  const body: NotifyBody = {};
  for (const [id, key] of Object.entries(keys)) {
    const field = config?.fields[id];
    if (field && !field.locked && field.source === 'store') body[key] = null;
  }
  return body;
}

/** Body that removes Telegram: the token and the chat id go together. */
export const REMOVE_TELEGRAM: NotifyBody = { telegram_token: null, telegram_chat_id: null };

/** Body that removes the Home Assistant notify service. */
export const REMOVE_HA_SERVICE: NotifyBody = { ha_service: null };
