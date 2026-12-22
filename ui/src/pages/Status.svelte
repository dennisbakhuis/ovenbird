<!--
  Status: what ovenbird is doing and what needs a look (`#/status[/<tab>]`). From the top: a
  headline sentence, one card per problem (active alarms, the command hold, failing health
  checks or live connection, failing notifications and an unfinished setup guide) with what it
  means, what ovenbird does and the actions that fit, a calm all-good state when nothing is
  wrong, the connections line, the mode card and the health details; then the range bar, the
  timeline and the tabs Alarms (default), Holds, Commands and Audit. Commands and Audit show as
  tabs only in expert view; their URLs work either way. A link straight to another tab scrolls
  its tab strip into view once.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import ModeCard from '$components/system/ModeCard.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import { DOWNLOAD_PREFIX } from '$lib/core/brand';
  import { fetchAlarms, fetchAudit, fetchCommands, isForbidden, isMissing } from '$lib/core/api';
  import AlarmList from '$components/activity/AlarmList.svelte';
  import AuditTable from '$components/activity/AuditTable.svelte';
  import CommandTable from '$components/activity/CommandTable.svelte';
  import DownloadCsv from '$components/activity/DownloadCsv.svelte';
  import EmptyState from '$ui/EmptyState.svelte';
  import HoldCard from '$components/hold/HoldCard.svelte';
  import MonitorTable from '$components/activity/MonitorTable.svelte';
  import BulletBar from '$components/charts/BulletBar.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';
  import Tabs from '$ui/Tabs.svelte';
  import Why from '$ui/Why.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { modeView } from '$lib/core/mode';
  import { role } from '$lib/core/role.svelte';
  import ActivityTimeline from '$components/activity/ActivityTimeline.svelte';
  import {
    groupCommands,
    holdsTable,
    pairJournal,
    type JournalPair,
  } from '$lib/activity/commandGroups';
  import { onMount, tick } from 'svelte';
  import { holdIncidentText } from '$lib/activity/serviceText';
  import { auditDetail } from '$lib/activity/audit';
  import { formatDateTime, formatDuration, formatNumber } from '$lib/core/format';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { router, STATUS_TABS, tabHash, tabOf, type StatusTab } from '$lib/core/router.svelte';
  import { settings, t, tc, tOpt } from '$lib/core/settings.svelte';
  import type { AlarmEvent, AuditEvent, CommandEvent } from '$lib/core/types';
  import Health from './Health.svelte';
  import Details from '$ui/Details.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import HeishaMonCard from '$components/status/HeishaMonCard.svelte';
  import ProblemCard from '$components/status/ProblemCard.svelte';
  import RollbackDialog from '$components/settings/RollbackDialog.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { fieldHash } from '$lib/settings/sections';
  import { notifyHealth } from '$lib/notify/notifyHealth.svelte';
  import { setupProgress } from '$lib/setup/progress.svelte';
  import {
    countedProblems,
    deriveProblems,
    headline,
    holdFact,
    undoTarget,
  } from '$lib/status/problems';
  import { problemTitle } from '$lib/status/problemTitle';
  import { buildHash } from '$lib/core/router.svelte';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  const TAB_ICON = { alarms: 'bell', holds: 'pause', commands: 'bolt', audit: 'eye' } as const;
  const EXPERT_TABS: readonly StatusTab[] = ['commands', 'audit'];

  const active = $derived(tabOf(STATUS_TABS, router.location.sub));
  const mode = $derived(modeView(ctl.control, ctl.decision, ctl.config).key);

  $effect(() => setupProgress.watch(ctl, live));
  $effect(() => setupProgress.settle());
  $effect(() => {
    void ctl.config?.version;
    void live.configVersion;
    void setupProgress.refreshVersions();
  });
  $effect(() => {
    void cfg.loadSchema();
  });

  const adapterHold = $derived(ctl.control?.adapter ?? null);
  const problems = $derived(
    deriveProblems({
      alarms: ctl.control?.alarms ?? [],
      hold: holdFact(adapterHold),
      checks: live.health?.checks ?? null,
      liveLost: live.lost,
      notifyFailing: notifyHealth.failing,
      mode,
      setup: setupProgress.problemSummary,
    }),
  );
  const headlineKind = $derived(headline(problems, mode));
  const counted = $derived(countedProblems(problems));
  const headlineText = $derived(
    headlineKind === 'one'
      ? t('statusHeadOne', { what: problemTitle(counted[0]!) })
      : headlineKind === 'many'
        ? t('statusHeadMany', { n: counted.length })
        : t(`statusHead_${headlineKind}` as 'statusHead_allGood'),
  );
  const headlineTone = $derived(
    counted.some((problem) => problem.severity === 'critical')
      ? 'stopped'
      : counted.length > 0
        ? 'limited'
        : headlineKind === 'allGood'
          ? 'ok'
          : 'unknown',
  );
  const undo = $derived(undoTarget(setupProgress.versions, live.clock));
  let rollingBack = $state<number | null>(null);
  let undone = $state<number | null>(null);

  function fieldLink(field: string | null): string | null {
    return field ? fieldHash(cfg.schema, field) : null;
  }

  function rolledBack(): void {
    undone = rollingBack;
    rollingBack = null;
    void setupProgress.refreshVersions();
  }

  const GOOD_STATES = new Set(['connected', 'alive', 'ok']);
  type Tone = 'good' | 'neutral' | 'warn' | 'bad';
  function checkTone(state: string | undefined): Tone {
    if (state === undefined) return 'neutral';
    if (GOOD_STATES.has(state)) return 'good';
    if (state === 'disabled') return 'neutral';
    return ['info', 'warning', 'starting', 'stale'].includes(state) ? 'warn' : 'bad';
  }
  const verdict = $derived(notifyHealth.verdict);
  const connections = $derived.by(() => {
    const checks = live.health?.checks;
    const pump = checks
      ? checks.heishamon === 'alive' && checks.mqtt === 'connected'
        ? 'good'
        : 'bad'
      : 'neutral';
    const notify: Tone =
      verdict === null
        ? 'neutral'
        : verdict.failing
          ? 'bad'
          : verdict.key === 'notifyVerdictOff'
            ? 'neutral'
            : verdict.key === 'notifyVerdictUntested'
              ? 'warn'
              : 'good';
    return [
      {
        id: 'pump',
        tone: pump as Tone,
        text: t(pump === 'good' ? 'connUp' : pump === 'bad' ? 'connDown' : 'connUnknown'),
        href: buildHash('settings', ['connections']),
      },
      {
        id: 'ha',
        tone: checkTone(checks?.ha),
        text: checks ? tc('state_', checks.ha) : t('connUnknown'),
        href: buildHash('settings', ['connections']),
      },
      {
        id: 'weather',
        tone: checkTone(checks?.weather),
        text: checks ? tc('state_', checks.weather) : t('connUnknown'),
        href: buildHash('settings', ['house']),
      },
      {
        id: 'notify',
        tone: notify,
        text: t(
          verdict === null
            ? 'connUnknown'
            : verdict.failing
              ? 'connNotifyFailing'
              : verdict.key === 'notifyVerdictOff'
                ? 'connNotifyOff'
                : verdict.key === 'notifyVerdictUntested'
                  ? 'connNotifyUntested'
                  : 'connUp',
        ),
        href: buildHash('settings', ['alerts']),
      },
    ];
  });
  const CONN_ICON = { good: 'check', neutral: 'minus', warn: 'warning', bad: 'critical' } as const;

  let tabStrip = $state<HTMLElement | null>(null);
  onMount(() => {
    if (active === STATUS_TABS[0]) return;
    void tick().then(() => tabStrip?.scrollIntoView?.({ block: 'start' }));
  });
  const items = $derived(
    STATUS_TABS.filter(
      (tab) => settings.expert || tab === active || !EXPERT_TABS.includes(tab),
    ).map((tab) => ({
      id: tab,
      label: t(`tab_${tab}`),
      href: tabHash('status', STATUS_TABS, tab),
      icon: TAB_ICON[tab],
      count:
        tab === 'alarms'
          ? (ctl.control?.alarms.length ?? 0)
          : tab === 'holds' && ctl.control?.adapter?.hold
            ? 1
            : 0,
    })),
  );

  const RANGES = ['24h', '7d', 'custom'] as const;
  type RangeKind = (typeof RANGES)[number];
  const HOUR_MS = 3_600_000;
  let rangeKind = $state<RangeKind>('24h');
  let customFrom = $state('');
  let customTo = $state('');
  const presetTo = $derived(Math.round(live.clock / 60_000) * 60_000);
  const customWindow = $derived.by(() => {
    const from = Date.parse(customFrom);
    const to = Date.parse(customTo);
    return Number.isFinite(from) && Number.isFinite(to) && from < to ? { from, to } : null;
  });
  const windowTo = $derived(rangeKind === 'custom' && customWindow ? customWindow.to : presetTo);
  const windowFrom = $derived(
    rangeKind === 'custom' && customWindow
      ? customWindow.from
      : windowTo - (rangeKind === '7d' ? 7 * 24 : 24) * HOUR_MS,
  );
  const rangeOptions = $derived(
    RANGES.map((kind) => ({
      value: kind,
      label: t(`activityRange_${kind}`),
      testid: `activity-range-${kind}`,
    })),
  );
  const rangeInvalid = $derived(rangeKind === 'custom' && customWindow === null);
  const windowQuery = $derived(
    `from=${encodeURIComponent(new Date(windowFrom).toISOString())}&to=${encodeURIComponent(new Date(windowTo).toISOString())}`,
  );

  function localInput(ms: number): string {
    const d = new Date(ms);
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function pickRange(kind: RangeKind): void {
    if (kind === 'custom' && rangeKind !== 'custom') {
      customFrom = localInput(windowFrom);
      customTo = localInput(windowTo);
    }
    rangeKind = kind;
  }

  let events = $state<AlarmEvent[]>([]);
  let commands = $state<CommandEvent[]>([]);
  let audit = $state<AuditEvent[]>([]);
  let auditState = $state<'loading' | 'ok' | 'missing' | 'forbidden' | 'failed'>('loading');
  let journalError = $state(false);

  $effect(() => {
    void live.decisionSeq;
    const from = new Date(windowFrom);
    const to = new Date(windowTo);
    const controller = new AbortController();
    Promise.all([
      fetchAlarms({ from, to }, controller.signal),
      fetchCommands({ from, to }, controller.signal),
    ])
      .then(([alarms, journal]) => {
        events = alarms.events;
        commands = journal.commands;
        journalError = false;
      })
      .catch(() => {
        if (!controller.signal.aborted) journalError = true;
      });
    return () => controller.abort();
  });

  $effect(() => {
    void live.decisionSeq;
    if (role.admin === false) {
      audit = [];
      auditState = 'forbidden';
      return;
    }
    const from = new Date(windowFrom);
    const to = new Date(windowTo);
    const controller = new AbortController();
    fetchAudit({ from, to, limit: 200 }, controller.signal)
      .then((response) => {
        audit = response.events;
        auditState = 'ok';
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        audit = [];
        auditState = isMissing(error) ? 'missing' : isForbidden(error) ? 'forbidden' : 'failed';
      });
    return () => controller.abort();
  });

  const auditWords = {
    version: (n: number) => t('auditVersion', { n }),
    rollbackTo: (n: number) => t('auditRollbackTo', { n }),
    field: (id: string) => tOpt(`cfg.${id}.label`) ?? id,
    bool: (value: boolean) => (value ? t('on') : t('off')),
    number: (value: number) => formatNumber(value, 2, settings.language),
  };
  const configEvents = $derived(
    audit
      .filter((event) => event.action === 'config_apply' || event.action === 'config_rollback')
      .map((event) => {
        const detail = auditDetail(event, auditWords);
        const action = tc('audit_', event.action);
        return { at: Date.parse(event.at), text: detail ? `${action} · ${detail}` : action };
      }),
  );
  const kindName = (kind: string) => tOpt(`kind_${kind}`) ?? tOpt(`pumpSetting_${kind}`) ?? kind;
  const commandEvents = $derived(
    groupCommands(commands).map((group) => ({
      at: Date.parse(group.startedAt),
      text: [
        group.value === null
          ? kindName(group.kind)
          : `${kindName(group.kind)} ${formatNumber(group.value, 1, settings.language)}`,
        tc('cmd_', group.latest.status),
      ].join(' · '),
    })),
  );

  const control = $derived(ctl.control);
  const adapter = $derived(control?.adapter ?? null);
  const holdEvents = $derived(events.filter((event) => event.code === 'command_hold'));
  const journal = $derived(pairJournal(events.filter((event) => event.code !== 'command_hold')));
  const holdPairs = $derived(pairJournal(holdEvents));
  const openHold = $derived(holdPairs.find((pair) => pair.to === null) ?? null);
  const holdStarted = $derived(openHold?.from ?? null);
  const escalationH = $derived.by(() => {
    const value = ctl.config?.fields['command_escalation_hours']?.value;
    return typeof value === 'number' && value > 0 ? value : 12;
  });
  const budget = $derived(adapter?.budget ?? null);
  const ALWAYS_COUNTED = ['failed', 'retried'];
  const counters = $derived.by(() => {
    const raw = adapter?.counters ?? {};
    const shown = Object.entries(raw).filter(
      ([name, value]) => value > 0 || ALWAYS_COUNTED.includes(name),
    );
    for (const name of ALWAYS_COUNTED) if (!(name in raw) && adapter) shown.push([name, 0]);
    return shown;
  });

  function holdTitle(pair: JournalPair): string {
    return (
      holdIncidentText(
        pair.detail,
        (reason) => tc('holdWhy_', reason),
        (key, params) => tOpt(key, params),
      ) ?? pair.message
    );
  }

  const SEVERITY_ICON = { critical: 'critical', warning: 'warning', info: 'info' } as const;

  function span(pair: JournalPair): string {
    const from = formatDateTime(pair.from, settings.language);
    if (pair.to === null) return t('journalOpen', { from });
    if (pair.durationS === null) return from;
    return t('journalSpan', { from, duration: formatDuration(pair.durationS) });
  }
</script>

<h1>{t('statusTitle')}</h1>

<section class="overview" data-help="status.problems" aria-labelledby="status-headline">
  <div role="status" class="headline-wrap">
    <h2 id="status-headline" class="headline {headlineTone}" data-testid="status-headline">
      <Icon
        name={headlineTone === 'stopped'
          ? 'critical'
          : headlineTone === 'limited'
            ? 'warning'
            : 'check'}
        size={22}
      />
      <span>{headlineText}</span>
    </h2>
  </div>

  {#if undone !== null}
    <InlineMessage tone="ok" role="status" testid="status-undone"
      >{t('problemUndone', { version: undone })}</InlineMessage
    >
  {/if}

  {#if problems.length > 0}
    <ul class="problems" data-testid="status-problems">
      {#each problems as problem (problem.id)}
        <li>
          <ProblemCard
            {problem}
            {ctl}
            alarm={problem.kind === 'alarm'
              ? (ctl.control?.alarms.find((item) => item.code === problem.code) ?? null)
              : null}
            monitors={ctl.control?.safety?.monitors ?? []}
            hold={problem.kind === 'hold' && active !== 'holds'
              ? { startedAt: holdStarted, windowH: escalationH, detail: openHold?.detail ?? null }
              : null}
            setup={problem.kind === 'setup' ? setupProgress.problemSummary : null}
            {undo}
            onundo={undo ? () => (rollingBack = undo.to) : undefined}
            fieldLink={fieldLink(problem.field)}
          />
        </li>
      {/each}
    </ul>
  {:else}
    <EmptyState
      art="allQuiet"
      title={headlineText}
      text={t(headlineKind === 'allGood' ? 'statusAllGoodText' : 'statusQuietText')}
      testid="status-all-good"
    />
  {/if}
</section>

<nav class="connections" aria-label={t('statusConnections')} data-help="status.connections">
  <h2>{t('statusConnections')}</h2>
  <ul data-testid="status-connections">
    {#each connections as item (item.id)}
      <li>
        <a
          class="conn {item.tone}"
          href={item.href}
          data-testid="conn-{item.id}"
          data-tone={item.tone}
        >
          <Icon name={CONN_ICON[item.tone]} size={16} />
          <span class="name">{t(`conn_${item.id}` as 'conn_pump')}</span>
          <span class="state">{item.text}</span>
        </a>
      </li>
    {/each}
  </ul>
</nav>

<div class="grid top">
  <div class="span-12" data-help="status.mode"><ModeCard {ctl} {live} /></div>
</div>

<div class="grid top">
  <div class="span-12"><HeishaMonCard {live} /></div>
</div>

<Details summary={t('statusHealthDetails')} id="status-health" testid="status-health-details">
  <Health {live} />
  <p class="caption"><a href={buildHash('advanced', ['health'])}>{t('statusHealthMore')}</a></p>
</Details>

{#if rollingBack !== null && cfg.schema && ctl.config}
  <RollbackDialog
    version={rollingBack}
    {ctl}
    schema={cfg.schema}
    config={ctl.config}
    ondone={rolledBack}
    onclose={() => (rollingBack = null)}
  />
{/if}

<div class="range-bar" data-testid="activity-range" data-help="status.range">
  <Segmented
    options={rangeOptions}
    value={rangeKind}
    onchange={pickRange}
    label={t('activityRangeLabel')}
    appearance="joined"
  />
  {#if rangeKind === 'custom'}
    <div class="custom">
      <label>
        <span>{t('activityRangeFrom')}</span>
        <TextInput
          block={false}
          type="datetime-local"
          bind:value={customFrom}
          aria-invalid={rangeInvalid}
          data-testid="activity-range-from"
        />
      </label>
      <label>
        <span>{t('activityRangeTo')}</span>
        <TextInput
          block={false}
          type="datetime-local"
          bind:value={customTo}
          aria-invalid={rangeInvalid}
          data-testid="activity-range-to"
        />
      </label>
    </div>
    {#if rangeInvalid}<p class="err" role="alert">{t('activityRangeInvalid')}</p>{/if}
  {/if}
</div>

<ActivityTimeline
  from={windowFrom}
  to={windowTo}
  alarms={journal}
  holds={holdPairs}
  {configEvents}
  {commandEvents}
  help="status.timeline"
/>

<div class="tab-strip" bind:this={tabStrip}>
  <Tabs {items} {active} label={t('statusTabs')} />
</div>

{#snippet pairList(pairs: JournalPair[], named: boolean, testid: string)}
  <ul class="events" data-testid={testid}>
    {#each pairs as pair (pair.id)}
      <li class="sev-{pair.severity}">
        <Icon name={SEVERITY_ICON[pair.severity]} size={16} />
        <div class="text">
          <strong>{named ? tc('alarm_', pair.code) : holdTitle(pair)}</strong>
          <span class="caption">
            {span(pair)}
            {#if !named && pair.message}
              <Why title={t('serviceMessage')} label={t('whyButton')} width="22rem">
                <p class="raw">{pair.message}</p>
              </Why>
            {/if}
          </span>
        </div>
        <Pill tone={pair.endEvent === null ? 'warn' : 'good'}>
          {pair.endEvent === null ? t('journalActive') : tc('event_', pair.endEvent)}
        </Pill>
      </li>
    {/each}
  </ul>
{/snippet}

{#if active === 'alarms'}
  <div class="stack">
    <Card bare data-testid="alarms-active" data-help="status.active" aria-labelledby="active-title">
      <h2 id="active-title">{t('alarmsActive')}</h2>
      {#if control && control.alarms.length === 0}
        <EmptyState
          art="allQuiet"
          title={t('alarmsNone')}
          text={t('alarmsNoneText')}
          testid="no-alarms"
        />
      {:else}
        <AlarmList alarms={control?.alarms ?? []} monitors={control?.safety?.monitors ?? []} />
      {/if}
    </Card>

    <Card
      bare
      data-testid="alarms-monitors"
      data-help="status.monitors"
      aria-labelledby="monitors-title"
    >
      <h2 id="monitors-title">{t('monitorsTitle')}</h2>
      {#if control?.safety}
        <p class="muted level">
          {t('monitorsLevel', {
            level: tc('severity_', control.safety.level === 'ok' ? 'ok' : control.safety.level),
          })}
        </p>
        <MonitorTable monitors={control.safety.monitors} />
      {:else}
        <p class="muted">{t('noControl')}</p>
      {/if}
    </Card>

    <Card
      bare
      data-testid="alarms-journal"
      data-help="status.journal"
      aria-labelledby="journal-title"
    >
      <div class="card-head">
        <h2 id="journal-title">{t('journalTitle')}</h2>
        <DownloadCsv
          path={`api/v1/alarms?${windowQuery}`}
          name={`${DOWNLOAD_PREFIX}alarms.csv`}
          label={t('csvAlarms')}
          testid="csv-alarms"
        />
      </div>
      {#if journalError}
        <p class="muted">{t('journalError')}</p>
      {:else if journal.length === 0}
        <p class="muted">{t('journalEmpty')}</p>
      {:else}
        {@render pairList(journal, true, 'journal-list')}
      {/if}
    </Card>
  </div>
{:else if active === 'holds'}
  <div class="stack">
    <Card
      bare
      data-testid="holds-current"
      data-help="status/holds.current"
      aria-labelledby="hold-title"
    >
      <h2 id="hold-title">{t('holdTitle')}</h2>
      <HoldCard
        {adapter}
        admin={ctl.admin}
        startedAt={holdStarted}
        windowH={escalationH}
        detail={openHold?.detail ?? null}
        onrelease={(reason) => ctl.release(reason)}
      />
    </Card>

    <Card
      bare
      data-testid="holds-incidents"
      data-help="status/holds.history"
      aria-labelledby="incidents-title"
    >
      <div class="card-head">
        <h2 id="incidents-title">{t('incidentsTitle')}</h2>
        {#if holdPairs.length > 0}
          <DownloadCsv
            table={() => holdsTable(holdPairs)}
            name={`${DOWNLOAD_PREFIX}holds.csv`}
            label={t('csvHolds')}
            testid="csv-holds"
          />
        {/if}
      </div>
      {#if holdPairs.length === 0}
        <p class="muted">{t('incidentsEmpty')}</p>
      {:else}
        {@render pairList(holdPairs, false, 'hold-history')}
      {/if}
    </Card>
  </div>
{:else if active === 'commands'}
  <div class="stack">
    <Card
      bare
      data-testid="commands-budget"
      data-help="status/commands.budget"
      aria-labelledby="budget-title"
    >
      <h2 id="budget-title">{t('budgetTitle')}</h2>
      {#if budget}
        <BulletBar
          label={t('budgetTitle')}
          value={budget.used}
          limit={budget.limit}
          warn={budget.limit - budget.safety_reserve}
          digits={0}
          min={0}
          showLabel={false}
          summary={t('budgetUsed', { used: budget.used, limit: budget.limit })}
        />
        <p class="budget">
          <strong>{t('budgetUsed', { used: budget.used, limit: budget.limit })}</strong>
          <span class="muted">{t('budgetReserve', { n: budget.safety_reserve })}</span>
        </p>
        {#if counters.length > 0}
          <h3 class="counters-title" id="counters-title">{t('countersTitle')}</h3>
          <ul class="chips" aria-labelledby="counters-title" data-testid="command-counters">
            {#each counters as [name, value] (name)}
              <li class="chip-static" data-counter={name}>
                {tc('counter_', name)} <strong>{value}</strong>
              </li>
            {/each}
          </ul>
        {/if}
      {:else}
        <p class="muted">{t('noAdapter')}</p>
      {/if}
    </Card>

    <Card
      bare
      data-testid="commands-journal"
      data-help="status/commands.journal"
      aria-labelledby="commands-title"
    >
      <div class="card-head">
        <h2 id="commands-title">{t('commandsTitle')}</h2>
        <DownloadCsv
          path={`api/v1/commands?${windowQuery}`}
          name={`${DOWNLOAD_PREFIX}commands.csv`}
          label={t('csvCommands')}
          testid="csv-commands"
        />
      </div>
      {#if journalError}
        <p class="muted">{t('journalError')}</p>
      {:else}
        <CommandTable {commands} />
      {/if}
    </Card>
  </div>
{:else}
  <Card bare data-testid="audit-card" data-help="status/audit.trail" aria-labelledby="audit-title">
    <div class="card-head">
      <h2 id="audit-title">{t('auditTitle')}</h2>
      {#if auditState === 'ok'}
        <DownloadCsv
          path={`api/v1/audit?${windowQuery}`}
          name={`${DOWNLOAD_PREFIX}audit.csv`}
          label={t('csvAudit')}
          testid="csv-audit"
        />
      {/if}
    </div>
    {#if auditState === 'loading'}
      <p class="muted">{t('loading')}</p>
    {:else if auditState === 'missing'}
      <p class="muted" data-testid="audit-missing">{t('auditMissing')}</p>
    {:else if auditState === 'forbidden'}
      <p class="muted" data-testid="audit-forbidden">{t('auditForbidden')}</p>
    {:else if auditState === 'failed'}
      <p class="muted">{t('auditFailed')}</p>
    {:else}
      <AuditTable events={audit} />
    {/if}
  </Card>
{/if}

<style>
  .top {
    margin-bottom: var(--space-4);
  }
  .overview {
    display: grid;
    gap: var(--space-3);
    margin-bottom: var(--space-4);
  }
  .headline-wrap {
    display: contents;
  }
  .headline {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    margin: 0;
    font-size: var(--fs-emph);
    font-weight: var(--fw-semibold);
  }
  .headline.ok {
    color: var(--status-ok);
  }
  .headline.limited {
    color: var(--status-limited);
  }
  .headline.stopped {
    color: var(--status-stopped);
  }
  .problems {
    display: grid;
    gap: var(--space-3);
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .connections {
    margin-bottom: var(--space-4);
  }
  .connections h2 {
    margin: 0 0 var(--space-2);
    font-size: var(--fs-body);
    color: var(--muted);
  }
  .connections ul {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .conn {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    min-height: var(--tap);
    padding: 0.15rem 0.7rem;
    border-radius: var(--radius-pill);
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text);
    text-decoration: none;
    font-size: var(--fs-body);
  }
  .conn:hover .name {
    text-decoration: underline;
  }
  .conn.good :global(.icon) {
    color: var(--status-ok);
  }
  .conn.warn :global(.icon) {
    color: var(--status-limited);
  }
  .conn.bad :global(.icon) {
    color: var(--status-stopped);
  }
  .conn .name {
    font-weight: var(--fw-semibold);
  }
  .conn .state {
    color: var(--muted);
  }
  .tab-strip {
    scroll-margin-top: var(--space-2);
  }
  .card-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2) var(--space-3);
    margin-bottom: var(--space-2);
  }
  .card-head h2 {
    margin: 0;
  }
  .range-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: var(--space-2) var(--space-3);
    margin-bottom: var(--space-3);
  }
  .custom {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-3);
  }
  .custom label {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    font-size: var(--fs-caption);
    color: var(--muted);
  }
  .err {
    flex-basis: 100%;
    margin: 0;
    color: var(--err-text);
  }
  .counters-title {
    margin: var(--space-3) 0 0;
    font-size: var(--fs-body);
    color: var(--muted);
    font-weight: var(--fw-semibold);
  }
  .counters-title + .chips {
    margin-top: var(--space-2);
  }
  h2 {
    margin: 0 0 var(--space-2);
    font-size: var(--fs-heading-section);
  }
  .level {
    margin: 0 0 var(--space-2);
  }
  .events {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .events li {
    display: flex;
    gap: var(--space-3);
    align-items: center;
    padding: var(--space-2) 0;
    border-bottom: 1px solid var(--border);
  }
  .events li:last-child {
    border-bottom: none;
  }
  .events .text {
    display: grid;
    flex: 1;
    min-width: 0;
  }
  .raw {
    margin: 0;
    overflow-wrap: anywhere;
  }
  .sev-critical :global(.icon) {
    color: var(--status-stopped);
  }
  .sev-warning :global(.icon) {
    color: var(--status-limited);
  }
  .sev-info :global(.icon) {
    color: var(--status-manual);
  }
  .budget {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    margin: var(--space-2) 0 0;
  }
  .chips {
    list-style: none;
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin: var(--space-3) 0 0;
    padding: 0;
  }
  .chip-static {
    padding: 0.15rem 0.6rem;
    border-radius: var(--radius-pill);
    background: var(--surface-2);
    border: 1px solid var(--border);
    font-size: var(--fs-body);
  }
</style>
