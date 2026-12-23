<!--
  Advanced: the expert pages as tabs (`#/advanced[/<tab>]`): Go-live (the default; the trial
  checklist, criteria and release), Shadow (compare with the other controller), Replay, Signals,
  Health (health checks, notifications, safety net and About) and Data storage. Each tab loads
  when it opens. Reachable by URL whatever the expert view says; the navigation shows it only in
  expert view.
-->
<script lang="ts">
  import type { Component } from 'svelte';
  import Tabs from '$ui/Tabs.svelte';
  import PageLoadFailed from '$components/shell/PageLoadFailed.svelte';
  import { retrying } from '$lib/core/chunks';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { ADVANCED_TABS, router, tabHash, tabOf, type AdvancedTab } from '$lib/core/router.svelte';
  import { t } from '$lib/core/settings.svelte';
  import Health from './Health.svelte';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  type Page = { default: Component<{ live: LiveStore; ctl: ControlStore }> };
  type PageTab = Exclude<AdvancedTab, 'health'>;

  const LOAD: Record<PageTab, () => Promise<Page>> = {
    golive: retrying(() => import('./Trial.svelte')),
    shadow: retrying(() => import('./Shadow.svelte')),
    replay: retrying(() => import('./Replay.svelte')),
    signals: retrying(() => import('./Signals.svelte')),
    data: retrying(() => import('./Data.svelte')),
    access: retrying(() => import('./Access.svelte')),
  };
  const loadTiles = retrying(() => import('./SystemTiles.svelte'));

  const active = $derived(tabOf(ADVANCED_TABS, router.location.sub));
  const items = $derived(
    ADVANCED_TABS.map((tab) => ({
      id: tab,
      label: t(`tab_${tab}`),
      href: tabHash('advanced', ADVANCED_TABS, tab),
    })),
  );
</script>

<h1>{t('advancedTitle')}</h1>

<div data-help="advanced.tabs"><Tabs {items} {active} label={t('advancedTabs')} /></div>

{#if active === 'health'}
  <div data-help="system.health"><Health {live} /></div>
  {#await loadTiles() then tiles}<tiles.default {live} {ctl} />{:catch}<PageLoadFailed />{/await}
{:else}
  {#await LOAD[active]() then page}
    <page.default {live} {ctl} />
  {:catch}
    <PageLoadFailed />
  {/await}
{/if}
