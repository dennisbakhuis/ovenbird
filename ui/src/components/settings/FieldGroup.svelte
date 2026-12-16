<!--
  FieldGroup: the fields of one or more schema groups. Basic fields are listed; advanced fields
  of each group (and the few the UI treats as advanced, `UI_ADVANCED`) sit in a collapsed
  "More: <group>" block, or `more` when given. With `collapsed` and a `title`, the whole set
  (basic and advanced) goes into one collapsed block — groups by topic. `only` picks and orders
  explicit field ids. Collapsed blocks remember their state per device and show how many of
  their fields are changed; each names its fields in `data-fields` so a `?field=` link can open
  it. In expert view nothing is folded: the advanced fields follow under a small heading.
-->
<script lang="ts">
  import { cfg } from '$lib/core/cfg.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { fieldsOf } from '$lib/core/schema';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';
  import { UI_ADVANCED } from '$lib/settings/sections';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import type { IconName } from '$lib/core/icons';
  import Details from '$ui/Details.svelte';
  import Field from './Field.svelte';

  interface Props {
    schema: ConfigSchema;
    config: ConfigDoc;
    groups: string[];
    exclude?: string[];
    only?: string[];
    title?: string;
    level?: 2 | 3;
    icon?: IconName;
    collapsed?: boolean;
    headings?: boolean;
    testid?: string;
    more?: string;
    helpTarget?: string | Record<string, string>;
  }

  let {
    schema,
    config,
    groups,
    exclude = [],
    only,
    title,
    level = 3,
    icon,
    collapsed = false,
    headings = true,
    testid,
    more,
    helpTarget,
  }: Props = $props();

  const pick = (ids: string[]) =>
    (only ? only.filter((id) => ids.includes(id)) : ids).filter((id) => !exclude.includes(id));
  const basic = (group: string) =>
    pick(fieldsOf(schema, [group], ['basic'])).filter((id) => !UI_ADVANCED.has(id));
  const advanced = (group: string) =>
    pick(fieldsOf(schema, [group], ['basic', 'advanced'])).filter(
      (id) => schema.fields[id]?.tier === 'advanced' || UI_ADVANCED.has(id),
    );
  const expert = $derived(settings.expert);
  const all = $derived(pick(fieldsOf(schema, groups, ['basic', 'advanced'])));
  const changedOf = (ids: string[]) => ids.filter((id) => draft.has(id)).length;
  const meta = (ids: string[]) => {
    const n = changedOf(ids);
    return n > 0 ? t('groupChanged', { n }) : t('groupCount', { n: ids.length });
  };
  const groupTitle = (group: string) => tOpt(`group_${group}`) ?? group;
  const helpOf = (group: string) =>
    typeof helpTarget === 'string' ? helpTarget : helpTarget?.[group];
</script>

{#snippet field(id: string)}
  <Field
    {id}
    {schema}
    {config}
    {draft}
    signals={cfg.signals}
    signalsState={cfg.signalsState}
    errors={(cfg.validation?.errors ?? []).filter((e) => e.field === id)}
    warnings={(cfg.validation?.warnings ?? []).filter((e) => e.field === id)}
  />
{/snippet}

{#if collapsed && title}
  {#if all.length > 0 && expert}
    <div
      class="block open"
      data-testid={testid ?? `group-${groups[0]}`}
      data-help={typeof helpTarget === 'string' ? helpTarget : undefined}
      data-fields={all.join(' ')}
    >
      <svelte:element this={`h${level}`} class="inline-title">{title}</svelte:element>
      <div class="fields">
        {#each all as id (id)}{@render field(id)}{/each}
      </div>
    </div>
  {:else if all.length > 0}
    <div
      class="block"
      data-testid={testid ?? `group-${groups[0]}`}
      data-help={typeof helpTarget === 'string' ? helpTarget : undefined}
      data-fields={all.join(' ')}
    >
      <Details
        summary={title}
        {icon}
        meta={meta(all)}
        id="settings.{testid ?? groups.join('-')}"
        testid="{testid ?? `group-${groups[0]}`}-details"
      >
        <div class="fields">
          {#each all as id (id)}{@render field(id)}{/each}
        </div>
      </Details>
    </div>
  {/if}
{:else}
  {#each groups as group (group)}
    {@const shown = basic(group)}
    {@const extra = advanced(group)}
    {#if shown.length > 0 || extra.length > 0}
      <section class="group" data-testid="group-{group}" data-help={helpOf(group)}>
        {#if headings && groups.length > 1 && shown.length > 0}
          <svelte:element this={`h${level}`} class="group-title">{groupTitle(group)}</svelte:element
          >
        {/if}
        {#if shown.length > 0}
          <div class="fields">
            {#each shown as id (id)}{@render field(id)}{/each}
          </div>
        {/if}
        {#if extra.length > 0 && expert}
          <div class="block open" data-fields={extra.join(' ')} data-testid="advanced-{group}">
            {#if shown.length > 0}<svelte:element
                this={`h${headings && groups.length > 1 ? level + 1 : level}`}
                class="inline-title">{t('groupAdvanced')}</svelte:element
              >{/if}
            <div class="fields">
              {#each extra as id (id)}{@render field(id)}{/each}
            </div>
          </div>
        {:else if extra.length > 0}
          <div class="block" data-fields={extra.join(' ')}>
            <Details
              summary={more ??
                (shown.length > 0
                  ? t('groupMore', { group: groupTitle(group) })
                  : groupTitle(group))}
              meta={meta(extra)}
              id="settings.adv.{group}"
              testid="advanced-{group}"
            >
              <div class="fields">
                {#each extra as id (id)}{@render field(id)}{/each}
              </div>
            </Details>
          </div>
        {/if}
      </section>
    {/if}
  {/each}
{/if}

<style>
  .group + .group:has(h3) {
    margin-top: var(--space-3);
  }
  .group .group-title {
    margin: 0;
    padding-top: var(--space-2);
    font-size: var(--fs-caption);
    font-weight: var(--fw-semibold);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }
  .fields {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .block {
    border-top: 1px solid var(--border);
    padding-top: var(--space-1);
  }
  .group > .block:first-child,
  .block:first-child {
    border-top: none;
  }
  .inline-title {
    margin: var(--space-2) 0 0;
    font-size: var(--fs-caption);
    font-weight: var(--fw-semibold);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }
  .block :global(.details .body) {
    padding-left: 1.6rem;
  }
  @media (--narrow) {
    .inline-title {
      margin: var(--space-2) 0 0;
      font-size: var(--fs-caption);
      font-weight: var(--fw-semibold);
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }
    .block :global(.details .body) {
      padding-left: 0;
    }
  }
</style>
