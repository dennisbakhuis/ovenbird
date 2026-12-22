<!--
  HeishaMonCard: the health of the HeishaMon board on Status, from `system/heishamon`, refreshed
  every minute. Firmware and board, uptime, network (a wired board says "wired", never a weak
  signal), supply voltage, free memory and heap, MQTT reconnects, the failed pump reads of the last
  hour per kind (counter differences, started again after a board restart), the offline notices of
  today and the last 30 days, and the lifetime counters of the heat pump (starts, defrosts, run
  hours, highest frequency). A Details block loads the 30-day graphs from the `heishamon/*`
  history; in expert view the board's own options (`system/heishamon/settings`, admin) are listed.

  Props: live (the live store; its config version refreshes the card after a settings change).
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Details from '$ui/Details.svelte';
  import EmptyState from '$ui/EmptyState.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import TimeChart from '$components/charts/TimeChart.svelte';
  import type { PanelSpec } from '$components/charts/types';
  import { SERIES } from '$components/charts/palette';
  import { fetchHistory, isForbidden } from '$lib/core/api';
  import { role } from '$lib/core/role.svelte';
  import { formatDay, formatDuration, formatNumber } from '$lib/core/format';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { poll } from '$lib/core/poll.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { settings, t, tc } from '$lib/core/settings.svelte';
  import {
    BOARD_SIGNALS,
    OPTION_ORDER,
    READ_KINDS,
    boardSeries,
    fetchBoardSettings,
    fetchHeishamon,
    offlineTotals,
    readsTone,
    type BoardSeries,
    type BoardSettings,
    type SystemHeishamon,
  } from '$lib/system/board';

  let { live }: { live: LiveStore } = $props();

  const REFRESH_MS = 60_000;
  const DAYS = 30;
  const DAY_MS = 86_400_000;

  let data = $state<SystemHeishamon | null | undefined>(undefined);
  let failed = $state(false);
  let options = $state<BoardSettings | null | undefined>(undefined);
  let optionsState = $state<'idle' | 'forbidden' | 'failed'>('idle');
  let detailsOpen = $state(false);
  let series = $state<BoardSeries | null>(null);
  let graphState = $state<'idle' | 'loading' | 'failed'>('idle');

  $effect(() => {
    void live.configVersion;
    return poll(
      async (signal) => {
        try {
          data = await fetchHeishamon(signal);
          failed = false;
        } catch {
          if (!signal.aborted) failed = true;
        }
      },
      { intervalMs: REFRESH_MS },
    );
  });

  $effect(() => {
    if (!settings.expert || !detailsOpen) return;
    void live.configVersion;
    if (role.admin === false) {
      options = undefined;
      optionsState = 'forbidden';
      return;
    }
    return poll(
      async (signal) => {
        try {
          options = await fetchBoardSettings(signal);
          optionsState = 'idle';
        } catch (error) {
          if (signal.aborted) return;
          options = undefined;
          optionsState = isForbidden(error) ? 'forbidden' : 'failed';
        }
      },
      { intervalMs: REFRESH_MS * 5 },
    );
  });

  $effect(() => {
    if (!detailsOpen) return;
    void live.configVersion;
    const controller = new AbortController();
    graphState = 'loading';
    const to = new Date(Math.round(live.clock / 60_000) * 60_000);
    fetchHistory([...BOARD_SIGNALS], controller.signal, {
      from: new Date(to.getTime() - DAYS * DAY_MS),
      to,
      step: 3600,
    })
      .then((history) => {
        series = boardSeries(history);
        graphState = 'idle';
      })
      .catch(() => {
        if (!controller.signal.aborted) graphState = 'failed';
      });
    return () => controller.abort();
  });

  const lang = $derived(settings.language);
  const board = $derived(data?.board ?? null);
  const life = $derived(data?.lifetime ?? null);
  const offline = $derived(offlineTotals(board?.lwt_offline_days ?? []));
  const limit = $derived(board?.limits.read_error_pct_max ?? 5);
  const tone = $derived(readsTone(board?.reads ?? null, limit));
  const pct = (value: number) => formatNumber(value, value < 10 ? 2 : 1, lang);

  const panels = $derived.by((): PanelSpec[] => {
    if (!series) return [];
    const list: PanelSpec[] = [
      {
        id: 'errors',
        label: t('boardPanelErrors'),
        unit: '%',
        height: 90,
        digits: 1,
        zero: true,
        rules: [{ value: limit, label: t('boardSeriesLimit'), color: SERIES.hold, dash: '4 3' }],
        lines: [
          {
            id: 'errors',
            label: t('boardSeriesErrors'),
            color: SERIES.defrost,
            points: series.errorPct,
          },
        ],
      },
      {
        id: 'reconnects',
        label: t('boardPanelReconnects'),
        unit: '',
        height: 70,
        digits: 0,
        zero: true,
        lines: [
          {
            id: 'reconnects',
            label: t('boardSeriesReconnects'),
            color: SERIES.outlet,
            points: series.reconnects,
            step: true,
          },
        ],
      },
      {
        id: 'heap',
        label: t('boardPanelHeap'),
        unit: 'B',
        height: 80,
        digits: 0,
        lines: [
          {
            id: 'heap',
            label: t('boardSeriesHeap'),
            color: SERIES.room,
            points: series.heap,
          },
        ],
      },
    ];
    if (series.wifi.length > 0)
      list.push({
        id: 'wifi',
        label: t('boardPanelWifi'),
        unit: '%',
        height: 70,
        digits: 0,
        lines: [
          { id: 'wifi', label: t('boardSeriesWifi'), color: SERIES.outside, points: series.wifi },
        ],
      });
    return list;
  });
  const graphFrom = $derived(Math.round(live.clock / 60_000) * 60_000 - DAYS * DAY_MS);
  const graphTo = $derived(Math.round(live.clock / 60_000) * 60_000);
  const markers = $derived(
    (series?.restarts ?? []).map((at) => ({ t: at, label: t('boardRestartMarker') })),
  );
  const graphsEmpty = $derived(
    series !== null && series.heap.length === 0 && series.errorPct.length === 0,
  );
  const optionRows = $derived(
    options
      ? OPTION_ORDER.filter((name) => name in options!.options).map((name) => ({
          name,
          on: options!.options[name] === true,
        }))
      : [],
  );
