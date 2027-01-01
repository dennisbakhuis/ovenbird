import { displayUnit, toDisplay } from '$lib/core/schema';
import type { FieldDef, ValidationIssue } from '$lib/core/types';

export type Lookup = (key: string, params: Record<string, string | number>) => string | undefined;

const BOUND_CODES = new Set(['below_min', 'above_max', 'below_soft_min', 'above_soft_max']);
const BOUNDS = ['min', 'max', 'soft_min', 'soft_max'] as const;
/** Cross-field checks whose `min`/`max` params are values in the stored unit of the field. */
const FIELD_VALUE_CODES = new Set([
  'trend_fast_not_below_slow',
  'floor_mild_above_cold',
  'floor_cold_not_below_mild',
  'late_raise_not_below_stop',
]);
const FIELD_VALUES = ['min', 'max'] as const;
const FIELD_PARAMS = ['min_field', 'max_field'] as const;

function plain(value: unknown): string | number | null {
  if (typeof value === 'number') return Math.round(value * 100) / 100;
  if (typeof value === 'string') return value;
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (Array.isArray(value)) return value.map((item) => plain(item) ?? '').join(', ');
  return null;
}

/**
 * Text parameters for an issue: the server's `params` (lists joined), for bound codes the
 * schema's bounds converted to the display unit of the field, and for a cross-field check on
 * values of the field its `min`/`max` converted the same way.
 */
export function issueParams(
  code: string,
  params: Record<string, unknown> | undefined,
  def: FieldDef | undefined,
): Record<string, string | number> {
  const out: Record<string, string | number> = { unit: def ? displayUnit(def) : '' };
  for (const [key, value] of Object.entries(params ?? {})) {
    const text = plain(value);
    if (text !== null) out[key] = text;
  }
  if (def && FIELD_VALUE_CODES.has(code)) {
    for (const key of FIELD_VALUES) {
      const value = params?.[key];
      if (typeof value === 'number') out[key] = plain(toDisplay(def, value)) ?? '';
    }
  }
  if (def && BOUND_CODES.has(code)) {
    for (const key of BOUNDS) {
      const bound = def[key];
      out[key] = bound === null || bound === undefined ? '' : toDisplay(def, bound);
    }
  }
  return out;
}

/**
 * Human text for a validation issue from its code and params (a field named in `min_field` or
 * `max_field` shows as its label), falling back to the server's English message and finally the
 * code.
 */
export function issueText(
  issue: Pick<ValidationIssue, 'code' | 'message'> & Partial<Pick<ValidationIssue, 'params'>>,
  def: FieldDef | undefined,
  lookup: Lookup,
): string {
  const params = issueParams(issue.code, issue.params, def);
  for (const key of FIELD_PARAMS) {
    const id = params[key];
    if (typeof id === 'string') params[key] = lookup(`cfg.${id}.label`, {}) ?? id;
  }
  return lookup(`check_${issue.code}`, params) || issue.message || issue.code;
}
