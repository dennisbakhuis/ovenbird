<!--
  Pump protection: a banner that these are usually best left alone, the setpoint limits, the dead
  band and wait time, then slow start, minimum run and the circulation-pump duty, each with its
  switch in its header. The duty block shows what the pump reports now (maximum and current duty,
  the fixed allowed range) as stat chips.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import StatChip from '$ui/StatChip.svelte';
  import FeatureCard from '$components/settings/FeatureCard.svelte';
  import FieldGroup from '$components/settings/FieldGroup.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import { getSignal } from '$lib/core/derive';
  import { formatNumber } from '$lib/core/format';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import { featureSpec } from '$lib/settings/features';

  interface Props {
    live: LiveStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { live, schema, config }: Props = $props();

  const min = $derived(config.fields['command_pump_duty_min']?.value);
  const max = $derived(config.fields['command_pump_duty_max']?.value);
  const reported = (id: string) => {
    const value = getSignal(live.snapshot, id)?.value;
    return typeof value === 'number' ? formatNumber(value, 0, settings.language) : '–';
  };
</script>

<InlineMessage tone="info" icon size="md" testid="protection-banner">
  {t('protectionBanner')}
</InlineMessage>

<Card bare as="div">
  <FieldGroup
    {schema}
    {config}
    groups={['limits', 'behaviour']}
    level={2}
    helpTarget={{
      limits: 'settings/behaviour.limits',
      behaviour: 'settings/behaviour.deadband',
    }}
  />
</Card>

<FeatureCard
  spec={featureSpec('slow_start')}
  {schema}
  {config}
  group="ramp"
  help="settings/behaviour.ramp"
/>
<FeatureCard
  spec={featureSpec('minimum_run')}
  {schema}
  {config}
  group="cycling"
  help="settings/behaviour.cycling"
/>
<FeatureCard spec={featureSpec('pump_duty')} {schema} {config} help="settings/pump-duty.settings">
  <section class="chips" data-testid="pump-duty-reported" data-help="settings/pump-duty.reported">
    <StatChip label={t('dutyReportedMax')} value={reported('main/Max_Pump_Duty')} icon="pump" />
    <StatChip label={t('dutyReportedNow')} value={reported('main/Pump_Duty')} icon="pump" />
    {#if typeof min === 'number' && typeof max === 'number'}
      <StatChip label={t('dutyFixedRange')} value="{min}–{max}" icon="lock" />
    {/if}
  </section>
  <FieldGroup
    {schema}
    {config}
    groups={['pump_duty']}
    exclude={['control_pump_duty']}
    headings={false}
  />
</FeatureCard>
{#if schema.groups.some((group) => group.id === 'pump_pro')}
  <Card bare as="div" testid="pump-pro-settings">
    <SectionHeader title={t('group_pump_pro')} level={2} />
    <FieldGroup {schema} {config} groups={['pump_pro']} level={2} />
    <InlineMessage tone="warn" icon testid="pump-pro-warning">{t('proModeWarning')}</InlineMessage>
  </Card>
{/if}
<FixedFields {schema} {config} section="protection" />

<style>
  .chips {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(9rem, 30%), 1fr));
    gap: var(--space-3);
  }
</style>