</script>

<Card title={t('boardTitle')} icon="cpu" testid="heishamon-card" help="status.board">
  {#if data === undefined}
    <p class="muted">{failed ? t('boardLoadFailed') : t('loading')}</p>
  {:else if data === null || board === null}
    <p class="muted" data-testid="heishamon-missing">{t('boardNotOffered')}</p>
  {:else if !board.known}
    <p class="muted" data-testid="heishamon-waiting">{t('boardWaiting')}</p>
  {:else}
    <p data-testid="heishamon-summary">
      {board.firmware ?? '–'} · {board.board ?? '–'} ·
      <span data-testid="heishamon-network"
        >{board.wired
          ? t('boardWired')
          : board.wifi_pct === null
            ? '–'
            : t('boardWifi', { pct: board.wifi_pct })}</span
      >
      · {formatDuration(board.uptime_s, lang)}
    </p>
    {#if board.reads === null}
      <p class="muted" data-testid="heishamon-reads-none">{t('boardReadsNone')}</p>
    {:else}
      <p data-testid="heishamon-reads" data-tone={tone}>
        <Pill tone={tone === 'warn' ? 'warn' : 'good'}>
          {t('boardReadsTotal', {
            pct: pct(board.reads.error_pct),
            reads: formatNumber(board.reads.reads, 0, lang),
          })}
        </Pill>
        <span class="caption muted">{t('boardReadsLimit', { limit })}</span>
      </p>
    {/if}
  {/if}

  {#if data && board}
    <Details
      summary={t('boardDetails')}
      id="status-board"
      testid="heishamon-details"
      bind:open={detailsOpen}
    >
      {#if board.known}
        <dl class="facts" data-testid="heishamon-facts">
          <dt>{t('boardVoltage')}</dt>
          <dd>{board.voltage_v === null ? '–' : `${formatNumber(board.voltage_v, 2, lang)} V`}</dd>
          <dt>{t('boardMemory')}</dt>
          <dd>
            {board.free_memory_pct === null
              ? '–'
              : `${formatNumber(board.free_memory_pct, 0, lang)} %`}
          </dd>
          <dt>{t('boardHeap')}</dt>
          <dd>
            {board.free_heap_bytes === null
              ? '–'
              : t('boardHeapValue', { kb: formatNumber(board.free_heap_bytes / 1000, 1, lang) })}
          </dd>
          <dt>{t('boardReconnects')}</dt>
          <dd>
            {board.mqtt_reconnects === null
              ? '–'
              : t('boardReconnectsValue', {
                  total: board.mqtt_reconnects,
                  hour: board.reconnects_hour ?? '–',
                })}
          </dd>
          <dt>{t('boardLwtTitle')}</dt>
          <dd data-testid="heishamon-lwt">
            {t('boardLwtLine', { today: offline.today, total: offline.total })}
          </dd>
        </dl>
        <p class="caption muted">{t('boardLwtHelp')}</p>
        {#if board.restarts_seen > 0}
          <p class="caption muted">{t('boardRestartsSeen', { n: board.restarts_seen })}</p>
        {/if}
        {#if board.reads !== null}
          <h3>{t('boardReadsTitle')}</h3>
          <ul class="kinds" data-testid="heishamon-kinds">
            {#each READ_KINDS as kind (kind)}
              {@const value = board.reads.kinds[kind]}
              {#if value !== undefined}
                <li data-kind={kind}>
                  <span>{tc('boardKind_', kind)}</span>
                  <span class="num">{pct(value)} %</span>
                </li>
              {/if}
            {/each}
          </ul>
        {/if}
      {/if}

      {#if life}
        <h3>{t('boardLifeTitle')}</h3>
        {#if life.days === 0}
          <p class="muted" data-testid="heishamon-life-none">{t('boardLifeNone')}</p>
        {:else}
          <dl class="facts" data-testid="heishamon-life">
            <dt>{t('boardLifeStarts')}</dt>
            <dd>{formatNumber(life.starts, 0, lang)}</dd>
            <dt>{t('boardLifeDefrosts')}</dt>
            <dd>{formatNumber(life.defrosts, 0, lang)}</dd>
            <dt>{t('boardLifeRun')}</dt>
            <dd>{t('boardLifeRunValue', { hours: formatNumber(life.run_hours, 0, lang) })}</dd>
            <dt>{t('boardLifeMaxHz')}</dt>
            <dd>
              {life.max_compressor_hz === null
                ? '–'
                : t('boardLifeMaxHzValue', {
                    hz: formatNumber(life.max_compressor_hz, 0, lang),
                    day: life.max_compressor_hz_day
                      ? formatDay(life.max_compressor_hz_day, lang)
                      : '–',
                  })}
            </dd>
          </dl>
          <p class="caption muted">
            {t('boardLifeSince', {
              days: life.days,
              first: life.first_day ? formatDay(life.first_day, lang) : '–',
            })}
          </p>
        {/if}
      {/if}

      <h3>{t('boardGraphs')}</h3>
      <div data-testid="heishamon-graphs">
        {#if graphState === 'failed'}
          <p class="muted">{t('boardGraphsFailed')}</p>
        {:else if graphsEmpty}
          <EmptyState art="noData" size="small" text={t('boardGraphsEmpty')} />
        {:else if series}
          <TimeChart
            from={graphFrom}
            to={graphTo}
            {panels}
            {markers}
            title={t('boardChartTitle')}
          />
        {:else}
          <p class="muted">{t('loading')}</p>
        {/if}
      </div>

      {#if settings.expert}
        <h3>{t('boardOptionsTitle')}</h3>
        <div data-testid="heishamon-options">
          {#if optionsState === 'forbidden'}
            <p class="muted">{t('boardOptionsForbidden')}</p>
          {:else if optionsState === 'failed'}
            <p class="muted">{t('boardOptionsFailed')}</p>
          {:else if options === undefined}
            <p class="muted">{t('loading')}</p>
          {:else if options === null || !options.configured}
            <p class="muted">
              <a href={buildHash('settings', ['connections'])}>{t('boardOptionsNotSet')}</a>
            </p>
          {:else if !options.ok}
            <InlineMessage tone="warn" testid="heishamon-options-error">
              {tc('boardOptionsErr_', options.error ?? 'unreachable')}
            </InlineMessage>
          {:else}
            {#if options.options['listenonly']}
              <InlineMessage tone="warn" testid="heishamon-listenonly"
                >{t('boardListenOnlyWarn')}</InlineMessage
              >
            {/if}
            <ul class="kinds">
              {#each optionRows as row (row.name)}
                <li data-option={row.name}>
                  <span>{tc('boardOpt_', row.name)}</span>
                  <span>{row.on ? t('on') : t('off')}</span>
                </li>
              {/each}
            </ul>
            <p class="caption muted">{t('boardOptionsFrom', { host: options.host ?? '' })}</p>
          {/if}
        </div>
      {/if}
    </Details>
  {/if}
</Card>

<style>
  p {
    margin: 0 0 var(--space-2);
  }
  h3 {
    margin: var(--space-3) 0 var(--space-1);
    font-size: var(--fs-heading-sub);
  }
  .facts {
    display: grid;
    grid-template-columns: minmax(7rem, max-content) minmax(0, 1fr);
    gap: var(--space-1) var(--space-3);
    margin: 0 0 var(--space-2);
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .kinds {
    list-style: none;
    margin: 0 0 var(--space-2);
    padding: 0;
    display: grid;
    gap: var(--space-1);
  }
  .kinds li {
    display: flex;
    justify-content: space-between;
    gap: var(--space-3);
  }
  .num {
    font-variant-numeric: tabular-nums;
  }
  @container main (max-width: 30rem) {
    .facts {
      grid-template-columns: minmax(0, 1fr);
      gap: 0;
    }
    dd {
      margin-bottom: var(--space-2);
    }
  }
</style>
