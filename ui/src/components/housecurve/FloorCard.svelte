<!--
  FloorCard: how much warmer than the room the water must be for a heat output, in two parts:
  the steady part (heat divided by the floor's figure K_s) and the correction for a pump that
  cycles at low load, which fades out towards the full-load heat. Starting values that came from
  the analysis and not from this house are marked.

  Props: data (HouseCurveInsight).
-->
<script lang="ts">
  import XYChart from '$components/charts/XYChart.svelte';
  import { SERIES } from '$components/charts/palette';
  import { settings, t } from '$lib/core/settings.svelte';
  import type { HouseCurveInsight } from '$lib/housecurve/types';
  import Card from '$ui/Card.svelte';
  import SourceBadges from './SourceBadges.svelte';
  import { numOr, shownParams } from '$lib/housecurve/housecurve';
  import Why from '$ui/Why.svelte';

  let { data }: { data: HouseCurveInsight } = $props();

  const lang = $derived(settings.language);
  const floor = $derived(data.floor);
  const rows = $derived(floor.table);
  const series = (pick: (r: (typeof rows)[number]) => number | null): [number, number][] =>
    rows.flatMap((r): [number, number][] => {
      const y = pick(r);
      return r.heat_w === null || y === null ? [] : [[r.heat_w, y]];
    });
  const lines = $derived([
    {
      id: 'total',
      label: t('hcFloorTotal'),
      color: SERIES.setpoint,
      segments: [{ points: series((r) => r.water_minus_room_k) }],
    },
    {
      id: 'steady',
      label: t('hcFloorSteady'),
      color: SERIES.outlet,
      segments: [
        {
          points: series((r) =>
            r.water_minus_room_k === null || r.cycling_k === null
              ? null
              : r.water_minus_room_k - r.cycling_k,
          ),
        },
      ],
    },
    {
      id: 'cycling',
      label: t('hcFloorCycling'),
      color: SERIES.heat,
      segments: [{ points: series((r) => r.cycling_k) }],
    },
  ]);
  const params = $derived(shownParams(data));
</script>

<Card
  title={t('hcFloorTitle')}
  subtitle={t('hcFloorLead')}
  icon="thermometer"
  testid="hc-floor"
  help="insights/house-curve.floor"
  span={12}
>
  {#snippet actions()}
    <Why title={t('hcFloorTitle')}><p>{t('hcFloorWhy')}</p></Why>
  {/snippet}
  <XYChart
    title={t('hcFloorTitle')}
    xLabel={t('hcXHeat')}
    yLabel={t('hcYWaterAboveRoom')}
    {lines}
    xDigits={0}
    digits={1}
    testid="hc-floor-chart"
  />
  <dl class="facts">
    <div data-testid="hc-floor-k">
      <dt>{t('hcFloorK')}</dt>
      <dd>{numOr(floor.k_w_per_k, 0, lang)} W/K</dd>
    </div>
    <div data-testid="hc-floor-ks">
      <dt>{t('hcFloorKs')}</dt>
      <dd>{numOr(floor.k_s_w_per_k, 0, lang)} W/K</dd>
    </div>
    <div data-testid="hc-floor-cfull">
      <dt>{t('hcFloorCFull')}</dt>
      <dd>{numOr(floor.c_full_k, 2, lang)} K</dd>
    </div>
    <div data-testid="hc-floor-ccycle">
      <dt>{t('hcFloorCCycle')}</dt>
      <dd>{numOr(floor.c_cycle_k, 2, lang)} K</dd>
    </div>
    <div data-testid="hc-floor-qfull">
      <dt>{t('hcFloorQFull')}</dt>
      <dd>{numOr(floor.q_full_w === null ? null : floor.q_full_w / 1000, 1, lang)} kW</dd>
    </div>
  </dl>
  {#if params}
    <div class="priors" data-testid="hc-floor-priors"><SourceBadges {params} /></div>
  {/if}
</Card>

<style>
  .facts {
    margin: var(--space-3) 0 0;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
    gap: var(--space-2) var(--space-4);
  }
  dt {
    color: var(--muted);
    font-size: var(--fs-md);
  }
  dd {
    margin: 0;
    font-weight: var(--fw-semibold);
    font-variant-numeric: tabular-nums;
  }
  .priors {
    margin: var(--space-3) 0 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
</style>
