<!--
  ScheduleEditor: the editor of `control_schedule_entries`. A week view of what the entries set
  (computed in the browser the way the controller does, so unsaved edits show at once), the list
  of entries (at most 16: add, duplicate, delete, switch off) and the coming changes. Pump power
  entries need `control_schedule_power`. The service's issues show on the entry they belong to.
  An `?entry=<id>` in the address scrolls to and marks that entry.

  Props: entries, onchange, disabled, max, issues (ValidationIssue[] of the field), enabled,
  power, comfortC, setbackK, recheckS, zone, saved (the draft holds no schedule change: the
  service's preview of the coming changes is shown instead of the local one), nowMs.
-->
<script lang="ts">
  import { untrack } from 'svelte';
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import { fetchSchedulePreview } from '$lib/core/api';
  import { router } from '$lib/core/router.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import { translateOptional } from '$lib/i18n';
  import { issueText } from '$lib/settings/issues';
  import { changesBetween, weekSegments } from '$lib/schedule/engine';
  import { defaultValue, nextId } from '$lib/schedule/parse';
  import { whatText, whenText } from '$lib/schedule/text';
  import {
    MAX_ENTRIES,
    type Change,
    type ScheduleContext,
    type ScheduleEntry,
  } from '$lib/schedule/types';
  import type { ValidationIssue } from '$lib/core/types';
  import ScheduleEntryRow from './ScheduleEntryRow.svelte';
  import ScheduleWeek from './ScheduleWeek.svelte';

  interface Props {
    entries: ScheduleEntry[];
    onchange: (entries: ScheduleEntry[]) => void;
    disabled?: boolean;
    max?: number;
    issues?: ValidationIssue[];
    enabled: boolean;
    power: boolean;
    comfortC: number;
    setbackK: number;
    recheckS: number;
    zone: string;
    saved: boolean;
    nowMs: number;
    onshowpower?: () => void;
  }

  let {
    entries,
    onchange,
    disabled = false,
    max = MAX_ENTRIES,
    issues = [],
    enabled,
    power,
    comfortC,
    setbackK,
    recheckS,
    zone,
    saved,
    nowMs,
    onshowpower,
  }: Props = $props();

  const language = $derived(settings.language);
  const say = (key: string, params: Record<string, string | number> = {}) =>
    translateOptional(language, key, params) ?? key;
  const context = $derived<ScheduleContext>({ entries, zone, power, setbackK, comfortC });
  const segments = $derived(weekSegments(context, nowMs));
  const local = $derived(changesBetween(context, nowMs, nowMs + 7 * 86_400_000));
  const highlighted = $derived(Number(router.location.query['entry'] ?? NaN));

  let served = $state<Change[] | null>(null);
  $effect(() => {
    const wanted = saved && enabled;
    return untrack(() => {
      if (!wanted) {
        served = null;
        return;
      }
      const controller = new AbortController();
      fetchSchedulePreview(7, controller.signal)
        .then((preview) => {
          served = preview.changes.map((c) => ({
            slot: c.slot,
            entryId: c.entry_id,
            action: c.action,
            value: c.value,
            targetC: c.target_c,
            conditional: c.conditional,
            atMs: Date.parse(c.at),
          }));
        })
        .catch(() => {
          served = null;
        });
      return () => controller.abort();
    });
  });
  const coming = $derived((served ?? local).slice(0, 6));

  function indexOf(issue: ValidationIssue): number | null {
    const path = issue.params?.['path'];
    if (typeof path === 'string' || typeof path === 'number') {
      const index = Number(String(path).split('.')[0]);
      if (Number.isInteger(index) && index >= 0 && index < entries.length) return index;
    }
    const id = issue.params?.['id'];
    if (typeof id === 'number') {
      const found = entries.findIndex((entry) => entry.id === id);
      return found >= 0 ? found : null;
    }
    return null;
  }

  const placed = $derived.by(() => {
    const byIndex: Record<number, string[]> = {};
    const loose: string[] = [];
    const add = (index: number, text: string) =>
      (byIndex[index] = [...new Set([...(byIndex[index] ?? []), text])]);
    for (const issue of issues) {
      if (issue.code === 'room_signal_required') {
        const text = t('scheduleRoomSignalNeeded');
        const holders = entries
          .map((entry, i) => ({ entry, i }))
          .filter(({ entry }) => entry.room_above_c !== null || entry.room_below_c !== null);
        if (holders.length === 0) loose.push(text);
        for (const { i } of holders) add(i, text);
        continue;
      }
      const index = indexOf(issue);
      const text =
        issue.code === 'too_few' && String(issue.params?.['path'] ?? '').endsWith('.days')
          ? t('scheduleNeedDay')
          : issueText(issue, undefined, (key, params) => translateOptional(language, key, params));
      if (index === null) loose.push(text);
      else add(index, text);
    }
    return { byIndex, loose };
  });

  const update = (index: number, entry: ScheduleEntry) =>
    onchange(entries.map((e, i) => (i === index ? entry : e)));

  function add(): void {
    const entry: ScheduleEntry = {
      id: nextId(entries),
      enabled: true,
      days: ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'],
      time: '23:00',
      action: 'room_setback',
      value: defaultValue('room_setback', comfortC),
      outside_above_c: null,
      outside_below_c: null,
      room_above_c: null,
      room_below_c: null,
    };
    onchange([...entries, entry]);
  }

  function duplicate(index: number): void {
    const source = entries[index]!;
    const copy: ScheduleEntry = { ...source, id: nextId(entries), days: [...source.days] };
    onchange([...entries.slice(0, index + 1), copy, ...entries.slice(index + 1)]);
  }

  function pick(entryId: number): void {
    document
      .querySelector<HTMLElement>(`[data-entry-row="${entryId}"]`)
      ?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }

  $effect(() => {
    if (Number.isFinite(highlighted)) untrack(() => pick(highlighted));
  });

  const recheckMin = $derived(Math.round(recheckS / 60));
  const full = $derived(entries.length >= max);
</script>

<div class="editor" data-testid="schedule-editor">
  {#if !enabled}
    <InlineMessage tone="info" icon testid="schedule-off-note">{t('scheduleOffNote')}</InlineMessage
    >
  {/if}
  {#if !power && entries.some((e) => e.action === 'pump_power' && e.enabled)}
    <InlineMessage tone="warn" icon testid="schedule-nopower-note"
      >{t('scheduleNoPower')}</InlineMessage
    >
  {/if}

  {#if segments.length > 0}
    <section class="block" aria-label={t('scheduleWeekTitle')}>
      <h3>{t('scheduleWeekTitle')}</h3>
      <ScheduleWeek {segments} {nowMs} {zone} onpick={pick} />
    </section>
  {/if}

  <section class="block" aria-label={t('scheduleEntries')}>
    <div class="list-head">
      <h3>{t('scheduleEntries')}</h3>
      <span class="count" data-testid="schedule-count"
        >{t('scheduleCount', { n: entries.length, max })}</span
      >
    </div>
    {#if entries.length === 0}
      <p class="muted" data-testid="schedule-empty">{t('scheduleEmpty')}</p>
    {:else}
      <ul class="entries" data-testid="schedule-entries">
        {#each entries as entry, index (entry.id)}
          <ScheduleEntryRow
            {entry}
            {comfortC}
            {setbackK}
            {recheckMin}
            powerAllowed={power}
            issues={placed.byIndex[index] ?? []}
            {disabled}
            highlighted={highlighted === entry.id}
            onchange={(next) => update(index, next)}
            ondupe={() => duplicate(index)}
            ondelete={() => onchange(entries.filter((_, i) => i !== index))}
            {onshowpower}
          />
        {/each}
      </ul>
    {/if}
    {#each placed.loose as message (message)}
      <InlineMessage tone="error" icon testid="schedule-issue-loose">{message}</InlineMessage>
    {/each}
    <div class="add">
      <Button onclick={add} disabled={disabled || full} data-testid="schedule-add">
        <Icon name="plus" size={18} />{t('scheduleAdd')}
      </Button>
      {#if full}<span class="muted">{t('scheduleMax', { max })}</span>{/if}
    </div>
  </section>

  {#if enabled && coming.length > 0}
    <section class="block" aria-label={t('scheduleComing')}>
      <h3>{t('scheduleComing')}</h3>
      <ul class="coming" data-testid="schedule-coming" data-source={served ? 'service' : 'draft'}>
        {#each coming as change (`${change.entryId}-${change.atMs}`)}
          <li>
            <strong>{whenText(change.atMs, nowMs, zone, language, say)}</strong>
            {whatText(change, language, say)}
            {#if change.conditional}<span class="muted">({t('scheduleConditionalPill')})</span>{/if}
          </li>
        {/each}
      </ul>
      <p class="muted caption">
        {served ? t('scheduleComingFromService') : t('scheduleComingFromDraft')}
      </p>
    </section>
  {/if}
  <p class="muted caption">{t('scheduleZone', { zone })}</p>
</div>

<style>
  .editor {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
    width: 100%;
    min-width: 0;
  }
  .block {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    min-width: 0;
  }
  h3 {
    margin: 0;
    font-size: var(--fs-heading-sub);
  }
  .list-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }
  .count {
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .entries {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
  }
  .add {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    flex-wrap: wrap;
  }
  .coming {
    margin: 0;
    padding-left: var(--space-5);
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  .caption {
    margin: 0;
    font-size: var(--fs-caption);
  }
</style>
