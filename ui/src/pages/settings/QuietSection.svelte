<!--
  Quiet hours: the switch in the header, the quiet windows on a 24 h editor, quieter starts around
  a compressor start, and the time zone the windows are read in (in the "more" fold). The switch
  and the windows save straight away (quick save) when nothing else is in the draft.
-->
<script lang="ts">
  import Details from '$ui/Details.svelte';
  import Select from '$ui/Select.svelte';
  import Button from '$ui/Button.svelte';
  import FeatureCard from '$components/settings/FeatureCard.svelte';
  import Field from '$components/settings/Field.svelte';
  import FieldGroup from '$components/settings/FieldGroup.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import QuietScheduleEditor from '$components/settings/QuietScheduleEditor.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { asWindows } from '$lib/core/fieldFormat';
  import { clockNow } from '$lib/core/format';
  import { settings, t } from '$lib/core/settings.svelte';
  import { browserZone, clockIn, timeZones } from '$lib/core/timezones';
  import { featureSpec } from '$lib/settings/features';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';

  interface Props {
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { schema, config }: Props = $props();
  const windows = $derived(asWindows(draft.value('control_quiet_windows', config)) ?? []);

  const ZONE = 'control_timezone';
  const browser = browserZone();
  const zoneValue = $derived.by(() => {
    const value = draft.value(ZONE, config);
    return typeof value === 'string' && value !== '' ? value : null;
  });
  const zone = $derived(zoneValue ?? browser ?? 'UTC');
  const zones = $derived(timeZones(zoneValue));
  let now = $state(clockNow());
  $effect(() => {
    const timer = setInterval(() => (now = clockNow()), 15_000);
    return () => clearInterval(timer);
  });
  const nowText = $derived(clockIn(now, zone, settings.language));
  const differs = $derived(browser !== null && zoneValue !== null && zoneValue !== browser);
  const startFields = $derived(
    schema.groups
      .flatMap((group) => group.fields)
      .filter((id) => id.startsWith('control_quiet_start_') && !schema.fields[id]?.read_only),
  );
  const zoneOpen = $derived(settings.expert || draft.has(ZONE) || differs);
</script>

{#snippet zoneField()}
  <Field
    id={ZONE}
    {schema}
    {config}
    {draft}
    errors={cfg.validation?.errors.filter((e) => e.field === ZONE) ?? []}
    warnings={cfg.validation?.warnings.filter((e) => e.field === ZONE) ?? []}
  >
    {#snippet editor(api)}
      <Select
        block={false}
        id="field-{ZONE}"
        value={zone}
        disabled={api.disabled}
        aria-invalid={api.invalid}
        onchange={(event) => api.set(event.currentTarget.value)}
        data-testid="quiet-timezone"
      >
        {#each zones as option (option)}<option value={option}>{option}</option>{/each}
      </Select>
    {/snippet}
  </Field>
{/snippet}

<FeatureCard spec={featureSpec('quiet')} {schema} {config}>
  <Field
    id="control_quiet_windows"
    {schema}
    {config}
    {draft}
    wide
    helpTarget="settings/quiet.windows"
    errors={cfg.validation?.errors.filter((e) => e.field === 'control_quiet_windows') ?? []}
    warnings={cfg.validation?.warnings.filter((e) => e.field === 'control_quiet_windows') ?? []}
  >
    {#snippet editor(api)}
      <QuietScheduleEditor
        {windows}
        max={schema.fields['control_quiet_windows']?.max_items}
        disabled={api.disabled}
        onchange={(next) => api.set(next)}
      />
    {/snippet}
  </Field>
  {#if nowText}
    <p class="now" data-testid="quiet-now">{t('quietNowIn', { time: nowText, zone })}</p>
  {/if}
  <FieldGroup
    {schema}
    {config}
    groups={['quiet']}
    only={startFields}
    headings={false}
    more={t('quietStartMore')}
  />
  {#if zoneOpen}
    <div class="zone" data-fields={ZONE} data-help="settings/quiet.timezone">
      {@render zoneField()}
    </div>
  {:else}
    <div class="zone" data-fields={ZONE} data-help="settings/quiet.timezone">
      <Details
        summary={t('quietZoneMore', { zone })}
        id="settings.quiet.zone"
        testid="quiet-zone-more"
      >
        {@render zoneField()}
      </Details>
    </div>
  {/if}
  {#if differs && browser}
    <div class="differs" role="status" data-testid="quiet-zone-differs">
      <span>{t('quietZoneDiffers', { browser })}</span>
      <Button onclick={() => draft.set(ZONE, browser, config)} data-testid="quiet-use-browser"
        >{t('quietUseZone', { zone: browser })}</Button
      >
    </div>
  {/if}
</FeatureCard>
<FixedFields {schema} {config} section="quiet" />

<style>
  .zone {
    border-top: 1px solid var(--border);
    padding-top: var(--space-1);
  }
  .now {
    margin: var(--space-2) 0;
    color: var(--muted);
    font-size: var(--fs-body);
  }
  .differs {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2) var(--space-3);
    margin-top: var(--space-2);
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--status-limited);
    border-radius: var(--radius);
    background: var(--status-limited-bg);
  }
</style>
