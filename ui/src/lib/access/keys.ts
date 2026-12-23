import { ApiError, type ApiKeyEntry } from '$lib/core/api';

export type ExpiryChoice = 'none' | '30' | '90' | '365' | 'custom';

export const EXPIRY_CHOICES: readonly ExpiryChoice[] = ['none', '30', '90', '365', 'custom'];
export const MIN_DAYS = 1;
export const MAX_DAYS = 3650;
export const MAX_NAME = 64;

const KNOWN_REFUSALS = [
  'name_taken',
  'name_invalid',
  'key_limit',
  'expiry_invalid',
  'role_invalid',
  'purpose_invalid',
  'not_found',
  'revoked',
] as const;

/**
 * The days a choice stands for: null for no expiry, NaN for an unusable custom value.
 *
 * Parameters
 * ----------
 * choice : ExpiryChoice
 *     The chosen option.
 * custom : string | number | null
 *     The value of the custom field: text, or the number or null a number input binds.
 */
export function expiryDays(choice: ExpiryChoice, custom: string | number | null): number | null {
  if (choice === 'none') return null;
  if (choice !== 'custom') return Number(choice);
  const days = Number(String(custom ?? '').trim());
  return Number.isInteger(days) && days >= MIN_DAYS && days <= MAX_DAYS ? days : Number.NaN;
}

/**
 * Whether the name may be sent: 1 to 64 characters, not padded with spaces.
 */
export function nameValid(name: string): boolean {
  return name.length >= 1 && name.length <= MAX_NAME && name === name.trim();
}

/**
 * The message key suffix for a failed key request: the service's refusal code when known,
 * `forbidden` for 401 and 403, otherwise `failed`.
 */
export function keyErrorCode(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401 || error.status === 403) return 'forbidden';
    const code = error.code;
    if (code && (KNOWN_REFUSALS as readonly string[]).includes(code)) return code;
  }
  return 'failed';
}

/**
 * Whether a key can still authenticate.
 */
export function isLive(key: ApiKeyEntry): boolean {
  return key.state === 'active';
}
