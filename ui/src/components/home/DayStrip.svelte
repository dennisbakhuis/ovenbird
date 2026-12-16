<!--
  DayStrip: the last 24 hours of pump activity as state lanes (compressor, defrost, hot water,
  quiet), inside the folded pump card on Home.

  Props: lanes (LaneSpec[]), from, to (ms), loading, failed.
-->
<script lang="ts">
  import { t } from '$lib/core/settings.svelte';
  import StateStrip from '$components/charts/StateStrip.svelte';
  import type { LaneSpec } from '$components/charts/types';

  interface Props {
    lanes: LaneSpec[];
    from: number;
    to: number;
    loading: boolean;
    failed: boolean;
  }

  let { lanes, from, to, loading, failed }: Props = $props();
</script>

<div data-testid="day-strip">
  <h3 class="strip-title">{t('stripTitle')}</h3>
  {#if lanes.length > 0 && !failed}
    <StateStrip {from} {to} {lanes} now={to} title={t('stripTitle')} />
  {:else if failed}
    <p class="muted">{t('chartError')}</p>
  {:else if loading}
    <p class="muted">{t('chartLoading')}</p>
  {/if}
</div>

<style>
  .strip-title {
    margin: var(--space-2) 0 var(--space-1);
    font-size: var(--fs-body);
    font-weight: var(--fw-semibold);
  }
</style>
