<!--
  House curve: what the house curve learned and what it asks for, as parts that add up to the
  water temperature: the heat the house loses over the outside temperature, the floor, the water
  needed over the outside temperature, the next 48 hours and the setpoint now. Visible without
  expert view; the mode and the approval of a candidate are in Settings → Heating.
-->
<script lang="ts">
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { t, tc } from '$lib/core/settings.svelte';
  import { createHouseCurve } from '$lib/housecurve/useHouseCurve.svelte';
  import FloorCard from '$components/housecurve/FloorCard.svelte';
  import ForecastCard from '$components/housecurve/ForecastCard.svelte';
  import HouseCurveStates from '$components/housecurve/HouseCurveStates.svelte';
  import LossCard from '$components/housecurve/LossCard.svelte';
  import NowCard from '$components/housecurve/NowCard.svelte';
  import WaterCard from '$components/housecurve/WaterCard.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';

  let { ctl }: { live?: LiveStore; ctl: ControlStore } = $props();

  const curve = createHouseCurve(true);
  $effect(() => curve.start());

  const data = $derived(curve.state.data);
  let nowMs = $state(Date.now());
  $effect(() => {
    void curve.state.forecast;
    nowMs = Date.now();
  });
</script>

<h1>{t('hcTitle')}</h1>
<p class="lead muted" data-help="insights/house-curve.status">{t('hcLead')}</p>

<div class="grid" data-testid="hc-page">
  {#if curve.state.phase === 'loading'}
    <HouseCurveStates kind="loading" />
  {:else if curve.state.phase === 'failed'}
    <HouseCurveStates kind="failed" onretry={() => curve.refresh()} />
  {:else if curve.state.phase === 'missing'}
    <HouseCurveStates kind="missing" />
  {:else if data}
    <div class="status" data-testid="hc-status" data-mode={data.mode} data-status={data.status}>
      <Pill
        tone={data.mode === 'on' ? 'good' : data.mode === 'advise' ? 'info' : 'neutral'}
        testid="hc-mode"
      >
        {tc('hcMode_', data.mode)}
      </Pill>
      <span>{tc('hcStatus_', data.status)}</span>
      {#if data.why_not.length > 0}
        <ul class="why" data-testid="hc-why-not">
          {#each data.why_not as reason (reason)}
            <li>{tc('hcWhyNot_', reason, { error: data.learner_error ?? '–' })}</li>
          {/each}
        </ul>
      {/if}
      {#if ctl.admin === false}
        <span class="muted" data-testid="hc-admin-hint">{t('hcAdminOnly')}</span>
      {/if}
      <a class="go" href={buildHash('settings', ['heating'])} data-testid="hc-settings-link"
        >{t('hcSettingsLink')}<Icon name="chevronRight" size={16} /></a
      >
    </div>
    <NowCard {data} biasK={curve.state.forecast?.bias_k ?? null} />
    <LossCard {data} />
    <FloorCard {data} />
    <WaterCard {data} />
    <ForecastCard forecast={curve.state.forecast} {nowMs} />
  {/if}
</div>

<style>
  .lead {
    margin: calc(-1 * var(--space-2)) 0 var(--space-4);
    max-width: 48rem;
  }
  .status {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2) var(--space-3);
  }
  .why {
    flex-basis: 100%;
    margin: 0;
    padding-left: var(--space-4);
    color: var(--muted);
  }
  .go {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    margin-left: auto;
    min-height: var(--control-h);
    font-weight: var(--fw-medium);
  }
</style>
