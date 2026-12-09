import type { ConfigDoc } from '$lib/core/types';

export const TELEGRAM_TOKEN_RE = /^[0-9]{1,20}:[A-Za-z0-9_-]{20,128}$/;
export const TELEGRAM_CHAT_RE = /^(-?[0-9]{1,20}|@[A-Za-z][A-Za-z0-9_]{4,31})$/;
export const HA_SERVICE_RE = /^notify\.[a-z0-9_]{1,128}$/;

/** Body of `PUT config/notify`: a key left out keeps its value, `null` removes it. */
export interface NotifyBody {
  telegram_token?: string | null;
  telegram_chat_id?: string | null;
  ha_service?: string | null;
}

export type NotifyProblem = 'token' | 'chat' | 'service';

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
  return config?.fields['notify_telegram_token']?.value === 'set';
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

/** Body that removes Telegram: the token and the chat id go together. */
export const REMOVE_TELEGRAM: NotifyBody = { telegram_token: null, telegram_chat_id: null };

/** Body that removes the Home Assistant notify service. */
export const REMOVE_HA_SERVICE: NotifyBody = { ha_service: null };
