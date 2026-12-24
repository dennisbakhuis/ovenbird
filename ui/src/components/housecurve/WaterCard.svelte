<!--
  WaterCard: the water temperature each outside temperature asks for: the configured curve, the
  curve the house curve gives with the approved parameters, and the candidate with its band.
  What lies outside the temperatures the house curve learned from is dashed; a marker shows now.

  Props: data (HouseCurveInsight).
-->
<script lang="ts">
  import XYChart, { type XYLine } from '$components/charts/XYChart.svelte';
  import { SERIES } from '$components/charts/palette';
  import { formatNum } from '$lib/core/chartSummary';
  import { settings, t } from '$lib/core/settings.svelte';
  import { bandOf, curveSegments, pairs } from '$lib/housecurve/housecurve';
  import type { HouseCurveInsight } from '$lib/housecurve/types';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';

  let { data }: { data: HouseCurveInsight } = $props();

  const lang = $derived(settings.language);
  const curves = $derived(data.curves);
  const range = $derived(bandOf(curves.measured_range));
  const line = (
    id: string,
    label: string,
    color: string,
    values: (number | null)[] | null,
  ): XYLine[] =>
    values
      ? [
          {
            id,
            label,
            color,
            segments: curveSegments(curves.outside_c, values, range).map((s) => ({
              points: s.points,
              dashed: s.extrapolated,
            })),
          },
        ]
      : [];
  const lines = $derived([
    ...line('configured', t('hcCurveConfigured'), SERIES.neutral, curves.configured),
    ...line('active', t('hcCurveActive'), SERIES.setpoint, curves.active),
    ...line('candidate', t('hcCurveCandidate'), SERIES.heat, curves.candidate),
  ]);
  const bands = $derived(
    curves.candidate_low && curves.candidate_high
      ? [
          {
            id: 'candidate-band',
            label: t('hcCurveBand'),
            color: SERIES.heat,
            upper: pairs(curves.outside_c, curves.candidate_high),
            lower: pairs(curves.outside_c, curves.candidate_low),
          },
        ]
      : [],
  );
  const now = $derived(data.now);
  const marker = $derived(
    now.outside_effective_c !== null && (now.house_curve_c ?? now.setpoint_c) !== null
      ? {
          x: now.outside_effective_c,
          y: (now.house_curve_c ?? now.setpoint_c) as number,
          label: t('hcNow'),
        }
      : null,
  );
</script>

<Card
  title={t('hcWaterTitle')}
  subtitle={t('hcWaterLead', {
    target: now.target_c === null ? '–' : formatNum(now.target_c, 1, lang),
  })}
  icon="chart"
  testid="hc-water"
  help="insights/house-curve.water"
  span={12}
>
  {#snippet actions()}
    <Why title={t('hcWaterTitle')}><p>{t('hcWaterWhy')}</p></Why>
  {/snippet}
  <XYChart
    title={t('hcWaterTitle')}
    xLabel={t('hcXOutside')}
    yLabel={t('hcYWater')}
    {lines}
    {bands}
    rules={range
      ? [
          { x: range[0], label: t('hcMeasuredEdge') },
          { x: range[1], label: t('hcMeasuredEdge') },
        ]
      : []}
    {marker}
    digits={1}
    testid="hc-water-chart"
  />
  {#if range}
    <p class="note muted" data-testid="hc-water-note">
      {t('hcWaterNote', {
        low: formatNum(range[0], 0, lang),
        high: formatNum(range[1], 0, lang),
      })}
    </p>
  {/if}
</Card>

<style>
  .note {
    margin: var(--space-2) 0 0;
    max-width: 48rem;
  }
</style>
