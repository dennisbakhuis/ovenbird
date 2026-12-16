<!--
  ProblemCard: one thing that needs a look on Status. It says what it means, what ovenbird is
  doing about it and what you can do, with the actions that fit it: release the hold, switch
  ovenbird off or on, undo the last settings change, download diagnostics, open help and a gear
  link to the setting that drives it.

  Props: problem, ctl, alarm (the active alarm behind an alarm card), monitors (to word the
  alarm), hold (start, window and detail of the open hold, for the hold card; null where the page shows the hold itself, such as the Holds tab), setup (progress
  for the setup card), undo (the version to go back to, or null: no recent change), onundo (open
  the rollback), fieldLink (hash of the gear link, or null).
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Why from '$ui/Why.svelte';
  import HoldCard from '$components/hold/HoldCard.svelte';
  import type { IconName } from '$lib/core/icons';
  import { DOWNLOAD_PREFIX } from '$lib/core/brand';
  import type { FailureKind } from '$lib/core/api';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { downloadFrom } from '$lib/core/download';
  import { formatDateTime } from '$lib/core/format';
  import type { MonitorWithLimit } from '$lib/activity/monitors';
  import { help } from '$lib/help/store.svelte';
  import { settings, t, tc, tOpt } from '$lib/core/settings.svelte';
  import type { Alarm } from '$lib/core/types';
  import type { SetupFact, Problem, UndoTarget } from '$lib/status/problems';
  import { alarmWords } from '$lib/status/alarmText';
  import { problemTitle } from '$lib/status/problemTitle';
  import { modeView } from '$lib/core/mode';
  import PauseControl from './PauseControl.svelte';

  interface HoldExtra {
    startedAt: string | null;
    windowH: number;
    detail: Record<string, unknown> | null;
  }

  interface Props {
    problem: Problem;
    ctl: ControlStore;
    alarm?: Alarm | null;
    monitors?: readonly MonitorWithLimit[];
    hold?: HoldExtra | null;
    setup?: SetupFact | null;
    undo?: UndoTarget | null;
    onundo?: () => void;
    fieldLink?: string | null;
  }

  let {
    problem,
    ctl,
    alarm = null,
    monitors = [],
    hold = null,
    setup = null,
    undo = null,
    onundo,
    fieldLink = null,
  }: Props = $props();

  const ICON: Record<string, IconName> = {
    critical: 'critical',
    warning: 'warning',
    info: 'info',
  };
  const code = $derived(problem.code ?? '');
  const HOLD_KEYS: Record<string, string> = {
    'foreign writer': 'foreign',
    'verification failed': 'verify',
  };
  const holdKey = $derived(HOLD_KEYS[code] ?? 'other');
  const modeKey = $derived(modeView(ctl.control, ctl.decision, ctl.config).key);
  const setupKey = $derived(
    modeKey === 'shadow' ? 'shadow' : modeKey === 'paused' || modeKey === 'off' ? 'off' : 'other',
  );
  const adminOnly = $derived(ctl.admin === false);
  const words = $derived(
    alarm ? alarmWords(alarm, monitors, settings.language) : { meaning: '', now: null, you: null },
  );
  const title = $derived(problemTitle(problem));
  const meaning = $derived(
    problem.kind === 'alarm'
      ? words.meaning
      : problem.kind === 'hold'
        ? t(`problemHoldMeans_${holdKey}` as 'problemHoldMeans_other')
        : problem.kind === 'link'
          ? t(`problemLinkMeans_${code}` as 'problemLinkMeans_mqtt')
          : problem.kind === 'live'
            ? t('problemLiveMeans')
            : problem.kind === 'notify'
              ? t('problemNotifyMeans')
              : t('problemSetupMeans'),
  );
  const doing = $derived(
    problem.kind === 'alarm'
      ? (words.now ?? t('problemAlarmDoing'))
      : problem.kind === 'hold'
        ? t(`problemHoldDoing_${holdKey}` as 'problemHoldDoing_other')
        : problem.kind === 'link'
          ? t(`problemLinkDoing_${code}` as 'problemLinkDoing_mqtt')
          : problem.kind === 'live'
            ? t('problemLiveDoing')
            : problem.kind === 'notify'
              ? t('problemNotifyDoing')
              : t(`problemSetupDoing_${setupKey}` as 'problemSetupDoing_other'),
  );
  const you = $derived(problem.kind === 'alarm' ? words.you : null);
  const since = $derived(
    alarm ? t('alarmSince', { when: formatDateTime(alarm.since, settings.language) }) : null,
  );
  const fieldName = $derived(problem.field ? (tOpt(`cfg.${problem.field}.label`) ?? null) : null);
  const helpTarget = $derived(problem.kind === 'setup' ? 'setup.guide' : 'status.problems');

  let busy = $state(false);
  let failure = $state<FailureKind | null>(null);

  async function download(): Promise<void> {
    busy = true;
    failure = await downloadFrom(
      'api/v1/diagnostics?format=json',
      `${DOWNLOAD_PREFIX}diagnostics.json`,
    );
    busy = false;
  }

  const failureText = $derived(
    failure === null
      ? null
      : failure === 'forbidden' || failure === 'unauthorized'
        ? t('diagnosticsForbidden')
        : failure === 'missing'
          ? t('diagnosticsMissing')
          : t('actionFailed'),
  );
</script>

<Card
  bare
  as="article"
  class="problem sev-{problem.severity}"
  testid="problem-{problem.kind}"
  data-problem={problem.id}
  data-severity={problem.severity}
  aria-label={title}
