<!--
  EnergyToday: the electricity used today against yesterday at the same time of day, with the last
  seven days as mini bars and a link to Insights → Energy. Today's figure says "Incomplete data"
  when the day is not covered well; the comparison is left out until yesterday is known.

  Props: electricKwh (today | null), heatKwh (today | null), incomplete (coverage too low),
  yesterdayKwh (up to this time yesterday | null), days (the last 7 InsightDay), zone (service time
  zone when it differs from the browser's: "today" counts from its midnight, said under the card).
  A11y: the bars carry their own text summary and arrow-key read-out.
-->
<script lang="ts">
  import Bars from '$components/charts/Bars.svelte';
  import { SERIES } from '$components/charts/palette';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import StatChip from '$ui/StatChip.svelte';
  import { formatNumber } from '$lib/core/format';
  import { minus } from '$lib/core/minus';
  import { settings, t } from '$lib/core/settings.svelte';
  import { compareKwh } from '$lib/home/energy';
  import { barItems, lastDays, partialIndex, type InsightDay } from '$lib/house/insight';

  interface Props {
    electricKwh: number | null;
    heatKwh: number | null;
    incomplete: boolean;
    yesterdayKwh: number | null;
    days: InsightDay[];
    zone?: string | null;
  }

  let { electricKwh, heatKwh, incomplete, yesterdayKwh, days, zone = null }: Props = $props();

  const locale = $derived(settings.language);
  const num = (value: number, digits = 1) => minus(formatNumber(value, digits, locale));
  const week = $derived(lastDays(days, 7));
  const trend = $derived(incomplete ? null : compareKwh(electricKwh, yesterdayKwh));
  const caption = $derived(
    electricKwh === null
      ? ''
      : incomplete
        ? t('tileIncomplete')
        : heatKwh === null
          ? ''
          : t('tileEnergyHeat', { kwh: num(heatKwh) }),
  );
  const yesterdayTitle = $derived(
    yesterdayKwh === null ? undefined : t('tileEnergyYesterdayTitle', { kwh: num(yesterdayKwh) }),
  );
  const notes = $derived({
    partial: t('insightPartial'),
    coverage: (percent: number) => t('insightCoverage', { percent }),
  });
</script>

<Card
  title={t('tileEnergy')}
  icon="bolt"
  href="#/insights"
  linkLabel={t('energyTodayMore')}
  testid="home-energy"
  help="home.energy"
>
  {#snippet actions()}
    <Why title={t('tileEnergy')}><p>{t('homeEnergyWhy')}</p></Why>
  {/snippet}
  <div class="body">
    <StatChip
      plain
      label={t('energyRange_today')}
      value={electricKwh !== null ? num(electricKwh) : '–'}
      unit="kWh"
      {caption}
      title={yesterdayTitle}
      {trend}
      trendLabel={yesterdayTitle}
      stale={incomplete}
      testid="tile-energy"
    >
      {#if yesterdayKwh !== null}
        <span class="yday" data-testid="tile-energy-yesterday"
          >{t('tileEnergyYesterday', { kwh: num(yesterdayKwh) })}</span
        >
      {/if}
    </StatChip>
    {#if week.length > 0}
      <div class="bars" data-testid="home-energy-week">
        <Bars
          title={`${t('insightElectric')} (${t('insightWeekDays', { n: week.length })})`}
          items={barItems(week, (d) => d.electric_kwh, {
            color: SERIES.electric,
            language: locale,
            notes,
          })}
          unit="kWh"
          height={72}
          highlight={partialIndex(week)}
          min={0}
        />
      </div>
    {/if}
  </div>
  {#if zone}<p class="caption zone" data-testid="tiles-zone">{t('tileZone', { zone })}</p>{/if}
</Card>

<style>
  .body {
    container: energy / inline-size;
    display: grid;
    grid-template-columns: minmax(10rem, 1fr) minmax(0, 1.6fr);
    gap: var(--space-4);
    align-items: center;
  }
  .yday {
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .zone {
    margin: var(--space-2) 0 0;
    color: var(--muted);
  }
  @media (--narrow) {
    .body {
      grid-template-columns: minmax(0, 1fr);
    }
    .yday {
      display: none;
    }
  }
</style>
