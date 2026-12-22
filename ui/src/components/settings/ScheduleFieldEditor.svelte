<!--
  ScheduleFieldEditor: connects the schedule editor to the settings draft: the entries and the
  settings the week view needs (switch, pump power, setback, comfort target, time zone) are read
  from the draft, so unsaved edits show in the week at once.

  Props: id (the field id), config, draft, issues (server issues of the field), disabled, set.
-->
<script lang="ts">
  import { cfg } from '$lib/core/cfg.svelte';
  import type { DraftStore } from '$lib/core/draft.svelte';
  import { clockNow } from '$lib/core/format';
  import { browserZone } from '$lib/core/timezones';
  import type { ConfigDoc, ConfigSchema, ValidationIssue } from '$lib/core/types';
  import { asEntries, serialize } from '$lib/schedule/parse';
  import { fieldHash } from '$lib/settings/sections';
  import ScheduleEditor from './ScheduleEditor.svelte';

  interface Props {
    id: string;
    schema: ConfigSchema;
    config: ConfigDoc | null;
    draft: DraftStore;
    issues: ValidationIssue[];
    disabled: boolean;
    set: (value: unknown) => void;
  }

  let { id, schema, config, draft, issues, disabled, set }: Props = $props();

  const parts = $derived([
    id,
    'control_schedule_enabled',
    'control_schedule_power',
    'control_schedule_setback_k',
    'control_comfort_c',
    'control_timezone',
  ]);
  const num = (key: string, fallback: number): number => {
    const value = draft.value(key, config);
    return typeof value === 'number' ? value : fallback;
  };
  const zoneValue = $derived(draft.value('control_timezone', config));
  const zone = $derived(
    typeof zoneValue === 'string' && zoneValue !== '' ? zoneValue : (browserZone() ?? 'UTC'),
  );
  const saved = $derived(!parts.some((key) => draft.has(key)));

  let now = $state(clockNow());
  $effect(() => {
    const timer = setInterval(() => (now = clockNow()), 30_000);
    return () => clearInterval(timer);
  });
</script>

<ScheduleEditor
  entries={asEntries(draft.value(id, config))}
  onchange={(next) => set(serialize(next))}
  {disabled}
  max={schema.fields[id]?.max_items ?? undefined}
  {issues}
  enabled={draft.value('control_schedule_enabled', config) === true}
  power={draft.value('control_schedule_power', config) === true}
  comfortC={num('control_comfort_c', 21)}
  setbackK={num('control_schedule_setback_k', 2)}
  recheckS={num('control_schedule_recheck_s', 1800)}
  {zone}
  {saved}
  nowMs={now}
  onshowpower={() => {
    window.location.hash = fieldHash(cfg.schema, 'control_schedule_power');
  }}
/>
