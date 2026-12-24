<!--
  ForecastCard: the next 48 hours of the house curve on stacked panels with one time axis: the
  outside temperature (forecast, and measured in the past, with the blend the controller uses),
  the sun, the correction in kelvin (what the house curve and the forecast lead add to the
  configured curve) and the expected water setpoint per hour with the setpoints actually sent
  over the past part.

  Props: forecast (HouseCurveForecast | null), nowMs.
-->
<script lang="ts">
  import TimeChart, { type PanelSpec } from '$components/charts/TimeChart.svelte';
  import { SERIES } from '$components/charts/palette';
  import { formatNum } from '$lib/core/chartSummary';
  import { settings, t } from '$lib/core/settings.svelte';
  import type { Point } from '$lib/core/chart';
  import type { HouseCurveForecast } from '$lib/housecurve/types';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';

  let { forecast, nowMs }: { forecast: HouseCurveForecast | null; nowMs: number } = $props();

  const lang = $derived(settings.language);
  const hours = $derived(forecast?.hours ?? []);
  const series = (pick: (h: (typeof hours)[number]) => number | null): Point[] =>
    hours.flatMap((h): Point[] => {
      const value = pick(h);
      return value === null ? [] : [[Date.parse(h.at), value]];
    });
  const from = $derived(hours.length ? Date.parse(hours[0]!.at) : nowMs);
  const to = $derived(hours.length ? Date.parse(hours.at(-1)!.at) + 3_600_000 : nowMs + 1);
  const panels = $derived<PanelSpec[]>([
    {
      id: 'outside',
      label: t('hcFcOutside'),
      unit: '°C',
      height: 130,
      lines: [
        {
          id: 'forecast',
          label: t('hcFcForecast'),
          color: SERIES.forecast,
          dash: '4 3',
          points: series((h) => h.outside_forecast_c),
        },
        {
          id: 'measured',
          label: t('hcFcMeasured'),
          color: SERIES.outside,
          points: series((h) => h.outside_measured_c),
        },
        {
          id: 'effective',
          label: t('hcFcEffective'),
          color: SERIES.setpoint,
          points: series((h) => h.outside_effective_c),
        },
      ],
    },
    {
      id: 'sun',
      label: t('hcFcSun'),
      unit: 'W/m²',
      height: 70,
      zero: true,
      digits: 0,
      lines: [
        { id: 'sun', label: t('hcFcSun'), color: SERIES.ambient, points: series((h) => h.sun_wm2) },
      ],
    },
    {
      id: 'correction',
      label: t('hcFcCorrection'),
      unit: 'K',
      height: 110,
      zero: true,
      lines: [
        {
          id: 'curve-vs-configured',
          label: t('hcFcCurveVsConfigured'),
          color: SERIES.heat,
          points: series((h) => h.house_curve_c - h.configured_curve_c),
        },
        {
          id: 'correction',
          label: t('hcFcLeadLine'),
          color: SERIES.neutral,
          dash: '4 3',
          points: series((h) => h.correction_k),
        },
      ],
    },
    {
      id: 'water',
      label: t('hcFcWater'),
      unit: '°C',
      height: 150,
      lines: [
        {
          id: 'configured',
          label: t('hcCurveConfigured'),
          color: SERIES.neutral,
          dash: '4 3',
          points: series((h) => h.configured_curve_c),
        },
        {
          id: 'expected',
          label: t('hcFcExpected'),
          color: SERIES.setpoint,
          points: series((h) => h.expected_setpoint_c),
        },
        {
          id: 'actual',
          label: t('hcFcActual'),
          color: SERIES.outlet,
          step: true,
          points: series((h) => h.actual_setpoint_c),
        },
      ],
    },
  ]);
  const next = $derived(hours.find((h) => Date.parse(h.at) + 3_600_000 > nowMs));
</script>

<Card
  title={t('hcFcTitle')}
  subtitle={t('hcFcLead')}
  icon="clock"
  testid="hc-forecast"
  help="insights/house-curve.forecast"
  span={12}
>
  {#snippet actions()}
    <Why title={t('hcFcTitle')}><p>{t('hcFcWhy')}</p></Why>
  {/snippet}
  {#if forecast && hours.length > 0}
    <p class="meta muted" data-testid="hc-fc-meta">
      {t('hcFcMeta', { source: forecast.source, bias: formatNum(forecast.bias_k, 1, lang) })}
      {#if next}
        {t('hcFcNext', { c: formatNum(next.expected_setpoint_c, 1, lang) })}
      {/if}
    </p>
    <TimeChart
      {from}
      {to}
      title={t('hcFcTitle')}
      {panels}
      now={nowMs}
      nowLabel={t('hcNow')}
      legend="chips"
      maxGapMs={90 * 60_000}
    />
  {:else}
    <p class="muted" data-testid="hc-fc-empty">{t('hcFcEmpty')}</p>
  {/if}
</Card>

<style>
  .meta {
    margin: 0 0 var(--space-2);
  }
</style>
