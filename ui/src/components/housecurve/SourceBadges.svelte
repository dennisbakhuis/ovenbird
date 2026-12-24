<!--
  SourceBadges: where each learned figure came from, as badges: a starting value from the
  analysis, learned while another controller was in charge, or learned from ovenbird's own
  control. Lists the figures under each badge.

  Props: params (HouseCurveParams).
-->
<script lang="ts">
  import { t, tc } from '$lib/core/settings.svelte';
  import { paramsBySource } from '$lib/housecurve/housecurve';
  import type { HouseCurveParams, ParamSource } from '$lib/housecurve/types';
  import Pill from '$ui/Pill.svelte';

  let { params }: { params: HouseCurveParams } = $props();

  const SOURCES: { id: ParamSource; tone: 'info' | 'neutral' | 'good' }[] = [
    { id: 'prior', tone: 'info' },
    { id: 'fit_other_controller', tone: 'neutral' },
    { id: 'fit_ovenbird', tone: 'good' },
  ];
  const groups = $derived(
    SOURCES.map((s) => ({ ...s, names: paramsBySource(params, s.id) })).filter(
      (g) => g.names.length > 0,
    ),
  );
</script>

{#if groups.length > 0}
  <ul class="sources" data-testid="hc-sources">
    {#each groups as group (group.id)}
      <li data-source={group.id}>
        <Pill tone={group.tone}>{tc('hcSourceBadge_', group.id)}</Pill>
        <span class="muted">{group.names.map((n) => tc('hcParam_', n)).join(', ')}</span>
      </li>
    {/each}
  </ul>
{:else}
  <span class="visually-hidden">{t('hcSourcesNone')}</span>
{/if}

<style>
  .sources {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-1);
  }
  li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
</style>
