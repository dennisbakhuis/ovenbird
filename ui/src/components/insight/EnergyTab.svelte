<!--
  EnergyTab: Insights → Energy. A Today / Week / Month switch drives the figures (energy used, heat
  delivered, efficiency as COP, and the electricity of hot-water runs), the daily charts below
  them (7 days for today and week, 30 for month) and a folded "Pump wear" card with starts, running
  time and defrosts for the same range. The service reports no energy for defrosts, only their
  time, so there is no defrost kWh and the split is space heating against hot water. Loads
  api/v1/insight/daily itself; an older service without it shows nothing (the page says so). Below
  the daily charts the periods panel (PeriodsPanel) shows the months, years and heating seasons.

  Props: missing (bindable, true once the endpoint turns out not to exist).
  A11y: the range switch is a pressed-button group; the figures are a list; the charts carry their
  own text summary and arrow-key read-out.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import Details from '$ui/Details.svelte';
  import Icon from '$ui/Icon.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import { formatDuration, formatNumber } from '$lib/core/format';
  import { settings, t } from '$lib/core/settings.svelte';
  import {
    ENERGY_RANGES,
    energyDays,
    energySummary,
    type EnergyRange,
    type InsightSpan,
  } from '$lib/house/insight';
  import { createInsight } from '$lib/house/useInsight.svelte';
  import InsightCharts from './InsightCharts.svelte';
  import PeriodsPanel from './PeriodsPanel.svelte';

  let { missing = $bindable(false) }: { missing?: boolean } = $props();

  const insight = createInsight(30);
  $effect(() => insight.start());
  $effect(() => {
    missing = insight.state.phase === 'missing';
  });

  let range = $state<EnergyRange>('week');
  const lang = $derived(settings.language);
  const span = $derived<InsightSpan>(range === 'month' ? 30 : 7);
  const days = $derived(energyDays(insight.state.data?.days ?? [], range));
  const sum = $derived(energySummary(days));
  const options = $derived(
    ENERGY_RANGES.map((value) => ({
      value,
      label: t(`energyRange_${value}`),
      testid: `energy-range-${value}`,
    })),
  );
  const num = (value: number | null, digits = 1) =>
    value === null ? '–' : formatNumber(value, digits, lang);
  const figures = $derived([
    { id: 'electric', label: t('insightElectric'), value: num(sum.electricKwh), unit: 'kWh' },
    { id: 'heat', label: t('insightHeat'), value: num(sum.heatKwh), unit: 'kWh' },
    { id: 'cop', label: t('energyCop'), value: num(sum.cop), unit: '' },
    { id: 'dhw', label: t('insightHotWater'), value: num(sum.hotWaterKwh), unit: 'kWh' },
  ]);
  const wear = $derived([
    { id: 'starts', label: t('insightStarts'), value: num(sum.starts, 0) },
    {
      id: 'thermostatic',
      label: t('insightStartsThermostatic'),
      value: num(sum.thermostaticStarts, 0),
    },
    {
      id: 'run',
      label: t('insightRun'),
      value: sum.runH === null ? '–' : formatDuration(sum.runH * 3600),
    },
    { id: 'defrosts', label: t('insightDefrosts'), value: num(sum.defrosts, 0) },
    {
      id: 'defrostTime',
      label: t('energyDefrostTime'),
      value: sum.defrostH === null ? '–' : formatDuration(sum.defrostH * 3600),
    },
  ]);
</script>

{#if insight.state.phase !== 'missing'}
  <div class="stack">
    <Card title={t('energyTitle')} icon="bolt" testid="energy-summary" help="insights.energy">
      {#snippet actions()}
        <Why title={t('energyTitle')}><p>{t('energyWhy')}</p></Why>
        <Segmented
          {options}
          value={range}
          onchange={(next) => (range = next)}
          label={t('energyRangeLabel')}
          testid="energy-range"
        />
        <a class="house" href="#/insights/house" data-testid="week-house-link"
          ><Icon name="home" size={16} />{t('weekHouseLink')}</a
        >
      {/snippet}
      {#if insight.state.phase === 'loading'}
        <p class="muted">{t('insightLoading')}</p>
      {:else if insight.state.phase === 'failed'}
        <p class="muted" data-testid="insight-failed">{t('insightFailed')}</p>
      {:else if days.length === 0}
        <p class="muted">{t('insightEmpty')}</p>
      {:else}
        <ul class="figures" data-testid="energy-figures" data-range={range} data-days={days.length}>
          {#each figures as figure (figure.id)}
            <li data-testid="energy-{figure.id}">
              <span class="label muted caption">{figure.label}</span>
              <span class="value"
                >{figure.value}{#if figure.unit}<span class="unit"> {figure.unit}</span>{/if}</span
              >
            </li>
          {/each}
        </ul>
        {#if sum.hotWaterShare !== null}
          <p class="split caption" data-testid="energy-split">
            {t('energySplit', {
              heating: num(sum.electricKwh),
              second: num(sum.hotWaterKwh),
              share: Math.round(sum.hotWaterShare * 100),
            })}
          </p>
        {/if}
        {#if sum.lowCoverageDays > 0}
          <p class="caption muted">{t('insightGapCoverage', { days: sum.lowCoverageDays })}</p>
        {/if}
      {/if}
    </Card>

    <InsightCharts
      store={insight}
      {span}
      only={['electric', 'heat', 'dhw', 'cop', 'comfort']}
      help="insights.daily"
    />

    <PeriodsPanel />

    <Card testid="energy-wear-card">
      <Details summary={t('energyWear')} id="energy-wear" icon="pump" testid="energy-wear">
        <ul class="figures" data-testid="energy-wear-figures">
          {#each wear as item (item.id)}
            <li data-testid="wear-{item.id}">
              <span class="label muted caption">{item.label}</span>
              <span class="value">{item.value}</span>
            </li>
          {/each}
        </ul>
        <InsightCharts
          store={insight}
          {span}
          only={['starts', 'run', 'defrosts']}
          primary={['starts', 'run', 'defrosts']}
          title={t('energyWear')}
          testid="insight-wear"
        />
      </Details>
    </Card>
  </div>
{/if}

<style>
  .figures {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(8rem, 1fr));
    gap: var(--space-2) var(--space-4);
    margin: 0 0 var(--space-2);
    padding: 0;
    list-style: none;
  }
  .figures li {
    display: grid;
    min-width: 0;
  }
  .value {
    font-size: var(--fs-emph);
    font-weight: var(--fw-semibold);
    font-variant-numeric: tabular-nums;
  }
  .unit {
    font-size: var(--fs-caption);
    margin-left: 0.2em;
    font-weight: var(--fw-regular);
    color: var(--muted);
  }
  .split {
    margin: 0;
  }
  .house {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    font-weight: var(--fw-medium);
    text-decoration: none;
  }
  .house:hover {
    text-decoration: underline;
  }
</style>
