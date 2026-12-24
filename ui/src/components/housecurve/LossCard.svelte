<!--
  LossCard: the heat the house loses over the outside temperature, from the daily balances the
  house curve learned from. A line with its band, one point per day (who controlled the pump:
  ovenbird, Shadow, another controller; days left out are grey crosses with their reason) and
  today's point. A note says why these H and G differ from the House page (they count the sun).

  Props: data (HouseCurveInsight).
-->
<script lang="ts">
  import XYChart, { type XYMark, type XYPoint } from '$components/charts/XYChart.svelte';
  import { SERIES } from '$components/charts/palette';
  import { formatNum } from '$lib/core/chartSummary';
  import { buildHash } from '$lib/core/router.svelte';
  import { settings, t, tc } from '$lib/core/settings.svelte';
  import {
    bandOf,
    curveSegments,
    numOr,
    pairs,
    shownParams,
    wattsPerDegree,
  } from '$lib/housecurve/housecurve';
  import type { HouseCurveInsight } from '$lib/housecurve/types';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';

  let { data }: { data: HouseCurveInsight } = $props();

  const lang = $derived(settings.language);
  const params = $derived(shownParams(data));
  const loss = $derived(data.loss);
  const range = $derived(bandOf(data.curves.measured_range));
  const marks = $derived<Record<string, XYMark>>({
    ovenbird: { label: t('hcMarkOvenbird'), color: SERIES.heat, shape: 'dot' },
    shadow: { label: t('hcMarkShadow'), color: SERIES.heat, shape: 'ring' },
    other: { label: t('hcMarkOther'), color: SERIES.outside, shape: 'dot' },
    excluded: { label: t('hcMarkExcluded'), color: SERIES.neutral, shape: 'cross', faded: true },
  });
  const points = $derived<XYPoint[]>(
    loss.points
      .flatMap((day) =>
        day.outside_c === null || day.heat_w === null
          ? []
          : [{ ...day, outside_c: day.outside_c, heat_w: day.heat_w }],
      )
      .map((day) => ({
        x: day.outside_c,
        y: day.heat_w,
        mark: day.excluded ? 'excluded' : day.source,
        label: day.excluded
          ? t('hcLossPointExcluded', {
              date: day.date,
              watts: formatNum(day.heat_w, 0, lang),
              reason: tc('hcExcluded_', day.excluded),
            })
          : t('hcLossPoint', {
              date: day.date,
              outside: formatNum(day.outside_c, 1, lang),
              watts: formatNum(day.heat_w, 0, lang),
              source: tc('hcSource_', day.source),
            }),
      })),
  );
  const line = $derived(loss.line);
  const lines = $derived(
    line
      ? [
          {
            id: 'loss',
            label: t('hcLossLine'),
            color: SERIES.heat,
            segments: curveSegments(line.outside_c, line.loss_w, range).map((s) => ({
              points: s.points,
              dashed: s.extrapolated,
            })),
          },
        ]
      : [],
  );
  const bands = $derived(
    line
      ? [
          {
            id: 'loss-band',
            label: t('hcLossBand'),
            color: SERIES.heat,
            upper: pairs(line.outside_c, line.high_w),
            lower: pairs(line.outside_c, line.low_w),
          },
        ]
      : [],
  );
  const today = $derived(loss.today);
  const marker = $derived(
    today && today.outside_c !== null && today.loss_w !== null
      ? { x: today.outside_c, y: today.loss_w, label: t('hcToday') }
      : null,
  );
  const rules = $derived(
    range
      ? [
          { x: range[0], label: t('hcMeasuredEdge') },
          { x: range[1], label: t('hcMeasuredEdge') },
        ]
      : [],
  );
  const perDegree = $derived(wattsPerDegree(params));
  const bandH = $derived(bandOf(params?.bands.h));
</script>

<Card
  title={t('hcLossTitle')}
  subtitle={t('hcLossLead')}
  icon="home"
  testid="hc-loss"
  help="insights/house-curve.loss"
  span={12}
>
  {#snippet actions()}
    <Why title={t('hcLossTitle')}><p>{t('hcLossWhy')}</p></Why>
  {/snippet}
  {#if perDegree !== null && params}
    <p class="big" data-testid="hc-loss-per-degree">
      {t('hcLossPerDegree', { h: formatNum(perDegree, 0, lang) })}
      {#if bandH}
        <span class="muted">({numOr(bandH[0], 0, lang)} – {numOr(bandH[1], 0, lang)})</span>
      {/if}
    </p>
  {/if}
  <XYChart
    title={t('hcLossTitle')}
    xLabel={t('hcXOutside')}
    yLabel={t('hcYLoss')}
    {lines}
    {bands}
    {points}
    {marks}
    {rules}
    {marker}
    digits={0}
    testid="hc-loss-chart"
  />
  <p class="note muted" data-testid="hc-loss-note">
    {t('hcLossNote')}
    <a href={buildHash('insights', ['house'])}>{t('hcLossNoteLink')}</a>
  </p>
</Card>

<style>
  .big {
    margin: 0 0 var(--space-2);
    font-size: var(--fs-emph);
    font-weight: var(--fw-semibold);
  }
  .big .muted {
    font-size: var(--fs-md);
    font-weight: var(--fw-regular);
  }
  .note {
    margin: var(--space-2) 0 0;
    max-width: 48rem;
  }
</style>
