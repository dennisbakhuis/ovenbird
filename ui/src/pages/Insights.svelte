<!--
  Insights: what the house and the heat pump did, as tabs (`#/insights[/<tab>]`). Energy (the
  default) holds the energy figures with a Today / Week / Month switch, the daily charts and the
  pump wear fold, or one line when the service has no insight endpoint. Heat pump, Weather, House
  and Why load when their tab opens; Why keeps its `?at=` and `?range=` query.
-->
<script lang="ts">
  import type { Component } from 'svelte';
  import Tabs from '$ui/Tabs.svelte';
  import EnergyTab from '$components/insight/EnergyTab.svelte';
  import PageLoadFailed from '$components/shell/PageLoadFailed.svelte';
  import { retrying } from '$lib/core/chunks';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { INSIGHT_TABS, router, tabHash, tabOf, type InsightTab } from '$lib/core/router.svelte';
  import { t } from '$lib/core/settings.svelte';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  type Page = { default: Component<{ live: LiveStore; ctl: ControlStore }> };
  type PageTab = Exclude<InsightTab, 'energy'>;

  const LOAD: Record<PageTab, () => Promise<Page>> = {
    pump: retrying(() => import('./Pump.svelte')),
    weather: retrying(() => import('./Weather.svelte')),
    house: retrying(() => import('./House.svelte')),
    'house-curve': retrying(() => import('./HouseCurve.svelte')),
    why: retrying(() => import('./Setpoint.svelte')),
  };

  let chartsMissing = $state(false);

  const active = $derived(tabOf(INSIGHT_TABS, router.location.sub));
  const items = $derived(
    INSIGHT_TABS.map((tab) => ({
      id: tab,
      label: t(`tab_${tab}`),
      href: tabHash('insights', INSIGHT_TABS, tab),
    })),
  );
</script>

<div data-help="insights.tabs"><Tabs {items} {active} label={t('insightsTabs')} /></div>

{#if active === 'energy'}
  <h1 class="visually-hidden">{t('insightsEnergyTitle')}</h1>
  <EnergyTab bind:missing={chartsMissing} />
  {#if chartsMissing}
    <p class="muted" data-testid="insights-energy-missing">{t('insightsEnergyMissing')}</p>
  {/if}
{:else}
  {#await LOAD[active]() then page}
    <page.default {live} {ctl} />
  {:catch}
    <PageLoadFailed />
  {/await}
{/if}
