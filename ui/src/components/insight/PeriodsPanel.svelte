<!--
  PeriodsPanel: Insights → Energy by month, year or heating season (August to July). Per view it
  shows bars of COP (the seasonal COP in the season view) and of the heat and electricity in kWh,
  the heating degree days next to their 30-year normal, a scatter of the day's heat against its
  degree days with a fitted line, in the season view the cumulative degree days and heat of this
  season against the last one, grid and solar figures where they are configured, and a table of
  every period. Degree days of days before ovenbird's first day come from the weather archive.
  Loads api/v1/insight/periods itself; an older service without it shows nothing.

  Props: missing (bindable, true once the endpoint turns out not to exist).
  A11y: the view switch is a pressed-button group; every chart has a text summary, an arrow-key
  read-out and a table (the scatter and the time charts a "Show as table" toggle); the period
  table is a real table.
-->
<script lang="ts">
  import Bars from '$components/charts/Bars.svelte';
  import Scatter, { type ScatterMark, type ScatterPoint } from '$components/charts/Scatter.svelte';
  import TimeChart, { type PanelSpec } from '$components/charts/TimeChart.svelte';
  import { SERIES } from '$components/charts/palette';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import Details from '$ui/Details.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import { formatNumber } from '$lib/core/format';
  import { settings, t } from '$lib/core/settings.svelte';
  import {
    PERIOD_VIEWS,
    chartPeriods,
    curvePoints,
    curveTime,
    figureBars,
    hasGrid,
    hddBars,
    heatFit,
    normalDelta,
    shortLabel,
    tableLabel,
    type PeriodBy,
  } from '$lib/house/periods';
  import { createPeriods } from '$lib/house/usePeriods.svelte';

  let { missing = $bindable(false) }: { missing?: boolean } = $props();

  const periods = createPeriods();
  let view = $state<PeriodBy>('month');
  $effect(() => periods.start(view));
  $effect(() => {
    missing = periods.state.phase === 'missing';
  });

  const lang = $derived(settings.language);
  const data = $derived(periods.state.data?.by === view ? periods.state.data : null);
  const rows = $derived(data?.periods ?? []);
  const shown = $derived(chartPeriods(rows, view));
  const shownHdd = $derived(chartPeriods(rows, view, (p) => p.hdd !== null));
  const withData = $derived(rows.some((p) => p.heat_kwh !== null || p.hdd !== null));
  const grid = $derived(hasGrid(rows));
  const options = $derived(
    PERIOD_VIEWS.map((value) => ({
      value,
      label: t(`periodsView_${value}`),
      testid: `periods-view-${value}`,
    })),
  );
  const num = (value: number | null, digits = 1) =>
    value === null ? '–' : formatNumber(value, digits, lang);
  const partial = $derived(t('periodsPartial'));
  const copTitle = $derived(view === 'season' ? t('periodsScop') : t('periodsCop'));
  const copItems = $derived(
    figureBars(
      shown,
      view,
      lang,
      (p) => p.cop,
      (p) => (p.partial ? partial : undefined),
    ),
  );
  const heatItems = $derived(
    figureBars(
      shown,
      view,
      lang,
      (p) => p.heat_kwh,
      (p) => (p.partial ? partial : undefined),
    ),
  );
  const electricItems = $derived(
    figureBars(
      shown,
      view,
      lang,
      (p) => p.electric_kwh,
      (p) => (p.partial ? partial : undefined),
    ),
  );
  const hddItems = $derived(
    hddBars(shownHdd, view, lang, t('periodsNormalWord'), {
      hdd: SERIES.outside,
      normal: SERIES.neutral,
    }),
  );
  const importItems = $derived(figureBars(shown, view, lang, (p) => p.grid_import_kwh));
  const exportItems = $derived(figureBars(shown, view, lang, (p) => p.grid_export_kwh));
  const pvItems = $derived(figureBars(shown, view, lang, (p) => p.pv_kwh));
  const solarShareItems = $derived(
    figureBars(shown, view, lang, (p) => (p.hp_pv_share === null ? null : p.hp_pv_share * 100)),
  );
  const selfItems = $derived(
    figureBars(shown, view, lang, (p) =>
      p.self_consumption_share === null ? null : p.self_consumption_share * 100,
    ),
  );
  const anySelf = $derived(rows.some((p) => p.self_consumption_share !== null));
  const estimated = $derived(rows.some((p) => p.grid_estimated));
  const anyShare = $derived(rows.some((p) => p.hp_pv_share !== null));
  const anyNormal = $derived(rows.some((p) => p.hdd_normal !== null));

  const points = $derived(data?.points ?? []);
  const currentSeason = $derived(data?.curves.at(-1)?.id ?? null);
  const marks = $derived<Record<string, ScatterMark>>({
    now: { label: t('periodsMarkNow'), color: SERIES.heat, shape: 'dot' },
    before: { label: t('periodsMarkBefore'), color: SERIES.neutral, shape: 'ring' },
  });
  const scatterPoints = $derived<ScatterPoint[]>(
    points.map((p) => ({
      x: p.hdd,
      y: p.heat_kwh,
      mark: p.season === currentSeason ? 'now' : 'before',
      label: `${p.date} · ${num(p.hdd)} ${t('periodsHddUnit')} · ${num(p.heat_kwh)} kWh`,
    })),
  );
  const fit = $derived(heatFit(points));
  const line = $derived.by(() => {
    if (!fit || points.length === 0) return null;
    const hi = Math.ceil(Math.max(...points.map((p) => p.hdd), 1));
    const at = (x: number) => Math.max(fit.intercept + fit.slope * x, 0);
    return { from: [0, at(0)] as [number, number], to: [hi, at(hi)] as [number, number] };
  });

  const curves = $derived(
    view === 'season' ? (data?.curves ?? []).filter((c) => c.has_heat || c.points.length > 0) : [],
  );
  const curvePanels = $derived<PanelSpec[]>(
    ([1, 2] as const).map((column) => ({
      id: column === 1 ? 'hdd' : 'heat',
      label: column === 1 ? t('periodsCumHdd') : t('periodsCumHeat'),
      unit: column === 1 ? t('periodsHddUnit') : 'kWh',
      zero: true,
      height: 130,
      lines: curves.map((curve, index) => ({
        id: `${column}-${curve.id}`,
        label: curve.label,
        color: index === curves.length - 1 ? SERIES.heat : SERIES.neutral,
        dash: index === curves.length - 1 ? undefined : '5 4',
        points: curvePoints(curve, column),
        digits: column === 1 ? 0 : 0,
      })),
    })),
  );
  const columns = $derived([
    { id: 'heat', label: t('insightHeat') },
    { id: 'electric', label: t('insightElectric') },
    { id: 'cop', label: view === 'season' ? t('periodsScop') : t('periodsCop') },
    { id: 'hdd', label: t('periodsHdd') },
    ...(anyNormal ? [{ id: 'normal', label: t('periodsNormal') }] : []),
    { id: 'perHdd', label: t('periodsPerHdd') },
    { id: 'starts', label: t('insightStarts') },
    { id: 'defrosts', label: t('insightDefrosts') },
    ...(grid
      ? [
          { id: 'import', label: t('periodsImport') },
          { id: 'export', label: t('periodsExport') },
          { id: 'pv', label: t('periodsPv') },
        ]
      : []),
    ...(anySelf ? [{ id: 'self', label: t('periodsSelfConsumption') }] : []),
  ]);
  const cell = (id: string, p: (typeof rows)[number]): string => {
    switch (id) {
      case 'heat':
        return num(p.heat_kwh, 0);
      case 'electric':
        return num(p.electric_kwh, 0);
      case 'cop':
        return num(p.cop, 2);
      case 'hdd':
        return num(p.hdd, 0);
      case 'normal':
        return num(p.hdd_normal, 0);
      case 'perHdd':
        return num(p.kwh_per_hdd, 2);
      case 'starts':
        return num(p.starts, 0);
      case 'defrosts':
        return num(p.defrosts, 0);
      case 'import':
        return num(p.grid_import_kwh, 0);
      case 'export':
        return num(p.grid_export_kwh, 0);
      case 'self':
        return num(p.self_consumption_share === null ? null : p.self_consumption_share * 100, 0);
      default:
        return num(p.pv_kwh, 0);
    }
  };
  const archiveDays = $derived(rows.reduce((sum, p) => sum + p.archive_days, 0));
  const latest = $derived(
    [...rows].reverse().find((p) => p.hdd !== null && p.hdd_normal !== null) ?? null,
  );
  const delta = $derived(latest ? normalDelta(latest) : null);
