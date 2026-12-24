import { sameValue } from '$lib/core/draft.svelte';
import { checkField } from '$lib/core/schema';
import type { ConfigDoc, ConfigSchema, ValidateResult } from '$lib/core/types';

/**
 * Settings that save straight away (with an undo) instead of through the review: the comfort
 * target, the boost and away defaults, the summer threshold, quiet hours, the wood-stove switch
 * and the alert preferences. Each quick save is still a new configuration version.
 */
export const QUICK_FIELDS: ReadonlySet<string> = new Set([
  'control_comfort_c',
  'control_boost_default_s',
  'control_boost_default_k',
  'control_away_target_c',
  'control_away_comfort_lead_s',
  'control_summer_off_c',
  'control_quiet_enabled',
  'control_quiet_windows',
  'control_stove_enabled',
  'notify_min_severity',
  'notify_events',
  'notify_house_curve_proposal',
  'notify_language',
]);

/** Where a quick change was made; it names the version's comment. */
export type QuickPlace = 'settings' | 'home';

/**
 * Why the draft is not applied straight away and waits for the review instead.
 */
export type QuickBlock =
  | 'not_admin'
  | 'admin_unknown'
  | 'other_changes'
  | 'locked'
  | 'invalid'
  | 'outside_soft_range'
  | 'no_change'
  | 'daily_limit'
  | 'failed';

/** How long a quick apply that was queued when the page went away may resume after a reload. */
export const RESUME_MAX_AGE_MS = 10 * 60_000;
/** After the daily limit, the saver tries again at most this often (on a new quick change). */
export const DAILY_RECHECK_MS = 60 * 60_000;

/**
 * Marks the quick saver keeps per field (the value the user quick-committed, or the value an
 * undo put back): a mark counts only while the draft still holds that very value.
 */
export function marked(
  marks: ReadonlyMap<string, unknown>,
  changes: Readonly<Record<string, unknown>>,
): Set<string> {
  return new Set(
    Object.keys(changes).filter((id) => marks.has(id) && sameValue(marks.get(id), changes[id])),
  );
}

export interface QueueInput {
  /** The whole draft: a quick apply sends all of it or nothing. */
  changes: Readonly<Record<string, unknown>>;
  admin: boolean | null;
  schema: ConfigSchema | null;
  config: ConfigDoc | null;
  /** Fields whose drafted value is an undo: they may sit outside the soft range. */
  undo?: ReadonlySet<string>;
  /**
   * Fields the user quick-committed in this flow; when given, every drafted field must be one of
   * them, so a restored version, an import or an earlier review is never applied on its own.
   */
  queued?: ReadonlySet<string>;
  /** The service said today's applies are used up. */
  daily?: boolean;
}

/**
 * Whether the draft may be applied by the quick saver, before the server has checked it: the
 * draft holds only quick fields the user quick-committed, the user is an administrator, the
 * day's applies are not used up, no field is locked, and every value is valid and inside its
 * soft range (an undo may restore a value outside it). Returns the reason it may not, or null.
 */
export function queueBlock(input: QueueInput): QuickBlock | null {
  const { changes, admin, schema, config, undo = new Set<string>(), queued, daily = false } = input;
  const fields = Object.keys(changes);
  if (fields.length === 0) return 'no_change';
  if (fields.some((id) => !QUICK_FIELDS.has(id) || (queued !== undefined && !queued.has(id))))
    return 'other_changes';
  if (!schema || !config) return 'failed';
  if (admin === false) return 'not_admin';
  if (admin === null) return 'admin_unknown';
  if (daily) return 'daily_limit';
  if (fields.some((id) => config.fields[id]?.locked === true)) return 'locked';
  for (const id of fields) {
    const value = changes[id] === null ? config.fields[id]?.default : changes[id];
    const check = checkField(schema, id, value, config);
    if (check.error) return 'invalid';
    if (check.warning && !undo.has(id)) return 'outside_soft_range';
  }
  if (
    fields.every((id) =>
      changes[id] === null
        ? config.fields[id]?.stored === null || config.fields[id]?.stored === undefined
        : sameValue(changes[id], config.fields[id]?.value),
    )
  )
    return 'no_change';
  return null;
}

/**
 * The server's check of a quick apply: a block when it found errors, or warnings on a field
 * that is not an undo (those need the review); otherwise the warning codes to acknowledge,
 * which an undo that restores a value outside the soft range needs.
 */
export function serverCheck(
  result: ValidateResult,
  undo: ReadonlySet<string> = new Set(),
): { block: QuickBlock } | { acknowledge: string[] } {
  if (result.errors.length > 0) return { block: 'invalid' };
  if (result.warnings.some((w) => !w.field || !undo.has(w.field)))
    return { block: 'outside_soft_range' };
  return { acknowledge: [...new Set(result.warnings.map((w) => w.code))] };
}

/**
 * The changes that undo a quick save: each field's stored value before it, or `null` (back to
 * the default) when it had none.
 */
export function undoChanges(fields: readonly string[], before: ConfigDoc): Record<string, unknown> {
  return Object.fromEntries(
    fields.map((id) => {
      const stored = before.fields[id]?.stored;
      return [id, stored === undefined ? null : stored];
    }),
  );
}

/**
 * Seconds to wait before the service accepts the next change (`retry_after` of a 429), or null.
 */
export function retryAfter(body: unknown): number | null {
  const value = (body as { retry_after?: unknown } | null)?.retry_after;
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
}

/**
 * What a 429 from `PUT config` means for the queue: wait the given seconds (the spacing between
 * applies), or stop for today (the daily limit, which comes without `retry_after`).
 */
export function rateOutcome(body: unknown): { wait: number } | 'daily' {
  const seconds = retryAfter(body);
  return seconds === null ? 'daily' : { wait: seconds };
}

/**
 * The fields an apply took care of: those whose draft value is still the one that was sent.
 * A field edited again while the apply ran stays in the draft for the next one.
 */
export function appliedFields(
  sent: Readonly<Record<string, unknown>>,
  now: Readonly<Record<string, unknown>>,
): string[] {
  return Object.keys(sent).filter((id) => id in now && sameValue(now[id], sent[id]));
}

/**
 * Whether the daily limit still holds back quick applies: for an hour after the service said so.
 */
export function dailyActive(dailyAt: number | null, nowMs: number): boolean {
  return dailyAt !== null && nowMs - dailyAt < DAILY_RECHECK_MS;
}

/**
 * Whether a quick apply remembered from before a reload may go on: it was queued less than
 * `RESUME_MAX_AGE_MS` ago and the draft is based on the configuration that is active now.
 */
export function resumable(
  queuedAt: number | null,
  nowMs: number,
  base: number | null,
  version: number | null,
): boolean {
  return (
    queuedAt !== null &&
    nowMs - queuedAt < RESUME_MAX_AGE_MS &&
    nowMs >= queuedAt &&
    base !== null &&
    base === version
  );
}

/**
 * Whole seconds left until `untilMs`, at least 1 while time is left and 0 once it has passed.
 */
export function secondsLeft(untilMs: number, nowMs: number): number {
  return untilMs <= nowMs ? 0 : Math.max(1, Math.ceil((untilMs - nowMs) / 1000));
}
