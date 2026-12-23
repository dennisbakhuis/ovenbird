import { describe, expect, it } from 'vitest';

const sources = import.meta.glob<string>(['/src/**/*.svelte', '!/src/**/*.test.svelte'], {
  query: '?raw',
  import: 'default',
  eager: true,
});

const topics = import.meta.glob<{ topic?: { id: string; sections: { target?: string }[] } }>(
  ['./content/en/*.ts', '!./content/**/*.test.ts'],
  { eager: true },
);

const TRIAL_CHECKS = [
  'shadow_days',
  'divergence',
  'envelope_rule',
  'notifications',
  'release_plan',
  'alarms',
  'room',
  'pump_snapshot',
  'envelope_proof',
  'rollback_rehearsal',
];
const PRO_PUMP_SETTINGS = [
  'quiet_mode_priority',
  'powerful_mode_time',
  'holiday_mode',
  'heater_on_outdoor',
  'heater_delay_time',
  'heater_start_delta',
  'heater_stop_delta',
];
const PRO_PUMP_ACTIONS = ['force_defrost', 'error_reset'];

const TEMPLATED_TARGETS = [
  ...TRIAL_CHECKS.map((id) => `system/trial.check-${id}`),
  ...[...PRO_PUMP_SETTINGS, ...PRO_PUMP_ACTIONS].map((id) => `pump.pro-${id.replaceAll('_', '-')}`),
];

export const PENDING_HELP_TARGETS: readonly string[] = [
  'house.loss-now',
  'house.loss-fit',
  'house.by-weather',
  'house.heat-pump',
  ...TEMPLATED_TARGETS,
];

const known = new Set(
  Object.values(topics).flatMap((module) =>
    (module.topic?.sections ?? []).flatMap((section) => (section.target ? [section.target] : [])),
  ),
);

function staticTargets(): Map<string, string[]> {
  const found = new Map<string, string[]>();
  for (const [file, text] of Object.entries(sources)) {
    if (file.includes('/lib/help/')) continue;
    for (const match of text.matchAll(/(?:data-help|\bhelp)="([^"{}<]+)"/g)) {
      const target = match[1]!;
      found.set(target, [...(found.get(target) ?? []), file]);
    }
  }
  return found;
}

describe('help targets used by the components', () => {
  const used = staticTargets();

  it('finds the targets that are written as plain strings', () => {
    expect(used.size).toBeGreaterThan(40);
  });

  it('resolves every plain-string target to a section of the English help', () => {
    const unresolved = [...used.keys()].filter(
      (target) => !known.has(target) && !PENDING_HELP_TARGETS.includes(target),
    );
    expect(unresolved).toEqual([]);
  });

  it('resolves every target that is built from an id', () => {
    const unresolved = TEMPLATED_TARGETS.filter(
      (target) => !known.has(target) && !PENDING_HELP_TARGETS.includes(target),
    );
    expect(unresolved).toEqual([]);
  });

  it('only keeps pending targets that do not resolve yet', () => {
    const resolved = PENDING_HELP_TARGETS.filter((target) => known.has(target));
    expect(resolved, 'remove these from PENDING_HELP_TARGETS').toEqual([]);
  });
});