</script>

{#if periods.state.phase !== 'missing'}
  <Card
    title={t('periodsTitle')}
    subtitle={t('periodsSubtitle')}
    icon="chart"
    testid="periods"
    help="insights.periods"
  >
    {#snippet actions()}
      <Why title={t('periodsTitle')}><p>{t('periodsWhy')}</p></Why>
      <Segmented
        {options}
        value={view}
        onchange={(next) => (view = next)}
        label={t('periodsViewLabel')}
        testid="periods-view"
      />
    {/snippet}
    {#if periods.state.phase === 'failed'}
      <p class="muted" data-testid="periods-failed">{t('periodsFailed')}</p>
    {:else if data === null}
      <p class="muted">{t('insightLoading')}</p>
    {:else if !withData}
      <p class="muted" data-testid="periods-empty">{t('periodsEmpty')}</p>
    {:else}
      <div class="blocks" data-testid="periods-blocks" data-view={view} data-periods={rows.length}>
        <section class="block" data-testid="periods-cop">
          <h3 class="caption">{copTitle}</h3>
          <Bars title={copTitle} items={copItems} digits={2} color={SERIES.cop} />
        </section>
        <section class="block" data-testid="periods-heat">
          <h3 class="caption">{t('insightHeat')} (kWh)</h3>
          <Bars
            title={t('insightHeat')}
            items={heatItems}
            unit="kWh"
            digits={0}
            color={SERIES.heat}
          />
        </section>
        <section class="block" data-testid="periods-electric">
          <h3 class="caption">{t('insightElectric')} (kWh)</h3>
          <Bars
            title={t('insightElectric')}
            items={electricItems}
            unit="kWh"
            digits={0}
            color={SERIES.electric}
          />
        </section>
        <section class="block" data-testid="periods-hdd">
          <h3 class="caption">{t('periodsHddTitle')}</h3>
          <Bars
            title={t('periodsHddTitle')}
            items={hddItems}
            unit={t('periodsHddUnit')}
            digits={0}
            color={SERIES.outside}
          />
          {#if anyNormal}
            <ul class="legend caption muted" data-testid="periods-hdd-legend">
              <li>
                <span class="swatch" style:background={SERIES.outside}></span>{t('periodsHdd')}
              </li>
              <li>
                <span class="swatch" style:background={SERIES.neutral}></span>{t('periodsNormal')}
              </li>
            </ul>
          {:else}
            <p class="caption muted" data-testid="periods-no-normal">{t('periodsNoNormal')}</p>
          {/if}
          {#if delta !== null && latest}
            <p class="caption" data-testid="periods-delta">
              {t('periodsDelta', {
                period: shortLabel(latest, view, lang),
                percent: `${delta >= 0 ? '+' : ''}${formatNumber(delta, 0, lang)}`,
              })}
            </p>
          {/if}
        </section>
      </div>

      {#if points.length > 0}
        <section class="wide" data-testid="periods-scatter" data-points={points.length}>
          <h3 class="caption">{t('periodsScatterTitle')}</h3>
          <Scatter
            title={t('periodsScatterTitle')}
            points={scatterPoints}
            {marks}
            {line}
            lineLabel={fit ? t('periodsFit', { slope: num(fit.slope, 2) }) : ''}
            xLabel={t('periodsHddAxis')}
            yLabel={t('periodsHeatAxis')}
            height={240}
          />
        </section>
      {/if}

      {#if view === 'season' && curves.length > 0}
        <section class="wide" data-testid="periods-curves">
          <h3 class="caption">{t('periodsCurvesTitle')}</h3>
          <TimeChart
            from={curveTime(0)}
            to={curveTime(365)}
            title={t('periodsCurvesTitle')}
            panels={curvePanels}
            digits={0}
            unit=""
          />
        </section>
      {/if}

      {#if grid}
        <div class="blocks" data-testid="periods-grid">
          <section class="block" data-testid="periods-import">
            <h3 class="caption">{t('periodsImport')} (kWh)</h3>
            <Bars
              title={t('periodsImport')}
              items={importItems}
              unit="kWh"
              digits={0}
              color={SERIES.electric}
            />
          </section>
          <section class="block" data-testid="periods-export">
            <h3 class="caption">{t('periodsExport')} (kWh)</h3>
            <Bars
              title={t('periodsExport')}
              items={exportItems}
              unit="kWh"
              digits={0}
              color={SERIES.neutral}
            />
          </section>
          <section class="block" data-testid="periods-pv">
            <h3 class="caption">{t('periodsPv')} (kWh)</h3>
            <Bars
              title={t('periodsPv')}
              items={pvItems}
              unit="kWh"
              digits={0}
              color={SERIES.comfort}
            />
          </section>
          {#if anySelf}
            <section class="block" data-testid="periods-self-consumption">
              <h3 class="caption">{t('periodsSelfConsumption')}</h3>
              <Bars
                title={t('periodsSelfConsumption')}
                items={selfItems}
                unit="%"
                digits={0}
                color={SERIES.comfort}
              />
            </section>
          {/if}
          {#if anyShare}
            <section class="block" data-testid="periods-solar-share">
              <h3 class="caption">{t('periodsSolarShare')}</h3>
              <Bars
                title={t('periodsSolarShare')}
                items={solarShareItems}
                unit="%"
                digits={0}
                color={SERIES.comfort}
              />
            </section>
          {/if}
        </div>
        {#if estimated}
          <p class="caption muted" data-testid="periods-estimated">{t('periodsEstimated')}</p>
        {/if}
      {/if}

      {#if archiveDays > 0}
        <p class="caption muted" data-testid="periods-archive">
          {t('periodsArchiveNote', { days: archiveDays })}
        </p>
      {/if}

      <Details summary={t('periodsTable')} id="periods-table" icon="chart" testid="periods-table">
        <div class="table-wrap">
          <table data-testid="periods-table-body">
            <caption class="visually-hidden">{t('periodsTitle')}</caption>
            <thead>
              <tr>
                <th scope="col">{t('periodsPeriod')}</th>
                {#each columns as column (column.id)}
                  <th scope="col" class="num">{column.label}</th>
                {/each}
              </tr>
            </thead>
            <tbody>
              {#each [...rows].reverse() as period (period.id)}
                <tr data-period={period.id}>
                  <th scope="row"
                    >{tableLabel(period, view, lang)}{period.partial ? ` (${partial})` : ''}</th
                  >
                  {#each columns as column (column.id)}
                    <td class="num">{cell(column.id, period)}</td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <p class="caption muted">
          {t('periodsBase', { base: num(data.hdd_base_c, 1) })}{data.hdd_weighted
            ? ` · ${t('periodsWeighted')}`
            : ''}
        </p>
      </Details>
    {/if}
  </Card>
{/if}

<style>
  .blocks {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
    gap: var(--space-4);
    margin-bottom: var(--space-4);
  }
  .block,
  .wide {
    min-width: 0;
  }
  .wide {
    margin-bottom: var(--space-4);
  }
  h3 {
    margin: 0 0 var(--space-1);
    font-weight: var(--fw-medium);
    color: var(--muted);
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    margin: var(--space-1) 0 0;
    padding: 0;
    list-style: none;
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
  }
  .swatch {
    display: inline-block;
    width: 0.75rem;
    height: 0.75rem;
    border-radius: var(--radius-xs);
  }
  .table-wrap {
    max-height: 22rem;
    overflow: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--fs-sm);
  }
  th,
  td {
    padding: var(--space-1) var(--space-2);
    text-align: left;
    font-weight: var(--fw-regular);
    white-space: nowrap;
  }
  thead th {
    position: sticky;
    top: 0;
    background: var(--surface);
    font-weight: var(--fw-medium);
  }
  .num {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
</style>
