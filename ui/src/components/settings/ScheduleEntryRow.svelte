<!--
  ScheduleEntryRow: one entry of the time schedule. A header with the entry's number, what it does
  in words, and its on/off switch, duplicate and delete buttons; below, the weekdays (chips and
  shortcuts), the time, the action and the value that fits it, and a collapsed "Only when…" part
  with the four optional conditions. Issues the service found for this entry show under it.

  Props: entry, comfortC, setbackK, recheckMin, powerAllowed (pump power may be chosen), issues
  (texts), disabled, highlighted, ondupe/ondelete/onchange, onshowpower (link to the power
  switch).
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Details from '$ui/Details.svelte';
  import Icon from '$ui/Icon.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Select from '$ui/Select.svelte';
  import Stepper from '$ui/Stepper.svelte';
  import Switch from '$ui/Switch.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import TimeInput from '$ui/TimeInput.svelte';
  import { formatInputNumber, parseInputNumber } from '$lib/core/fieldFormat';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';
  import { translateOptional } from '$lib/i18n';
  import { defaultValue } from '$lib/schedule/parse';
  import { degrees, daysText, weekdayName, whatText } from '$lib/schedule/text';
  import { hasConditions, targetOf } from '$lib/schedule/engine';
  import {
    ACTIONS,
    CONDITION_KEYS,
    ROOM_TARGET_MAX_C,
    ROOM_TARGET_MIN_C,
    SWITCH_ACTIONS,
    WEEKDAYS,
    WEEKEND,
    WORKDAYS,
    type ConditionKey,
    type ScheduleAction,
    type ScheduleEntry,
    type Weekday,
  } from '$lib/schedule/types';

  interface Props {
    entry: ScheduleEntry;
    comfortC: number;
    setbackK: number;
    recheckMin: number;
    powerAllowed: boolean;
    issues?: string[];
    disabled?: boolean;
    highlighted?: boolean;
    onchange: (entry: ScheduleEntry) => void;
    ondupe: () => void;
    ondelete: () => void;
    onshowpower?: () => void;
  }

  let {
    entry,
    comfortC,
    setbackK,
    recheckMin,
    powerAllowed,
    issues = [],
    disabled = false,
    highlighted = false,
    onchange,
    ondupe,
    ondelete,
    onshowpower,
  }: Props = $props();

  const language = $derived(settings.language);
  const say = (key: string, params: Record<string, string | number> = {}) =>
    translateOptional(language, key, params) ?? key;
  const slotAction = (action: ScheduleAction) => action;
  const isPower = $derived(entry.action === 'pump_power');
  const conditionCount = $derived(CONDITION_KEYS.filter((key) => entry[key] !== null).length);
  const summary = $derived(
    whatText(
      {
        action: entry.action,
        value: entry.value,
        targetC: targetOf(entry, { comfortC, setbackK }),
      },
      language,
      say,
    ),
  );
  const shown = $derived(
    entry.days.length === 0 && !issues.includes(t('scheduleNeedDay'))
      ? [t('scheduleNeedDay'), ...issues]
      : issues,
  );
  const invalid = $derived(shown.length > 0);
  const offSwitch = $derived(isPower && entry.value === 0);

  const patch = (change: Partial<ScheduleEntry>) => onchange({ ...entry, ...change });

  function toggleDay(day: Weekday): void {
    const next = entry.days.includes(day)
      ? entry.days.filter((d) => d !== day)
      : [...entry.days, day];
    patch({ days: WEEKDAYS.filter((d) => next.includes(d)) });
  }

  const same = (a: readonly Weekday[], b: readonly Weekday[]) =>
    a.length === b.length && b.every((d) => a.includes(d));

  function chooseAction(next: ScheduleAction): void {
    patch({ action: next, value: defaultValue(next, comfortC) });
  }

  function condition(key: ConditionKey, text: string): void {
    const parsed = parseInputNumber(text);
    patch({ [key]: text.trim() === '' ? null : parsed } as Partial<ScheduleEntry>);
  }

  const optionDisabled = (action: ScheduleAction) => action === 'pump_power' && !powerAllowed;
</script>

<li
  class="entry"
  class:off={!entry.enabled}
  class:invalid
  class:highlighted
  data-testid="schedule-entry-{entry.id}"
  data-entry-row={entry.id}
