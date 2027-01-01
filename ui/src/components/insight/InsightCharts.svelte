<!--
  InsightCharts: the daily figures of the last 7 or 30 local days as bars: electricity and heat
  delivered, COP, compressor starts, running time, defrosts and degree-hours below the comfort
  band. Today is a lighter bar (still running). A day without data is a gap; a day with less than
  80 % coverage says so in its read-out.

  Props: help (the help target of the card); missing (bindable, true once the endpoint turns
  out not to exist); store (a daily-insight store from createInsight(30) the parent already
  started, to share one load; without it the card loads its own); span (7 or 30 days, set by the parent, which then owns the switch; without
  it the card has its own 7/30 switch); only (ids of the charts to show, default all of them:
  electric, heat, dhw, cop, starts, run, defrosts, comfort); primary (the ids kept on a phone
  before "Show all"); title and testid (of the card). Loads api/v1/insight/daily itself. Renders nothing when the endpoint does
  not exist (older backend); a failed load shows one muted line.
  A11y: each chart is a Bars with a text summary and arrow-key read-out; the 7/30 switch is a
  pressed-button group.
-->
<script lang="ts">
  import { untrack } from 'svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Button from '$ui/Button.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import {
    barItems,
    INSIGHT_SPANS,
    lastDays,
    partialIndex,
    runHours,
    totals,
    type InsightDay,
    type InsightSpan,
  } from '$lib/house/insight';
  import Bars from '$components/charts/Bars.svelte';
  import { SERIES, STATUS } from '$components/charts/palette';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import { createInsight } from '$lib/house/useInsight.svelte';

  interface Props {
    help?: string;
    missing?: boolean;
    store?: ReturnType<typeof createInsight>;
    span?: InsightSpan;
    only?: string[];
    primary?: string[];
    title?: string;
    testid?: string;
  }

  let {
    help,
    missing = $bindable(false),
    store,
    span: fixedSpan,
    only,
    primary = ['electric', 'cop'],
    title,
    testid = 'insight-card',
  }: Props = $props();

  const insight = untrack(() => store) ?? createInsight(30);
  $effect(() => (store ? undefined : insight.start()));
  $effect(() => {
    missing = insight.state.phase === 'missing';
  });

  let ownSpan = $state<InsightSpan>(7);
  const span = $derived(fixedSpan ?? ownSpan);
  const pre = $derived(testid === 'insight-card' ? 'insight' : testid);
  const spanOptions = $derived(
    INSIGHT_SPANS.map((option) => ({
      value: option,
      label: t(option === 7 ? 'insightSpan7' : 'insightSpan30'),
      testid: `insight-span-${option}`,
    })),
  );
  let showAll = $state(false);
  const lang = $derived(settings.language);
  const days = $derived(lastDays(insight.state.data?.days ?? [], span));
  const sums = $derived(totals(days));
  const today = $derived(partialIndex(days));
  const notes = $derived({
    partial: t('insightPartial'),
    coverage: (percent: number) => t('insightCoverage', { percent }),
  });

  interface Block {
    id: string;
    title: string;
    unit: string;
    digits: number;
    color: string;
    why?: string;
    pick: (day: InsightDay) => number | null;
  }

  const allBlocks: Block[] = $derived([
    {
      id: 'electric',
      title: t('insightElectric'),
      unit: 'kWh',
      digits: 1,
      color: SERIES.electric,
      pick: (d) => d.electric_kwh,
    },
    {
      id: 'heat',
      title: t('insightHeat'),
      unit: 'kWh',
      digits: 1,
      color: SERIES.heat,
      pick: (d) => d.heat_kwh,
    },
    {
      id: 'dhw',
      title: t('insightHotWater'),
      unit: 'kWh',
      digits: 1,
      color: SERIES.dhw,
      why: t('insightHotWaterWhy'),
      pick: (d) => d.dhw_electric_kwh,
    },
    {
      id: 'cop',
      title: t('insightCop'),
      unit: '',
      digits: 1,
      color: SERIES.outlet,
      why: t('insightCopWhy'),
      pick: (d) => d.cop,
    },
    {
      id: 'starts',
      title: t('insightStarts'),
      unit: '',
      digits: 0,
      color: SERIES.compressor,
      why: t('insightStartsWhy'),
      pick: (d) => d.compressor_starts,
    },
    {
      id: 'run',
      title: t('insightRun'),
      unit: t('insightRunUnit'),
      digits: 1,
      color: SERIES.neutral,
      pick: runHours,
    },
    {
      id: 'defrosts',
      title: t('insightDefrosts'),
      unit: '',
      digits: 0,
      color: SERIES.defrost,
      pick: (d) => d.defrosts,
    },
    {
      id: 'comfort',
      title: t('insightComfort'),
      unit: t('insightComfortUnit'),
      digits: 1,
      color: STATUS.warn,
      why: t('insightComfortWhy'),
      pick: (d) => d.below_comfort_kh,
    },
  ]);
  const blocks = $derived(
    allBlocks.filter(
      (block) =>
        (!only || only.includes(block.id)) &&
        (block.id !== 'dhw' || days.some((day) => day.dhw_electric_kwh !== null)),
    ),
  );
