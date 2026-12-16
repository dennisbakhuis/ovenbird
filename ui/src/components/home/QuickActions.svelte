<!--
  QuickActions: the action row under the hero on Home: comfort − / + (open the comfort sheet with
  the step applied, which saves quickly), Boost and Away (expand or collapse their panel under
  the row, which also stays reachable while they run, the button then carrying the offset and the
  end time as its title), Stove
  (starts wood-stove mode) and Pause / Resume (with a confirm). A feature that is switched off is
  shown greyed with a "Turn on" link to its switch in the settings, never hidden. Nothing is
  offered for a feature until the control status has loaded.

  Props: ctl (ControlStore), live (LiveStore), oncomfort (delta K: open the comfort sheet with
  that step applied to the goal).
-->
<script lang="ts">
  import BoostControl from './BoostControl.svelte';
  import AwayControl from './AwayControl.svelte';
  import StoveStart from '$components/stove/StoveStart.svelte';
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import { actionKey, type ActionError, type ControlStore } from '$lib/core/control.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { firstWriteText } from '$lib/core/controlText';
  import { formatDateTime, formatNumber } from '$lib/core/format';
  import type { IconName } from '$lib/core/icons';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { modeView } from '$lib/core/mode';
  import { settings, t } from '$lib/core/settings.svelte';
  import { signedOffset } from '$lib/home/manual';
  import { featureSpec } from '$lib/settings/features';
  import { fieldHash } from '$lib/settings/sections';

  interface Props {
    ctl: ControlStore;
    live: LiveStore;
    oncomfort: (delta: number) => void;
  }

  let { ctl, live, oncomfort }: Props = $props();

  const STEP_K = 0.5;

  $effect(() => {
    void cfg.loadSchema();
  });

  const control = $derived(ctl.control);
  const boost = $derived(control?.boost ?? null);
  const away = $derived(control?.away ?? null);
  const stove = $derived(control?.stove ?? null);
  const view = $derived(modeView(control, ctl.decision, ctl.config));
  const locale = $derived(settings.language);
  const offHref = (feature: 'boost' | 'away' | 'stove') =>
    fieldHash(cfg.schema, featureSpec(feature).switch);

  let openPanel = $state<'boost' | 'away' | null>(null);
  let confirming = $state(false);
  let busy = $state(false);
  let failure = $state<string | null>(null);

  async function run(action: () => Promise<ActionError | null>): Promise<void> {
    busy = true;
    failure = null;
    const error = await action();
    busy = false;
    confirming = false;
    if (error !== null) failure = t(actionKey(error));
  }

  let collapsed = $state({ boost: false, away: false });
  const running = $derived({ boost: boost?.active === true, away: away?.active === true });
  const isOpen = (panel: 'boost' | 'away') =>
    running[panel] ? !collapsed[panel] : openPanel === panel;
  function toggle(panel: 'boost' | 'away'): void {
    if (running[panel]) collapsed[panel] = !collapsed[panel];
    else {
      collapsed[panel] = false;
      openPanel = openPanel === panel ? null : panel;
    }
  }
  const untilText = (iso: string | null | undefined) =>
    iso ? t('quickUntil', { time: formatDateTime(iso, locale, live.clock) }) : undefined;
</script>

