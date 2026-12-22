<!--
  HomeHero: the one card at the top of Home. It says how the house is ("The house is at
  temperature", "Warming up", "Needs attention: …", the wood-stove sentences), driven by alarms, a
  hold, whether ovenbird may send, room trust and wood-stove mode, with a link to where to look;
  the room temperature as a number with the goal, trend and comfort band meter; the outlook for
  tonight; and the states that change what the house does as lines under it: wood stove, summer
  switch, away, boost and paused. The sensor freshness and trust sit in words under the meter,
  with a link to Why when the value is trusted less. The card stands on the logo's water line
  with the clay nest on it; its door glows while the pump heats.

  Props: verdict (Verdict), tonight (sentence | null), clock (service clock), ctl, live, value,
  target (°C | null), halfBand (K), trend (K/h | null), fresh (sensor delivering), changedAgoS
  (seconds since the value last changed | null), configured (room sensor set up), trust
  (RoomTrust), authority (0..1 | null), ontarget (opens the comfort stepper; the goal is always the
  same button, disabled until ontarget is given), heating (the pump runs for the house). While
  ovenbird is paused, only watches (Shadow) or is switched off, the card never shows the green "at
  temperature" tone: it takes the info tone and says the mode in a state line.
-->
<script lang="ts">
  import Nest from '$components/art/Nest.svelte';
  import BandMeter from '$components/charts/BandMeter.svelte';
  import StoveBanner from '$components/stove/StoveBanner.svelte';
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { RoomTrust } from '$lib/core/derive';
  import { modeView } from '$lib/core/mode';
  import { formatAge, formatDateTime, formatNumber } from '$lib/core/format';
  import type { IconName } from '$lib/core/icons';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { settings, t, tc, tOpt } from '$lib/core/settings.svelte';
  import type { MessageKey } from '$lib/i18n';
  import type { Verdict } from '$lib/home/verdict';
  import { signedOffset } from '$lib/home/manual';
  import { buildHash } from '$lib/core/location';
  import { translateOptional } from '$lib/i18n';
  import { activeRoomText, nextChangesText, relevantNext } from '$lib/schedule/text';
  import type { SlottedChange } from '$lib/schedule/text';
  import { fetchSchedulePreview } from '$lib/core/api';

  interface Props {
    verdict: Verdict;
    tonight?: string | null;
    clock: number;
    ctl: ControlStore;
    live: LiveStore;
    value: number | null;
    target: number | null;
    halfBand: number;
    trend: number | null;
    fresh: boolean;
    changedAgoS: number | null;
    configured: boolean;
    trust?: RoomTrust;
    authority?: number | null;
    ontarget?: () => void;
    heating?: boolean;
  }

  let {
    verdict,
    tonight = null,
    clock,
    ctl,
    live,
    value,
    target,
    halfBand,
    trend,
    fresh,
    changedAgoS,
    configured,
    trust = 'ok',
    authority = null,
    ontarget,
    heating = false,
  }: Props = $props();

  const ICON: Record<Verdict['tone'], IconName> = {
    good: 'check',
    info: 'info',
    warn: 'warning',
    bad: 'critical',
    neutral: 'info',
  };

  const locale = $derived(settings.language);
  const what = $derived.by(() => {
    const a = verdict.attention;
    if (!a) return '';
    if (a.kind === 'alarm') {
      const title = tc('alarm_', a.code);
      return a.more > 0 ? t('alertAlarmWorst', { title, n: a.more }) : title;
    }
    if (a.kind === 'held') {
      if (a.latched) return t('verdictHeldLatched');
      if (a.reason) return tc('holdWhy_', a.reason);
      return a.until === null
        ? t('verdictHeldLatched')
        : t('verdictHeld', { time: formatDateTime(a.until, locale, clock) });
    }
    if (a.kind === 'refused') return t('verdictRefused');
    if (a.kind === 'notify') return t('verdictNotify');
    return t(`verdictRoom_${a.trust}` as MessageKey);
  });
  const text = $derived(
    verdict.kind === 'attention'
      ? t('verdict_attention', { what })
      : verdict.kind === 'stove_idle'
        ? (tOpt(`verdict_stove_idle_${verdict.control ?? ''}`) ?? t('verdict_stove_idle'))
        : t(`verdict_${verdict.kind}` as MessageKey),
  );
  const link = $derived.by(() => {
    const a = verdict.attention;
    if (!a) return null;
    if (a.kind === 'held') return '#/status/holds';
    if (a.kind === 'room') return '#/insights/why';
    if (a.kind === 'notify') return '#/advanced/health';
    return '#/status';
  });

  const low = $derived(target === null ? null : target - halfBand);
  const high = $derived(target === null ? null : target + halfBand);
  const trendIcon = $derived(
    trend === null || Math.abs(trend) < 0.05 ? 'trendFlat' : trend > 0 ? 'trendUp' : 'trendDown',
  );
  const warn = $derived(!fresh || trust === 'untrusted' || trust === 'implausible');
  const why = $derived(fresh && trust !== 'ok');
  const sensorText = $derived.by(() => {
    if (fresh && trust === 'implausible') return t('roomSensorImplausible');
    if (changedAgoS === null) return '';
    const age = formatAge(changedAgoS);
    if (!fresh) return t('roomSensorStale', { age });
    if (trust === 'untrusted') return t('roomSensorUntrusted', { age });
    if (trust === 'reduced')
      return t('roomSensorOld', { age, pct: Math.round((authority ?? 0) * 100) });
    return t('roomSensorOk', { age });
  });

  const mode = $derived(modeView(ctl.control, ctl.decision, ctl.config).key);
  const modeLine = $derived(
    mode === 'paused' || mode === 'shadow' || mode === 'off'
      ? ({ paused: 'heroPaused', shadow: 'heroShadow', off: 'heroOff' } as const)[mode]
      : null,
  );
  const tone = $derived(verdict.tone === 'good' && modeLine !== null ? 'info' : verdict.tone);
  const schedule = $derived(ctl.control?.schedule ?? null);
  const scheduleHref = buildHash('settings', ['comfort'], { field: 'control_schedule_entries' });
  const sayIn = (key: string, params: Record<string, string | number> = {}) =>
    translateOptional(locale, key, params) ?? key;
  const scheduleActive = $derived.by(() => {
    if (!schedule?.enabled) return '';
    const room = schedule.active.find((a) => a.slot === 'room');
    if (!room || (room.action === 'room_comfort' && room.paused === null)) return '';
    return activeRoomText(
      { ...room, targetC: room.target_c },
      live.clock,
      schedule.timezone ?? 'UTC',
      locale,
      sayIn,
    );
  });
  let upcoming = $state<SlottedChange[]>([]);
  $effect(() => {
    const wanted = schedule?.enabled === true && schedule.next !== null;
    void schedule?.next?.at;
    if (!wanted) {
      upcoming = [];
      return;
    }
    const controller = new AbortController();
    fetchSchedulePreview(3, controller.signal)
      .then((preview) => {
        upcoming = preview.changes.map((c) => ({ ...c, targetC: c.target_c }));
      })
      .catch(() => {
        upcoming = [];
      });
    return () => controller.abort();
  });
  const scheduleNext = $derived.by(() => {
    if (!schedule?.enabled || !schedule.next) return '';
    const first: SlottedChange = {
      ...schedule.next,
      targetC: schedule.next.target_c,
    };
    return nextChangesText(
      relevantNext(upcoming, first),
      live.clock,
      schedule.timezone ?? 'UTC',
      locale,
      sayIn,
    );
  });
  const summer = $derived(ctl.control?.summer ?? null);
  const summerLine = $derived(summer?.enabled === true && (summer.active || summer.warming_up));
  const away = $derived(ctl.control?.away ?? null);
  const boost = $derived(ctl.control?.boost ?? null);
  const awayText = $derived.by(() => {
    if (!away?.active) return '';
    if (away.phase === 'returning') return t('homeAwayReturning');
    return t('homeAwayActive', {
      until: away.until ? formatDateTime(away.until, locale, live.clock) : '–',
    });
  });
  const boostText = $derived(
    boost?.active && boost.request
      ? t('homeBoostActive', {
          offset: signedOffset(boost.shift_k ?? boost.request.offset_k ?? 0, locale),
          until: formatDateTime(boost.request.until, locale, live.clock),
        })
      : '',
  );
</script>

<section
  class="hero tone-{tone}"
  data-testid="room-hero"
  data-help="home.verdict"
  aria-label={t('heroLabel')}
>
  <div
    class="verdict"
    role={verdict.tone === 'bad' ? 'alert' : 'status'}
    data-testid="home-verdict"
    data-verdict={verdict.kind}
  >
    <span class="mark"><Icon name={ICON[tone]} size={16} /></span>
    <div class="text">
      {#if link}
        <a class="line" href={link} data-testid="verdict-link"
          ><span data-testid="verdict-text">{text}</span><Icon name="chevronRight" size={16} /></a
        >
      {:else}
        <p class="line" data-testid="verdict-text">{text}</p>
      {/if}
      {#if tonight}<p class="tonight" data-testid="tonight">{tonight}</p>{/if}
    </div>
  </div>

  {#if value !== null}
    <div class="reading" class:stale={!fresh}>
      <span class="value" data-testid="room-value"
        >{formatNumber(value, 1, locale)}<span class="unit">&#8239;°C</span></span
      >
      {#if trend !== null}<Icon name={trendIcon} size={24} />{/if}
      {#if target !== null}
        <Button
          class="room-target room-edit"
          onclick={() => ontarget?.()}
          disabled={!ontarget}
          aria-label={t('roomTargetEdit', { target: formatNumber(target, 1, locale) })}
          data-testid="room-target"
          >{t('roomNowTarget', { target: formatNumber(target, 1, locale) })}<Icon
            name="edit"
            size={14}
          /></Button
        >
      {/if}
    </div>
    {#if low !== null && high !== null}
      <BandMeter
        label={t('roomTemperature')}
        {value}
        {target}
        {low}
        {high}
        {trend}
        showValue={false}
      />
    {/if}
    {#if sensorText}
      <p class="caption" class:warn data-testid="room-trust" data-trust={fresh ? trust : 'stale'}>
        {#if warn}<Icon name="warning" size={14} />{/if}
        {sensorText}
        {#if why}<a class="why" href="#/insights/why">{t('roomSensorWhy')}</a>{/if}
      </p>
    {/if}
  {:else}
    <p class="value" data-testid="room-value">–</p>
    <p class="caption">{configured ? t('roomUnavailable') : t('roomNotConfigured')}</p>
  {/if}

  {#if modeLine !== null || summerLine || away?.active || boostText || scheduleActive || scheduleNext}
    <ul class="states" data-testid="hero-states">
      {#if modeLine !== null}
        <li data-testid="hero-state-{mode}">
          <Icon
            name={mode === 'paused' ? 'pause' : mode === 'shadow' ? 'eye' : 'power'}
            size={16}
          />{t(modeLine)}
        </li>
      {/if}
      {#if summer && summerLine}
        <li data-testid="home-summer" data-active={summer.active}>
          <Icon name="sun" size={16} />
          {summer.active
            ? t('homeSummerActive', { mean: formatNumber(summer.mean_c ?? 0, 1, locale) })
            : t('homeSummerWarming')}
        </li>
      {/if}
      {#if away?.active}
        <li data-testid="hero-state-away"><Icon name="home" size={16} />{awayText}</li>
      {/if}
      {#if boostText}
        <li data-testid="hero-state-boost"><Icon name="thermometer" size={16} />{boostText}</li>
      {/if}
      {#if scheduleActive}
        <li
          data-testid="home-schedule-active"
          data-paused={schedule?.active.find((a) => a.slot === 'room')?.paused ?? ''}
        >
          <Icon name="clock" size={16} /><a href={scheduleHref}>{scheduleActive}</a>
        </li>
      {/if}
      {#if scheduleNext}
        <li class="next" data-testid="home-schedule-next">
          <Icon name="clock" size={16} /><a href={scheduleHref}>{scheduleNext}</a>
        </li>
      {/if}
    </ul>
  {/if}
  <StoveBanner {ctl} {live} compact />
  <svg class="nest" viewBox="0 0 52 30" aria-hidden="true" focusable="false"
    ><Nest x={26} y={29.5} ember={heating} /></svg
  >
</section>

<style>
  .hero {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-4) var(--space-4) var(--space-6);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface-hero);
    box-shadow: var(--shadow-card);
  }
  .hero::after {
    content: '';
    position: absolute;
    left: var(--space-4);
    right: var(--space-4);
    bottom: var(--space-3);
    height: 3px;
    border-radius: var(--radius-pill);
    background: var(--brand-cobalt);
  }
  .nest {
    position: absolute;
    right: var(--space-6);
    bottom: calc(var(--space-3) + 1px);
    width: 3.25rem;
    height: auto;
  }
  .verdict {
    display: flex;
    align-items: flex-start;
    gap: var(--space-2);
  }
  .mark {
    flex: none;
    display: inline-grid;
    place-items: center;
    width: 1.5rem;
    height: 1.5rem;
    border-radius: 50%;
    background: var(--status-manual-bg);
    color: var(--status-manual);
  }
  .tone-good .mark {
    background: var(--status-ok-bg);
    color: var(--status-ok);
  }
  .tone-good .line {
    color: var(--status-ok);
  }
  .tone-warn {
    border-color: var(--cat-limited);
    background: var(--status-limited-bg);
  }
  .tone-warn::after {
    background: var(--cat-limited);
  }
  .tone-warn .mark {
    background: var(--surface);
    color: var(--status-limited);
  }
  .tone-bad {
    border-color: var(--cat-stopped);
    background: var(--status-stopped-bg);
  }
  .tone-bad::after {
    background: var(--cat-stopped);
  }
  .tone-bad .mark {
    background: var(--surface);
    color: var(--status-stopped);
  }
  .text {
    flex: 1;
    min-width: 0;
  }
  p {
    margin: 0;
  }
  .line {
    padding-top: 0.1rem;
    font-size: var(--fs-emph);
    font-weight: var(--fw-bold);
    line-height: var(--lh-tight);
  }
  a.line {
    display: inline-flex;
    align-items: center;
    gap: 0.15rem;
    color: inherit;
    text-decoration: none;
  }
  a.line:hover span {
    text-decoration: underline;
  }
  a.line :global(.icon) {
    flex: none;
    color: var(--muted);
  }
  .tonight {
    margin-top: 0.15rem;
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .reading {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  .reading :global(.icon) {
    align-self: center;
    color: var(--muted);
  }
  .reading.stale .value {
    color: var(--muted);
  }
  .value {
    font-size: var(--fs-hero);
    font-family: var(--font-display);
    font-weight: var(--fw-bold);
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
  }
  .unit {
    font-size: 0.4em;
    color: var(--muted);
    font-weight: var(--fw-medium);
  }
  :global(.room-target) {
    margin-left: auto;
    color: var(--muted);
    font-size: var(--fs-body);
  }
  :global(.room-target.room-edit) {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    min-height: 36px;
    padding: 0.15rem 0.6rem;
    border: 1px solid var(--border);
    border-radius: var(--radius-pill);
    background: var(--surface-2);
    color: var(--text);
    font-weight: var(--fw-semibold);
    cursor: pointer;
  }
  :global(.room-target.room-edit):hover:enabled {
    border-color: var(--accent);
    color: var(--accent);
  }
  :global(.room-target.room-edit):disabled {
    opacity: 1;
    color: var(--muted);
    cursor: default;
  }
  @media (--narrow), (pointer: coarse) {
    :global(.room-target.room-edit) {
      min-height: var(--tap);
    }
  }
  .warn {
    color: var(--status-limited);
    font-weight: var(--fw-semibold);
  }
  .caption :global(.icon) {
    vertical-align: -2px;
  }
  .why {
    margin-left: var(--space-1);
    font-weight: var(--fw-medium);
  }
  .states {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    margin: 0;
    padding: 0;
    list-style: none;
    color: var(--muted);
  }
  .states li a {
    color: inherit;
  }
  .states li {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
  }
  .states li.next {
    align-items: flex-start;
    max-width: 100%;
    min-width: 0;
  }
  .states li.next :global(svg) {
    flex: none;
    margin-top: 0.15em;
  }
  .states li.next a {
    overflow-wrap: anywhere;
  }
</style>
