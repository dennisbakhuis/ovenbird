<!--
  ScheduleCard: the time schedule in Settings → Comfort. The header holds the schedule's name and
  its switch, a sentence says what it does; then the editor (week view, entries, coming changes)
  and the schedule's other settings (let it switch the pump, the setback, the recheck interval in
  a fold).
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { t } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import Field from './Field.svelte';
  import FieldGroup from './FieldGroup.svelte';

  let { schema, config }: { schema: ConfigSchema; config: ConfigDoc } = $props();

  const issues = (id: string) => ({
    errors: cfg.validation?.errors.filter((e) => e.field === id) ?? [],
    warnings: cfg.validation?.warnings.filter((e) => e.field === id) ?? [],
  });
  const present = $derived('control_schedule_entries' in schema.fields);
</script>

{#if present}
  <Card
    bare
    as="section"
    class="schedule-card"
    testid="schedule-card"
    help="settings/schedule.entries"
    aria-label={t('cfg.control_schedule_enabled.label')}
  >
    <header>
      <h2 class="name">
        <Icon name="clock" size={18} /><span>{t('cfg.control_schedule_enabled.label')}</span>
      </h2>
      <div class="switch" data-testid="schedule-switch">
        <Field
          id="control_schedule_enabled"
          {schema}
          {config}
          {draft}
          hideLabel
          hideHelp
          {...issues('control_schedule_enabled')}
        />
      </div>
    </header>
    <p class="what muted">{t('cfg.control_schedule_enabled.help')}</p>
    <Field
      id="control_schedule_entries"
      {schema}
      {config}
      {draft}
      wide
      hideLabel
      hideHelp
      {...issues('control_schedule_entries')}
    />
    <FieldGroup
      {schema}
      {config}
      groups={['schedule']}
      exclude={['control_schedule_enabled', 'control_schedule_entries']}
      headings={false}
      more={t('featureMore')}
      testid="schedule-fields"
    />
  </Card>
{/if}

<style>
  :global(.schedule-card) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-2);
  }
  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    margin: 0;
    font-size: var(--fs-emph);
  }
  .name :global(.icon) {
    color: var(--muted);
  }
  .what {
    margin: 0;
  }
  .switch {
    margin-left: auto;
  }
  .switch :global(.field) {
    padding: 0;
    border: none;
  }
  .switch :global(.field.inline) {
    grid-template-columns: auto auto;
    justify-content: start;
  }
  .switch :global(.field.inline .control) {
    justify-self: start;
  }
</style>
