<!--
  PumpCard: the pump line of Home. The card header shows the pump state chip (defrost > hot water
  > running > idle > off; with hot water hidden a hot-water run reads "Pump busy elsewhere" under
  a gear; a defrost of a known model reads "Defrosting · mode 2" with the long form as its title
  and a caption line saying what the mode means for the water pump) and the last run. A folded
  "Details" holds the power flow with COP, the water loop and the last 24 hours as state lanes,
  with a link to Insights → Heat pump. What ovenbird asks and what the pump uses is on Insights →
  Why.

  Props: state (PumpState), electricW, heatW, inletC, outletC, flowLpm (number | null), lastRun
  (latest compressor run), startsToday, lanes, from, to (the 24 h strip), stripLoading,
  stripFailed.
-->
<script lang="ts">
  import { formatClock, formatDuration, formatNumber } from '$lib/core/format';
  import { BUSY_ICON, hotWater } from '$lib/core/hotWater.svelte';
  import { minus } from '$lib/core/minus';
  import type { IconName } from '$lib/core/icons';
  import type { MessageKey } from '$lib/i18n';
  import type { PumpState, PumpStateKind } from '$lib/pump/pumpState';
  import { settings, t } from '$lib/core/settings.svelte';
  import PowerFlow from '$components/charts/PowerFlow.svelte';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import Details from '$ui/Details.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';
  import type { LaneSpec } from '$components/charts/types';
  import DayStrip from './DayStrip.svelte';
  import type { LastRun } from './model';

  interface Props {
    state: PumpState;
    electricW: number | null;
    heatW: number | null;
    inletC: number | null;
    outletC: number | null;
    flowLpm: number | null;
    lastRun?: LastRun | null;
    startsToday?: number | null;
    lanes?: LaneSpec[];
    from?: number;
    to?: number;
    stripLoading?: boolean;
    stripFailed?: boolean;
  }

  let {
    state,
    electricW,
    heatW,
    inletC,
    outletC,
    flowLpm,
    lastRun = null,
    startsToday = null,
    lanes = [],
    from = 0,
    to = 0,
    stripLoading = false,
    stripFailed = false,
  }: Props = $props();

  type Tone = 'ok' | 'limited' | 'frozen' | 'stopped' | 'manual' | 'unknown';
  const LOOK: Record<PumpStateKind, { key: MessageKey; tone: Tone; icon: IconName }> = {
    defrost: { key: 'pumpStateDefrost', tone: 'frozen', icon: 'snowflake' },
    dhw: { key: 'pumpStateDhw', tone: 'manual', icon: 'droplet' },
    running: { key: 'pumpStateRunning', tone: 'ok', icon: 'flame' },
    idle: { key: 'pumpStateIdle', tone: 'unknown', icon: 'pause' },
    off: { key: 'pumpStateOff', tone: 'stopped', icon: 'power' },
    offline: { key: 'pumpStateOffline', tone: 'stopped', icon: 'warning' },
    unknown: { key: 'pumpStateUnknown', tone: 'unknown', icon: 'info' },
  };

  const locale = $derived(settings.language);
  const look = $derived(
    state.kind === 'dhw' && !hotWater.shown ? { ...LOOK.dhw, icon: BUSY_ICON } : LOOK[state.kind],
  );
  const deice = $derived(state.kind === 'defrost' ? (state.deice ?? null) : null);
  const stateText = $derived(
    deice === null ? t(look.key) : t('pumpStateDefrostMode', { mode: deice }),
  );
  const delta = $derived(inletC !== null && outletC !== null ? outletC - inletC : null);
  const num = (value: number, digits = 1) => minus(formatNumber(value, digits, locale));
  const water = $derived(
    inletC !== null && outletC !== null
      ? t('pumpWater', { inlet: num(inletC), outlet: num(outletC) })
      : '',
  );
  const runLine = $derived.by(() => {
    if (!lastRun) return '';
    const clock = (ms: number) => formatClock(ms, locale);
    const parts = lastRun.running
      ? [t('pumpRunSince', { from: clock(lastRun.from) })]
      : [
          t('pumpLastRun', {
            from: clock(lastRun.from),
            to: clock(lastRun.to),
            len: formatDuration((lastRun.to - lastRun.from) / 1000),
          }),
        ];
    if (startsToday !== null) parts.push(t('pumpStartsToday', { n: startsToday }));
    return parts.join(' · ');
  });
  const loop = $derived(
    [
      water,
      delta !== null && flowLpm !== null
        ? t('pumpWaterDelta', { delta: num(delta), flow: num(flowLpm) })
        : '',
    ]
      .filter(Boolean)
      .join(' · '),
  );
</script>

<Card title={t('homePumpTitle')} icon="pump" testid="pump-card" help="home.pump">
  {#snippet actions()}
    <Why title={t('homePumpTitle')}><p>{t('homePumpWhy')}</p></Why>
    <span class="state" data-testid="pump-state" data-state={state.kind}>
      <Pill
        tone={look.tone}
        icon={look.icon}
        size="md"
        title={deice === null ? undefined : t(`deiceMode_${deice}`)}
        data-deice={deice ?? undefined}>{stateText}</Pill
      >
      {#if state.frequencyHz !== null && state.kind !== 'idle' && state.kind !== 'off'}
        <span class="hz">{num(state.frequencyHz, 0)} Hz</span>
      {/if}
      {#if state.quiet}<Icon name="moon" size={16} label={t('pumpQuiet')} />{/if}
    </span>
  {/snippet}
  {#if deice !== null}
    <p class="caption deice" data-testid="pump-deice" data-deice={deice}>
      {t(`deiceNote_${deice}`)}
    </p>
  {/if}
  {#if runLine && state.kind !== 'defrost' && state.kind !== 'dhw'}
    <p class="caption runs" data-testid="pump-runs">{runLine}</p>
  {/if}
  <Details summary={t('homePumpDetails')} id="home-pump" icon="pump" testid="pump-details">
    <PowerFlow {electricW} {heatW} compact />
    {#if loop}
      <p class="caption loop">{loop}</p>
    {/if}
    <DayStrip {lanes} {from} {to} loading={stripLoading} failed={stripFailed} />
    <a href="#/insights/pump" class="more hit" data-testid="pump-more"
      >{t('homePumpMore')} <Icon name="arrowRight" size={14} /></a
    >
  </Details>
</Card>

<style>
  .state {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    color: var(--muted);
  }
  .hz {
    font-variant-numeric: tabular-nums;
    font-size: var(--fs-body);
  }
  .loop,
  .runs,
  .deice {
    margin: 0;
  }
  @media (--narrow) {
    .runs {
      display: none;
    }
  }
  .more {
    display: inline-flex;
    margin-top: var(--space-2);
    align-items: center;
    gap: 0.15rem;
  }
</style>
