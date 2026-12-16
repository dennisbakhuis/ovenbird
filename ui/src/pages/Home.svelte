<script lang="ts">
  import { poll } from '$lib/core/poll.svelte';
  import { fetchHistory, fetchSeries, fetchWeather } from '$lib/core/api';
  import ComfortSheet from '$components/home/ComfortSheet.svelte';
  import { createInsight } from '$lib/house/useInsight.svelte';
  import PumpCard from '$components/home/PumpCard.svelte';
  import EnergyToday from '$components/home/EnergyToday.svelte';
  import ForecastRibbon from '$components/home/ForecastRibbon.svelte';
  import HomeHero from '$components/home/HomeHero.svelte';
  import QuickActions from '$components/home/QuickActions.svelte';
  import TodayChart from '$components/home/TodayChart.svelte';
  import {
    buildLanes,
    lastRunOf,
    COMFORT_HALF_BAND_K,
    DAY_SIGNALS,
    foreignZone,
    insightToday,
    RANGE_MS,
    seriesPoints,
    serviceMidnight,
    SIGNAL,
    yesterdaySoFar,
    todayStats,
    withDaily,
    type RangeKey,
  } from '$components/home/model';
  import type { Point } from '$lib/core/chart';
  import { trendPerHour } from '$lib/core/chartSummary';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { liveFact } from '$lib/core/controlText';
  import { formatNumber } from '$lib/core/format';
  import { hotWater } from '$lib/core/hotWater.svelte';
  import { minus } from '$lib/core/minus';
  import { tonightHeating, tonightOf, verdictOf } from '$lib/home/verdict';
  import { getSignal, roomTrust, roomView } from '$lib/core/derive';
  import { asWindows } from '$lib/core/fieldFormat';
  import { effectiveAge, formatClock } from '$lib/core/format';
  import { modeView } from '$lib/core/mode';
  import { buildSpans } from '$lib/home/spans';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { startOfLocalDay } from '$lib/home/energy';
  import { pumpStateOf } from '$lib/pump/pumpState';
  import { notifyHealth } from '$lib/notify/notifyHealth.svelte';
  import { hasNotifyAlarm } from '$lib/notify/notify';
  import { settings, t } from '$lib/core/settings.svelte';
  import type { ForecastPoint, History } from '$lib/core/types';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  const room = $derived(roomView(live.snapshot, ctl.control, ctl.decision));
  const roomStatus = $derived(ctl.control?.room ?? null);
  const trust = $derived(roomTrust(ctl.control, ctl.decision));
  const roomFresh = $derived(room.fresh && live.snapshot?.heishamon.alive !== false);
  const changedAgoS = $derived(
    roomStatus?.held_s != null
      ? roomStatus.held_s
      : room.age !== null
        ? effectiveAge(room.age, live.receivedAt, live.now)
        : null,
  );
  const pump = $derived(pumpStateOf(live.snapshot));
  const fact = $derived(liveFact(ctl, live.snapshot));
  const signalValue = (id: string): number | null => {
    const value = getSignal(live.snapshot, id)?.value;
    return typeof value === 'number' ? value : null;
  };

  const ready = $derived(live.snapshot !== null);
  const stoveActive = $derived(ctl.control?.stove?.active === true);
  const verdict = $derived(
    verdictOf({
      alarms: ctl.control?.alarms ?? [],
      fact,
      room: room.value,
      target: room.target,
      halfBand: COMFORT_HALF_BAND_K,
      fresh: roomFresh,
      trust: trust.trust,
      stove: stoveActive,
      notifyFailing: notifyHealth.failing && !hasNotifyAlarm(ctl.control?.alarms ?? []),
    }),
  );
  let comfortOpen = $state(false);
  let comfortDelta = $state(0);
  const paused = $derived(modeView(ctl.control, ctl.decision, ctl.config).key === 'paused');

  let day = $state<History | null>(null);
  let dayFailed = $state(false);
  let week = $state<History | null>(null);
  let weekFailed = $state(false);
  let setpoint = $state<Point[]>([]);
  let range = $state<RangeKey>('24h');
  let forecast = $state<ForecastPoint[] | null>(null);
  let forecastOff = $state(false);

  const roomId = $derived(room.signal);
  const dayEnd = $derived(day ? Date.parse(day.to) : 0);
  const dayStart = $derived(dayEnd - RANGE_MS['24h']);
  const roomPoints = $derived(roomId ? seriesPoints(day, roomId) : []);
  const trend = $derived(trendPerHour(roomPoints));
  const lanes = $derived(
    buildLanes(
      day,
      dayEnd,
      {
        compressor: t('homeLaneCompressor'),
        defrost: t('homeLaneDefrost'),
        dhw: t('homeLaneHotWater'),
        quiet: t('homeLaneQuiet'),
        on: t('homeLaneOn'),
      },
      hotWater.shown,
    ),
  );
  const lastRun = $derived(lastRunOf(day, dayEnd));
  const daily = createInsight(7);
  $effect(() => daily.start());
  const stats = $derived(
    withDaily(
      day ? todayStats(day, dayEnd, serviceMidnight(daily.state.data)) : null,
      insightToday(daily.state.data),
    ),
  );
  const zone = $derived(foreignZone(daily.state.data));
  let yesterdayKwh = $state<number | null>(null);
  $effect(() => {
    void ready;
    const midnightOf = () =>
      serviceMidnight(daily.state.data) ?? startOfLocalDay(live.serviceNow());
    return poll(
      async (signal) => {
        const to = live.serviceNow() - 24 * 3_600_000;
        const from = midnightOf() - 24 * 3_600_000;
        if (to - from < 15 * 60_000) {
          yesterdayKwh = null;
          return;
        }
        try {
          const history = await fetchHistory([SIGNAL.electric, SIGNAL.heat], signal, {
            from: new Date(from),
            to: new Date(to),
            step: 900,
          });
          yesterdayKwh = yesterdaySoFar(history, from, to);
        } catch {
          if (!signal.aborted) yesterdayKwh = null;
        }
      },
      { intervalMs: 600_000 },
    );
  });
  const chartHistory = $derived(range === '7d' ? week : day);
  const heatingOffC = $derived(
    ctl.control?.safety?.monitors.find((m) => m.code === 'heating_off_outdoor')?.limit ?? null,
  );
  const tonight = $derived.by(() => {
    const night = tonightOf(forecast, live.clock);
    if (!night) return null;
    const heating = tonightHeating(fact, stoveActive, night.minC, heatingOffC);
    return t('tonightLine', {
      min: minus(formatNumber(night.minC, 0, settings.language)),
      heating: t(`tonightHeating_${heating}`),
    });
  });
  const chartTo = $derived(chartHistory ? Date.parse(chartHistory.to) : 0);
  const chartFrom = $derived(chartTo - RANGE_MS[range]);
  const spans = $derived.by(() => {
    if (chartTo === 0) return [];
    const boost = ctl.control?.boost;
    const away = ctl.control?.away;
    const quietOn = ctl.config?.fields['control_quiet_enabled']?.value === true;
    const windows = asWindows(ctl.config?.fields['control_quiet_windows']?.value);
    const zone = ctl.config?.fields['control_timezone']?.value;
    return buildSpans({
      boost: boost
        ? { active: boost.active, from: boost.request?.at, until: boost.request?.until }
        : null,
      away: away ? { active: away.active, from: away.request?.at, until: away.until } : null,
      quiet:
        quietOn && windows && range !== '7d'
          ? { windows, zone: typeof zone === 'string' ? zone : null }
          : null,
      from: chartFrom,
      to: chartTo,
      labels: {
        boost: t('chartSpanBoost'),
        away: t('chartSpanAway'),
        quiet: t('chartSpanQuiet'),
      },
      clock: (ms) => formatClock(ms, settings.language),
    });
  });
  const chartFailed = $derived(range === '7d' ? weekFailed : dayFailed);

  $effect(() => {
    void ready;
    const ids = [...DAY_SIGNALS, ...(roomId ? [roomId] : [])];
    return poll(
      async (signal) => {
        const to = new Date(live.serviceNow());
        const from = new Date(to.getTime() - RANGE_MS['24h']);
        try {
          day = await fetchHistory(ids, signal, { from, to, step: 60 });
          dayFailed = false;
        } catch {
          if (!signal.aborted) dayFailed = true;
        }
      },
      { intervalMs: 120_000 },
    );
  });

  $effect(() => {
    if (range !== '7d') return;
    void ready;
    const ids = [SIGNAL.outside, SIGNAL.outlet, SIGNAL.inlet, ...(roomId ? [roomId] : [])];
    return poll(
      async (signal) => {
        const to = new Date(live.serviceNow());
        const from = new Date(to.getTime() - RANGE_MS['7d']);
        try {
          week = await fetchHistory(ids, signal, { from, to, step: 900 });
          weekFailed = false;
        } catch {
          if (!signal.aborted) weekFailed = true;
        }
      },
      { intervalMs: 600_000 },
    );
  });

  $effect(() => {
    void ready;
    const span = RANGE_MS[range];
    return poll(
      async (signal) => {
        const to = new Date(live.serviceNow());
        const from = new Date(to.getTime() - span);
        try {
          const series = await fetchSeries({ from, to, step: range === '7d' ? 3600 : 900 }, signal);
          setpoint = series.at.flatMap((at, i): Point[] => {
            const value = series.setpoint[i];
            return typeof value === 'number' ? [[Date.parse(at), value]] : [];
          });
        } catch {
          if (!signal.aborted) setpoint = [];
        }
      },
      { intervalMs: 300_000 },
    );
  });

  $effect(() => {
    return poll(
      async (signal) => {
        try {
          const weather = await fetchWeather(1, 26, signal);
          forecastOff = !weather.enabled;
          forecast = weather.enabled ? (weather.forecast?.points ?? []) : null;
        } catch {
          forecast = null;
          forecastOff = false;
        }
      },
      { intervalMs: 600_000 },
    );
  });
