<!--
  FixedFields: in expert view, the options of a settings section that only the installation sets
  (the environment or the settings file; the expert tier), read-only: name, config key, value and
  where it comes from. Nothing outside expert view.

  Props: schema, config, section (SectionId).
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import { formatValue } from '$lib/core/fieldFormat';
  import type { SectionId } from '$lib/core/schema';
  import { settings, t, tc, tOpt } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import { fixedFields } from '$lib/settings/sections';

  let { schema, config, section }: { schema: ConfigSchema; config: ConfigDoc; section: SectionId } =
    $props();

  const words = $derived({
    on: t('on'),
    off: t('off'),
    none: t('fieldNone'),
    forever: t('retentionForeverValue'),
  });
  const rows = $derived(
    fixedFields(schema, section)
      .filter((id) => config.fields[id] !== undefined)
      .map((id) => ({ id, def: schema.fields[id], field: config.fields[id] })),
  );
</script>

{#if settings.expert && rows.length > 0}
  <Card
    bare
    as="section"
    class="fixed-fields"
    testid="fixed-{section}"
    aria-labelledby="fixed-title"
  >
    <h2 id="fixed-title"><Icon name="lock" size={18} />{t('fixedTitle')}</h2>
    <p class="muted hint">{t('fixedHint')}</p>
    <table class="table-cards">
      <thead>
        <tr>
          <th>{t('diffSetting')}</th>
          <th>{t('colValue')}</th>
          <th>{t('lockedSource')}</th>
        </tr>
      </thead>
      <tbody>
        {#each rows as row (row.id)}
          <tr data-testid="fixed-{row.id}" data-field={row.id}>
            <td data-label={t('diffSetting')}>
              <span class="name">{tOpt(`cfg.${row.id}.label`) ?? row.id}</span>
              <code>{row.id}</code>
            </td>
            <td data-label={t('colValue')} class="num"
              >{formatValue(row.def, row.field?.value, settings.language, words)}</td
            >
            <td data-label={t('lockedSource')}>{tc('source_', row.field?.source ?? 'default')}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </Card>
{/if}

<style>
  :global(.fixed-fields) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  h2 {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    margin: 0;
    font-size: var(--fs-heading-section);
  }
  h2 :global(.icon) {
    color: var(--muted);
  }
  .hint {
    margin: 0;
    font-size: var(--fs-caption);
  }
  td code {
    display: block;
    font-family: var(--font-mono);
    font-size: var(--fs-caption);
    color: var(--muted);
    overflow-wrap: anywhere;
  }
</style>