{#snippet greyed(feature: 'boost' | 'away' | 'stove', icon: IconName, label: string)}
  <a
    class="qa off"
    href={offHref(feature)}
    data-testid="quick-{feature}-off"
    aria-label={t('quickTurnOnLabel', { name: label })}
  >
    <Icon name={icon} size={18} />
    <span class="name">{label}</span>
    <span class="turnon">{t('quickTurnOn')}</span>
  </a>
{/snippet}

<div
  class="actions"
  data-testid="home-actions"
  data-help="home.actions"
  role="group"
  aria-label={t('quickActions')}
>
  <div class="comfort" role="group" aria-label={t('quickComfort')}>
    <Button
      class="step"
      onclick={() => oncomfort(-STEP_K)}
      disabled={!ctl.config}
      aria-label={t('quickCooler', { k: formatNumber(STEP_K, 1, locale) })}
      data-testid="quick-cooler"><Icon name="minus" size={18} /></Button
    >
    <span class="name"><Icon name="thermometer" size={18} />{t('quickComfort')}</span>
    <Button
      class="step"
      onclick={() => oncomfort(STEP_K)}
      disabled={!ctl.config}
      aria-label={t('quickWarmer', { k: formatNumber(STEP_K, 1, locale) })}
      data-testid="quick-warmer"><Icon name="plus" size={18} /></Button
    >
  </div>

  {#if boost?.enabled}
    <Button
      class="qa"
      aria-expanded={isOpen('boost')}
      title={boost.active ? untilText(boost.request?.until) : undefined}
      aria-controls="home-boost-panel"
      onclick={() => toggle('boost')}
      data-testid="home-boost-toggle"
    >
      <Icon name="thermometer" size={18} class="heat" />
      <span class="name">{t('quickBoost')}</span>
      {#if boost.active && boost.request}
        <span class="badge"
          >{signedOffset(boost.shift_k ?? boost.request.offset_k ?? 0, locale)} K</span
        >
      {/if}
    </Button>
  {:else if control}
    {@render greyed('boost', 'thermometer', t('quickBoost'))}
  {/if}

  {#if away?.enabled}
    <Button
      class="qa"
      aria-expanded={isOpen('away')}
      title={away.active ? untilText(away.until) : undefined}
      aria-controls="home-away-panel"
      onclick={() => toggle('away')}
      data-testid="home-away-toggle"
    >
      <Icon name="home" size={18} />
      <span class="name">{t('homeAwayTitle')}</span>
      {#if away.active}<span class="badge">{t('quickOn')}</span>{/if}
    </Button>
  {:else if control}
    {@render greyed('away', 'home', t('homeAwayTitle'))}
  {/if}

  {#if stove?.enabled}
    {#if stove.active}
      <span class="qa on" data-testid="quick-stove-on"
        ><Icon name="flame" size={18} /><span class="name">{t('quickStoveBurning')}</span></span
      >
    {:else}
      <StoveStart {ctl} {live} compact />
    {/if}
  {:else if control}
    {@render greyed('stove', 'flame', t('quickStove'))}
  {/if}

  {#if view.canResume}
    <Button
      class="qa"
      disabled={busy}
      aria-expanded={confirming}
      onclick={() => (confirming = !confirming)}
      data-testid="quick-resume"
    >
      <Icon name="play" size={18} /><span class="name">{t('quickResume')}</span>
    </Button>
  {:else}
    <Button
      class="qa"
      disabled={busy || !view.canPause}
      title={view.canPause ? undefined : t('quickPauseNone')}
      aria-expanded={confirming}
      onclick={() => (confirming = !confirming)}
      data-testid="quick-pause"
    >
      <Icon name="pause" size={18} /><span class="name">{t('quickPause')}</span>
    </Button>
  {/if}
</div>

{#if confirming}
  <div class="confirm" role="group" aria-label={t('quickPause')} data-testid="quick-confirm">
    {#if view.canResume}
      <p>{t('resumeConfirm')}</p>
      <p class="muted" data-testid="quick-resume-first">
        {firstWriteText(ctl.decision, settings.language)}
      </p>
      {#if ctl.control?.adapter?.hold}<p class="muted">{t('resumeStillHeld')}</p>{/if}
    {:else}
      <p>{t('quickPauseConfirm')}</p>
    {/if}
    <div class="row">
      <Button
        variant="primary"
        disabled={busy}
        onclick={() => run(() => (view.canResume ? ctl.resume() : ctl.pause()))}
        data-testid="quick-confirm-yes"
      >
        {view.canResume ? t('resume') : t('quickPause')}
      </Button>
      <Button onclick={() => (confirming = false)}>{t('cancel')}</Button>
    </div>
  </div>
{/if}
{#if failure}<p class="error" role="alert" data-testid="quick-error">{failure}</p>{/if}

{#if boost?.enabled}<BoostControl {ctl} {live} open={isOpen('boost')} />{/if}
{#if away?.enabled}<AwayControl {ctl} {live} open={isOpen('away')} />{/if}

<style>
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  .comfort {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    padding: 0 var(--space-1);
    border: 1px solid var(--border);
    border-radius: var(--radius-pill);
    background: var(--surface);
    box-shadow: var(--shadow-card);
  }
  .comfort :global(.step) {
    min-width: var(--control-h);
    border-color: transparent;
    border-radius: var(--radius-pill);
    background: transparent;
    color: var(--accent);
  }
  .comfort :global(.step:hover:enabled) {
    border-color: transparent;
    background: var(--accent-soft);
  }
  .comfort .name :global(.icon) {
    color: var(--accent);
  }
  :global(.qa) {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    min-height: var(--control-h);
  }
  .actions :global(.qa),
  .actions :global(.stove-trigger) {
    padding-inline: var(--space-4);
    border-radius: var(--radius-pill);
    box-shadow: var(--shadow-card);
  }
  .actions :global(.qa .icon),
  .actions :global(.stove-trigger .icon) {
    color: var(--accent);
  }
  .actions :global(.qa .icon.heat) {
    color: var(--brand-ember);
  }
  .actions :global(.qa[aria-expanded='true']) {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .actions :global(.qa:disabled .icon) {
    color: var(--muted);
  }
  .qa.off {
    padding: 0 var(--space-3);
    border: 1px dashed var(--border);
    background: transparent;
    box-shadow: none;
    color: var(--muted);
    text-decoration: none;
  }
  .actions .qa.off :global(.icon) {
    color: var(--muted);
  }
  .actions .qa.on {
    padding: 0 var(--space-3);
    box-shadow: none;
    color: var(--status-limited);
    font-weight: var(--fw-semibold);
  }
  .actions .qa.on :global(.icon) {
    color: var(--brand-ember);
  }
  .turnon {
    color: var(--accent);
    font-weight: var(--fw-semibold);
    text-decoration: underline;
  }
  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    font-weight: var(--fw-semibold);
  }
  .badge {
    padding: 0 var(--space-2);
    border-radius: var(--radius-pill);
    background: var(--status-manual-bg);
    color: var(--status-manual);
    font-size: var(--fs-caption);
    font-weight: var(--fw-semibold);
    white-space: nowrap;
  }
  .confirm {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    box-shadow: var(--shadow-card);
  }
  .confirm p {
    margin: 0;
  }
  .row {
    display: flex;
    gap: var(--space-2);
  }
  .muted {
    color: var(--muted);
  }
  .error {
    margin: 0;
    color: var(--err-text);
  }
  @media (--narrow) {
    .actions {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .comfort {
      grid-column: 1 / -1;
      justify-content: space-between;
    }
    :global(.qa) {
      min-height: var(--tap);
      justify-content: center;
    }
  }
</style>