</script>

{#if insight.state.phase !== 'missing'}
  <Card title={title ?? t('insightTitle')} icon="chart" {testid} {help}>
    {#snippet actions()}
      <Why title={title ?? t('insightTitle')}><p>{t('insightWhy')}</p></Why>
      {#if fixedSpan === undefined}
        <Segmented
          options={spanOptions}
          value={span}
          onchange={(next) => (ownSpan = next)}
          label={t('insightSpanLabel')}
        />
      {/if}
    {/snippet}
    {#if insight.state.phase === 'loading'}
      <p class="muted">{t('insightLoading')}</p>
    {:else if insight.state.phase === 'failed'}
      <p class="muted" data-testid="{pre}-failed">{t('insightFailed')}</p>
    {:else if days.length === 0}
      <p class="muted">{t('insightEmpty')}</p>
    {:else}
      <div class="fit" class:all={showAll}>
        <div class="blocks" data-testid="{pre}-blocks" data-days={days.length}>
          {#each blocks as block (block.id)}
            <section
              class="block"
              class:extra={!primary.includes(block.id)}
              data-testid="{pre}-{block.id}"
            >
              <h3>
                {block.title}{#if block.unit}<span class="unit"> {block.unit}</span>{/if}
                {#if block.why}<Why title={block.title}><p>{block.why}</p></Why>{/if}
              </h3>
              <Bars
                title={`${block.title} (${t(span === 7 ? 'insightSpan7' : 'insightSpan30')})`}
                items={barItems(days, block.pick, {
                  color: block.color,
                  language: lang,
                  notes,
                })}
                unit={block.unit}
                digits={block.digits}
                height={span === 7 ? 92 : 80}
                highlight={span === 7 ? today : null}
                min={0}
              />
            </section>
          {/each}
        </div>
        {#if blocks.length > primary.length}
          <Button
            class="insight-more"
            aria-expanded={showAll}
            data-testid="{pre}-show-all"
            onclick={() => (showAll = !showAll)}
          >
            {showAll
              ? t('insightShowFewer')
              : t('insightShowAll', { n: blocks.length - primary.length })}
          </Button>
        {/if}
      </div>
      <p class="muted caption foot" data-testid="{pre}-note">
        {t('insightGapNote')}
        {#if sums.lowCoverageDays > 0}{t('insightGapCoverage', { days: sums.lowCoverageDays })}{/if}
      </p>
    {/if}
  </Card>
{/if}

<style>
  .fit {
    container: insight / inline-size;
  }
  .blocks {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));
    gap: var(--space-3) var(--space-5);
  }
  :global(.insight-more) {
    display: none;
  }
  @container insight (max-width: 36rem) {
    .fit:not(.all) .extra {
      display: none;
    }
    :global(.insight-more) {
      display: inline-flex;
      margin-top: var(--space-3);
      min-height: var(--tap);
    }
  }
  .block {
    min-width: 0;
  }
  h3 {
    min-height: 2rem;
    margin: 0 0 var(--space-1);
    font-size: var(--fs-heading-sub);
    font-weight: var(--fw-semibold);
    display: flex;
    align-items: center;
    gap: var(--space-1);
  }
  .unit {
    font-weight: var(--fw-regular);
  }
  .foot {
    margin: var(--space-3) 0 0;
  }
</style>