</script>

<h1 class="visually-hidden">{t('navHome')}</h1>

<div class="stack">
  <HomeHero
    {verdict}
    {tonight}
    clock={live.clock}
    {ctl}
    {live}
    value={room.value}
    target={room.target}
    halfBand={COMFORT_HALF_BAND_K}
    {trend}
    fresh={roomFresh}
    {changedAgoS}
    configured={!(ctl.control && !ctl.control.room)}
    trust={trust.trust}
    authority={trust.authority}
    ontarget={ctl.config
      ? () => {
          comfortDelta = 0;
          comfortOpen = true;
        }
      : undefined}
    {paused}
  />

  <QuickActions
    {ctl}
    {live}
    oncomfort={(delta) => {
      comfortDelta = delta;
      comfortOpen = true;
    }}
  />

  <ForecastRibbon {forecast} off={forecastOff} nowMs={live.clock} />

  <TodayChart
    history={chartHistory}
    {setpoint}
    {range}
    onrange={(next) => (range = next)}
    {roomId}
    target={room.target}
    halfBand={COMFORT_HALF_BAND_K}
    loading={chartHistory === null}
    failed={chartFailed}
    {spans}
  />

  <EnergyToday
    electricKwh={stats ? stats.energy.electricKwh : null}
    heatKwh={stats ? stats.energy.heatKwh : null}
    incomplete={stats !== null && stats.energy.coverage < 0.8}
    {yesterdayKwh}
    days={daily.state.data?.days ?? []}
    {zone}
  />

  <PumpCard
    state={pump}
    electricW={signalValue('main/Heat_Power_Consumption')}
    heatW={signalValue('main/Heat_Power_Production')}
    inletC={signalValue('main/Main_Inlet_Temp')}
    outletC={signalValue('main/Main_Outlet_Temp')}
    flowLpm={signalValue('main/Pump_Flow')}
    {lastRun}
    startsToday={stats?.starts ?? null}
    {lanes}
    from={dayStart}
    to={dayEnd}
    stripLoading={day === null}
    stripFailed={dayFailed}
  />
</div>

{#if comfortOpen}
  <ComfortSheet
    {ctl}
    room={room.value}
    delta={comfortDelta}
    onclose={() => (comfortOpen = false)}
  />
{/if}

<style>
  .stack {
    gap: var(--space-3);
  }
</style>