>
  <div class="head">
    <span class="mark"><Icon name={ICON[problem.severity] ?? 'info'} size={20} /></span>
    <h3>
      {title}
      <span class="visually-hidden">({tc('severity_', problem.severity)})</span>
    </h3>
    {#if since}<span class="caption">{since}</span>{/if}
    {#if fieldLink}
      <a
        class="gear hit"
        href={fieldLink}
        data-testid="problem-setting"
        aria-label={fieldName ? t('problemSettingNamed', { name: fieldName }) : t('problemSetting')}
        title={fieldName ? t('problemSettingNamed', { name: fieldName }) : t('problemSetting')}
      >
        <Icon name="settings" size={18} />
      </a>
    {/if}
  </div>

  <dl class="lines">
    <div>
      <dt>{t('problemMeans')}</dt>
      <dd>
        {meaning}
        {#if alarm && alarm.message && alarm.message !== meaning}
          <Why title={t('serviceMessage')} label={t('whyButton')} width="22rem">
            <p class="raw">{alarm.message}</p>
          </Why>
        {/if}
      </dd>
    </div>
    <div>
      <dt>{t('problemDoing')}</dt>
      <dd data-testid="problem-doing">{doing}</dd>
    </div>
    {#if you}
      <div>
        <dt>{t('problemYou')}</dt>
        <dd>{you}</dd>
      </div>
    {/if}
  </dl>

  {#if problem.kind === 'hold' && !hold}
    <p class="caption" data-testid="problem-hold-below">{t('problemHoldBelow')}</p>
  {:else if problem.kind === 'hold' && hold}
    <HoldCard
      adapter={ctl.control?.adapter ?? null}
      admin={ctl.admin}
      startedAt={hold.startedAt}
      windowH={hold.windowH}
      detail={hold.detail}
      onrelease={(reason) => ctl.release(reason)}
    />
  {/if}
  {#if problem.kind === 'setup' && setup}
    <p class="caption" data-testid="problem-setup-progress">
      {t('setupProgress', { done: setup.done, total: setup.total })}
    </p>
  {/if}

  <div class="actions">
    {#if problem.actions.includes('setup')}
      <Button variant="primary" href="#/setup" data-testid="problem-setup-continue">
        {setup
          ? t('problemSetupContinue', { done: setup.done, total: setup.total })
          : t('problemSetupOpen')}
      </Button>
    {/if}
    {#if problem.actions.includes('release') && problem.kind !== 'hold'}
      <Button href="#/status/holds" data-testid="problem-holds">{t('alarmAction_holds')}</Button>
    {/if}
    {#if problem.actions.includes('pause')}
      <PauseControl {ctl} />
    {/if}
    {#if problem.actions.includes('undo') && undo && onundo}
      <Button onclick={onundo} disabled={adminOnly} data-testid="problem-undo">
        <Icon name="undo" size={16} />{t('problemUndo', { version: undo.to })}
      </Button>
    {/if}
    {#if problem.actions.includes('diagnostics')}
      <Button onclick={download} {busy} disabled={adminOnly} data-testid="problem-diagnostics">
        <Icon name="download" size={16} />{t('problemDiagnostics')}
      </Button>
    {/if}
    {#if problem.actions.includes('help')}
      <Button variant="ghost" onclick={() => help.show(helpTarget)} data-testid="problem-help">
        <Icon name="why" size={16} />{t('problemHelp')}
      </Button>
    {/if}
  </div>
  {#if adminOnly && (problem.actions.includes('undo') || problem.actions.includes('diagnostics'))}
    <p class="caption" data-testid="problem-admin-only">{t('problemAdminOnly')}</p>
  {/if}
  {#if failureText}
    <InlineMessage tone="error" testid="problem-failure">{failureText}</InlineMessage>
  {/if}
</Card>

<style>
  :global(.problem) {
    display: grid;
    gap: var(--space-3);
  }
  :global(.problem.sev-critical) {
    border-color: color-mix(in srgb, var(--status-stopped) 55%, var(--border));
  }
  :global(.problem.sev-warning) {
    border-color: color-mix(in srgb, var(--status-limited) 55%, var(--border));
  }
  :global(.problem.sev-info) {
    border-color: color-mix(in srgb, var(--status-manual) 45%, var(--border));
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-3);
  }
  .head h3 {
    margin: 0;
    font-size: var(--fs-heading-section);
    flex: 1;
    min-width: 0;
  }
  .mark {
    flex: none;
    display: inline-grid;
    place-items: center;
    width: 2rem;
    height: 2rem;
    border-radius: 50%;
  }
  .mark :global(.icon) {
    display: block;
  }
  :global(.problem.sev-critical) .mark {
    background: var(--status-stopped-bg);
    color: var(--status-stopped);
  }
  :global(.problem.sev-warning) .mark {
    background: var(--status-limited-bg);
    color: var(--status-limited);
  }
  :global(.problem.sev-info) .mark {
    background: var(--status-manual-bg);
    color: var(--status-manual);
  }
  .gear {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: var(--tap);
    min-height: var(--tap);
    color: var(--muted);
  }
  .lines {
    display: grid;
    gap: var(--space-2);
    margin: 0;
  }
  .lines div {
    display: grid;
    gap: 0.1rem;
  }
  dt {
    font-size: var(--fs-caption);
    color: var(--muted);
    font-weight: var(--fw-semibold);
  }
  dd {
    margin: 0;
  }
  .raw {
    margin: 0;
    overflow-wrap: anywhere;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
  }
  .actions :global(.btn) {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
  }
  .caption {
    margin: 0;
  }
</style>