>
  <div class="head">
    <span class="title">
      <strong>{t('scheduleEntryTitle', { id: entry.id })}</strong>
      <span class="what" data-testid="schedule-summary-{entry.id}"
        >{daysText(entry.days, language, say)} {entry.time} · {summary}</span
      >
      {#if hasConditions(entry)}<Pill size="sm" tone="info">{t('scheduleConditionalPill')}</Pill
        >{/if}
    </span>
    <span class="tools">
      <Switch
        checked={entry.enabled}
        {disabled}
        aria-label={t('scheduleEntryEnabled', { id: entry.id })}
        data-testid="schedule-enabled-{entry.id}"
        onchange={(e) => patch({ enabled: e.currentTarget.checked })}
      />
      <Button
        variant="icon"
        {disabled}
        onclick={ondupe}
        aria-label={t('scheduleDuplicate', { id: entry.id })}
        title={t('scheduleDuplicate', { id: entry.id })}
        data-testid="schedule-dupe-{entry.id}"><Icon name="copy" size={18} /></Button
      >
      <Button
        variant="icon"
        {disabled}
        onclick={ondelete}
        aria-label={t('scheduleDelete', { id: entry.id })}
        title={t('scheduleDelete', { id: entry.id })}
        data-testid="schedule-delete-{entry.id}"><Icon name="close" size={18} /></Button
      >
    </span>
  </div>

  <div class="body">
    <div class="days" role="group" aria-label={t('scheduleDays')}>
      <span class="chips">
        {#each WEEKDAYS as day (day)}
          <Pill
            interactive
            size="md"
            tone={entry.days.includes(day) ? 'info' : 'plain'}
            pressed={entry.days.includes(day)}
            testid="schedule-day-{entry.id}-{day}"
            title={weekdayName(day, language, 'long')}
            onclick={() => !disabled && toggleDay(day)}>{weekdayName(day, language)}</Pill
          >
        {/each}
      </span>
      <span class="presets" role="group" aria-label={t('scheduleDaysPreset')}>
        <Button
          size="sm"
          variant={same(entry.days, WORKDAYS) ? 'primary' : 'default'}
          {disabled}
          data-testid="schedule-preset-work-{entry.id}"
          onclick={() => patch({ days: [...WORKDAYS] })}>{t('scheduleDaysWork')}</Button
        >
        <Button
          size="sm"
          variant={same(entry.days, WEEKEND) ? 'primary' : 'default'}
          {disabled}
          data-testid="schedule-preset-weekend-{entry.id}"
          onclick={() => patch({ days: [...WEEKEND] })}>{t('scheduleDaysWeekend')}</Button
        >
        <Button
          size="sm"
          variant={same(entry.days, WEEKDAYS) ? 'primary' : 'default'}
          {disabled}
          data-testid="schedule-preset-all-{entry.id}"
          onclick={() => patch({ days: [...WEEKDAYS] })}>{t('scheduleDaysAll')}</Button
        >
      </span>
    </div>

    <div class="fields">
      <label class="cell">
        <span class="cap">{t('scheduleTime')}</span>
        <TimeInput
          value={entry.time}
          {disabled}
          {invalid}
          data-testid="schedule-time-{entry.id}"
          onchange={(time) => patch({ time })}
        />
      </label>
      <label class="cell grow">
        <span class="cap">{t('scheduleActionLabel')}</span>
        <Select
          value={entry.action}
          {disabled}
          data-testid="schedule-action-{entry.id}"
          onchange={(e) => chooseAction(e.currentTarget.value as ScheduleAction)}
        >
          {#each ACTIONS as action (action)}
            <option value={action} disabled={optionDisabled(action)}
              >{tOpt(`scheduleAction_${slotAction(action)}`)}</option
            >
          {/each}
        </Select>
      </label>
      <div class="cell value" data-testid="schedule-value-{entry.id}">
        {#if entry.action === 'room_target'}
          <span class="cap">{t('scheduleTargetLabel')}</span>
          <Stepper
            value={entry.value ?? comfortC - 3}
            step={0.5}
            min={ROOM_TARGET_MIN_C}
            max={ROOM_TARGET_MAX_C}
            label={t('scheduleTargetLabel')}
            unit="°C"
            {disabled}
            {invalid}
            onchange={(value) => patch({ value })}
            testid="schedule-target-{entry.id}"
          />
        {:else if entry.action === 'quiet'}
          <span class="cap">{t('scheduleLevelLabel')}</span>
          <Segmented
            label={t('scheduleLevelLabel')}
            value={entry.value ?? 0}
            options={[0, 1, 2, 3].map((level) => ({
              value: level,
              label: String(level),
              testid: `schedule-level-${entry.id}-${level}`,
            }))}
            {disabled}
            appearance="joined"
            size="sm"
            onchange={(value) => patch({ value })}
          />
        {:else if SWITCH_ACTIONS.has(entry.action)}
          <span class="cap">{t('scheduleSwitchLabel')}</span>
          <Segmented
            label={t('scheduleSwitchLabel')}
            value={entry.value ?? 0}
            options={[
              { value: 0, label: t('scheduleOff'), testid: `schedule-off-${entry.id}` },
              { value: 1, label: t('scheduleOn'), testid: `schedule-on-${entry.id}` },
            ]}
            {disabled}
            appearance="joined"
            size="sm"
            onchange={(value) => patch({ value })}
          />
        {:else if entry.action === 'room_setback'}
          <span class="note" data-testid="schedule-setback-note-{entry.id}"
            >{t('scheduleSetbackNote', {
              k: setbackK,
              c: degrees(comfortC - setbackK, language),
            })}</span
          >
        {:else}
          <span class="note">{t('scheduleComfortNote', { c: degrees(comfortC, language) })}</span>
        {/if}
      </div>
    </div>

    {#if isPower && !powerAllowed}
      <InlineMessage tone="warn" icon testid="schedule-power-locked-{entry.id}">
        {t('schedulePowerLocked')}
        {#if onshowpower}
          <Button variant="link" size="sm" onclick={onshowpower}
            >{t('schedulePowerLockedLink')}</Button
          >
        {/if}
      </InlineMessage>
    {:else if isPower}
      <InlineMessage
        tone={offSwitch ? 'warn' : 'info'}
        icon
        testid="schedule-power-warning-{entry.id}"
      >
        {t('schedulePowerWarning')}
      </InlineMessage>
    {/if}

    <Details
      summary={conditionCount > 0
        ? t('scheduleWhenCount', { n: conditionCount })
        : t('scheduleWhenMore')}
      id="settings.schedule.when.{entry.id}"
      open={conditionCount > 0 && invalid}
      testid="schedule-when-{entry.id}"
    >
      <div class="conditions">
        {#each CONDITION_KEYS as key (key)}
          <label class="cell">
            <span class="cap">{tOpt(`scheduleCond_${key}`)}</span>
            <TextInput
              type="text"
              inputmode="decimal"
              autocomplete="off"
              framed
              unit="°C"
              align="end"
              value={formatInputNumber(entry[key], language)}
              placeholder={t('scheduleCondNone')}
              {disabled}
              data-testid="schedule-{key}-{entry.id}"
              onchange={(e) => condition(key, e.currentTarget.value)}
            />
          </label>
        {/each}
      </div>
      <p class="hint">{t('scheduleWhenHint', { minutes: recheckMin })}</p>
    </Details>

    {#each shown as message (message)}
      <InlineMessage tone="error" icon testid="schedule-issue-{entry.id}">{message}</InlineMessage>
    {/each}
  </div>
</li>

<style>
  .entry {
    list-style: none;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--surface);
    padding: var(--space-2) var(--space-3);
  }
  .entry.off .body,
  .entry.off .what {
    opacity: 0.6;
  }
  .entry.invalid {
    border-color: var(--status-stopped);
  }
  .entry.highlighted {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
    flex-wrap: wrap;
  }
  .title {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-2);
    min-width: 0;
  }
  .what {
    color: var(--muted);
    font-size: var(--fs-body);
  }
  .tools {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    margin-left: auto;
  }
  .body {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding-top: var(--space-2);
  }
  .days {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-3);
    align-items: center;
  }
  .chips,
  .presets {
    display: inline-flex;
    flex-wrap: wrap;
    gap: var(--space-1);
  }
  .fields,
  .conditions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-3);
    align-items: flex-end;
  }
  .cell {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    min-width: 0;
  }
  .cell.grow {
    flex: 1 1 11rem;
  }
  .cell.value {
    min-width: 11rem;
    min-height: 3rem;
    justify-content: flex-end;
  }
  .cap {
    font-size: var(--fs-sm);
    color: var(--muted);
  }
  .note {
    color: var(--muted);
    font-size: var(--fs-body);
    padding-bottom: var(--space-2);
  }
  .hint {
    margin: var(--space-2) 0 0;
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  @media (--narrow) {
    .fields,
    .conditions {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    }
    .cell.grow {
      grid-column: 1 / -1;
      order: -1;
    }
  }
</style>
