<!--
  CopScatter: COP against outside temperature, one dot per hour of the last 7 days, with a
  least-squares trend line when there are enough dots. Colder hours sit lower; hours with a
  defrost fall far below the cloud. The plot is the chart kit's Scatter.

  Props: dots (CopDot[]), fit (CopFit | null), loading, failed.
  A11y: Scatter's text summary (the number of hours, the temperature and COP ranges and the
  trend), a native tooltip per dot and its "Show as table" list.
-->
<script lang="ts">
  import Scatter, { type ScatterMark, type ScatterPoint } from '$components/charts/Scatter.svelte';
  import { SERIES } from '$components/charts/palette';
  import { formatClockTime, formatNum, formatValue } from '$lib/core/chartSummary';
  import { minus } from '$lib/core/minus';
  import type { CopDot, CopFit } from '$lib/pump/pumpStats';
  import { settings, t } from '$lib/core/settings.svelte';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';

  interface Props {
    dots: CopDot[];
    fit: CopFit | null;
    loading: boolean;
    failed: boolean;
  }

  let { dots, fit, loading, failed }: Props = $props();

  const lang = $derived(settings.language);
  const marks = $derived<Record<string, ScatterMark>>({
    hour: { label: t('copMarkHour'), color: SERIES.heat, shape: 'dot' },
  });
  const points = $derived<ScatterPoint[]>(
    dots.map((dot) => ({
      x: dot.outside,
      y: dot.cop,
      mark: 'hour',
      label: `${formatClockTime(dot.t, lang, true)} · ${minus(formatValue(dot.outside, '°C', 1, lang))} · ${t('loopCop')} ${formatNum(dot.cop, 1, lang)}`,
    })),
  );
  const xs = $derived(dots.map((d) => d.outside));
  const line = $derived.by(() => {
    if (!fit || xs.length === 0) return null;
    const lo = Math.floor(Math.min(...xs, 0) - 1);
    const hi = Math.ceil(Math.max(...xs, 1) + 1);
    const at = (x: number) => Math.max(fit.intercept + fit.slope * x, 0);
    return { from: [lo, at(lo)] as [number, number], to: [hi, at(hi)] as [number, number] };
  });
  const summary = $derived(
    dots.length === 0
      ? t('copNone')
      : t('copSummary', {
          n: dots.length,
          min: minus(formatValue(Math.min(...xs), '°C', 0, lang)),
          max: minus(formatValue(Math.max(...xs), '°C', 0, lang)),
          low: formatNum(Math.min(...dots.map((d) => d.cop)), 1, lang),
          high: formatNum(Math.max(...dots.map((d) => d.cop)), 1, lang),
          trend: fit ? ` ${t('copTrend', { slope: formatNum(fit.slope, 2, lang) })}.` : '',
        }),
  );
</script>

<Card
  title={t('copTitle')}
  subtitle={t('copSubtitle')}
  icon="chart"
  testid="pump-cop"
  span={12}
  help="pump.cop"
>
  {#snippet actions()}
    <Why title={t('copTitle')}><p>{t('copWhy')}</p></Why>
  {/snippet}
  {#if dots.length > 0}
    <div data-testid="cop-plot" data-dots={dots.length}>
      <Scatter
        title={t('copTitle')}
        {points}
        {marks}
        {line}
        lineLabel={fit ? t('copTrend', { slope: formatNum(fit.slope, 2, lang) }) : ''}
        xLabel={t('copAxisX')}
        yLabel={t('copAxisY')}
        xFromZero={false}
        height={260}
        {summary}
      />
    </div>
  {:else if failed}
    <p class="muted">{t('dayFailed')}</p>
  {:else if loading}
    <p class="muted">{t('copLoading')}</p>
  {:else}
    <p class="muted" data-testid="cop-none">{t('copNone')}</p>
  {/if}
</Card>
