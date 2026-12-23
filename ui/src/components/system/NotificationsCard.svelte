<!--
  NotificationsCard: whether alerts reach anyone when no page is open. One verdict line on top,
  then each configured channel (ntfy, Telegram, Home Assistant) with its state (working, failing
  with the error the service redacted, not tested yet), server and target, last alert and, after
  "Send test", the result on that channel; the external watchdog ping (optional) and "Send test"
  (operate role). Without a channel the card says so and links to Settings → Alerts. A
  service older than the channels reports only ntfy: it shows as one channel.
  The channels and the watchdog are set in Settings → Alerts (or locked by the environment).

  Props: status (NotificationStatus; null when the service does not offer it, undefined while
  loading), failed (the last load failed), ontest() -> null or the failure (kind, seconds to wait
  after a 429), settingsLink (false on the Alerts section itself, which needs no link to itself).
-->
<script lang="ts">
  import ActionRow from '$ui/ActionRow.svelte';
  import Button from '$ui/Button.svelte';
  import type { NotificationStatus } from '$lib/system/about';
  import type { FailureKind } from '$lib/core/api';
  import type { TestFailure } from '$lib/notify/notify';
  import { formatDateTime } from '$lib/core/format';
  import {
    anyConfigured,
    channelRows,
    haWaitingService,
    notifyVerdict,
    type ChannelRow,
  } from '$lib/notify/notify';
  import { buildHash } from '$lib/core/router.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';

  interface Props {
    status: NotificationStatus | null | undefined;
    failed?: boolean;
    ontest: () => Promise<TestFailure | null>;
    settingsLink?: boolean;
  }

  let { status, failed = false, ontest, settingsLink = true }: Props = $props();

  let busy = $state(false);
  let outcome = $state<'sent' | 'failed' | FailureKind | null>(null);
  let retryS = $state<number | null>(null);

  const when = (iso: string | null | undefined) =>
    iso ? formatDateTime(iso, settings.language) : '–';

  const verdict = $derived(notifyVerdict(status));
  const rows = $derived(status ? channelRows(status) : []);
  const configured = $derived(status ? anyConfigured(status) : false);
  const waitingService = $derived(status ? haWaitingService(status) : null);
  const stateTone = { working: 'good', failing: 'bad', untested: 'neutral' } as const;

  function where(row: ChannelRow): string {
    const parts: string[] = [];
    if (row.server) parts.push(t('notifyConfiguredAt', { server: row.server }));
    if (row.target)
      parts.push(
        t(row.name === 'telegram' ? 'notifyTargetChat' : 'notifyTargetService', {
          target: row.target,
        }),
      );
    return parts.join(' · ');
  }

  function failureText(row: ChannelRow): string {
    const parts: string[] = [];
    if (row.failuresInRow > 0) parts.push(`${t('notifyChannelFailed', { n: row.failuresInRow })}.`);
    if (row.lastError) parts.push(t('notifyChannelError', { error: row.lastError.error }));
    return parts.join(' ');
  }

  async function test(): Promise<void> {
    busy = true;
    outcome = null;
    const failure = await ontest();
    busy = false;
    if (failure !== null) {
      outcome = failure.kind;
      retryS = failure.retryS;
      return;
    }
    outcome = status?.ntfy.last_test?.ok === false ? 'failed' : 'sent';
  }

  const outcomeText = $derived.by(() => {
    switch (outcome) {
      case null:
        return null;
      case 'sent':
        return t('notifyTestSent');
      case 'failed':
        return t('notifyTestFailed', {
          error: status?.ntfy.last_test?.error ?? '–',
        });
      case 'conflict':
        return t('notifyTestNotConfigured');
      case 'forbidden':
      case 'unauthorized':
        return t('notifyTestForbidden');
      case 'missing':
        return t('notifyMissing');
      case 'rate_limited':
        return retryS === null ? t('notifyTestRateNoTime') : t('notifyTestRate', { s: retryS });
      default:
        return t('actionFailed');
    }
  });
</script>

<Card title={t('notifyTitle')} icon="bell" testid="notify-card" help="system.notifications">
  {#snippet actions()}
    <Why title={t('notifyTitle')}><p>{t('notifyCardWhy')}</p></Why>
  {/snippet}
  {#if status === undefined}
    <p class="muted">{failed ? t('systemLoadFailed') : t('loading')}</p>
  {:else if status === null}
    <p class="muted" data-testid="notify-missing">{t('notifyMissing')}</p>
  {:else}
    {#if verdict}
      <p class="verdict" data-testid="notify-verdict" data-tone={verdict.tone}>
        <Pill tone={verdict.tone} icon={verdict.tone === 'good' ? 'check' : 'warning'}>
          {t(
            verdict.tone === 'good'
              ? 'notifyOk'
              : verdict.tone === 'warn'
                ? 'notifyWarn'
                : 'notifyBad',
          )}
        </Pill>
        <span>{t(verdict.key)}</span>
      </p>
    {/if}

    {#if rows.length > 0}
      <ul class="channels" data-testid="notify-channels">
        {#each rows as row (row.name)}
          <li class="channel" data-testid="notify-channel-{row.name}" data-state={row.state}>
            <div class="head">
              <strong>{t(`notifyChannel_${row.name}` as 'notifyChannel_ntfy')}</strong>
              <Pill
                tone={stateTone[row.state]}
                icon={row.state === 'working'
                  ? 'check'
                  : row.state === 'failing'
                    ? 'warning'
                    : undefined}
                testid="notify-channel-{row.name}-state"
              >
                {t(`notifyState_${row.state}` as 'notifyState_working')}
              </Pill>
            </div>
            {#if where(row)}<p class="muted line">{where(row)}</p>{/if}
            <p class="line" data-testid="notify-channel-{row.name}-sent">
              {#if row.lastSent}
                {t('notifyChannelLastSent', { when: when(row.lastSent.at) })}
                <span class="muted">· {row.lastSent.title}</span>
              {:else}
                <span class="muted">{t('notifyChannelNoAlert')}</span>
              {/if}
            </p>
            {#if row.state === 'failing'}
              <p class="line err-text" data-testid="notify-channel-{row.name}-error">
                {failureText(row)}
              </p>
            {/if}
            {#if row.test}
              <p
                class="line"
                class:err-text={!row.test.ok}
                data-testid="notify-channel-{row.name}-test"
              >
                {row.test.ok
                  ? t('notifyChannelTestOk')
                  : t('notifyChannelTestBad', { error: row.test.error ?? '–' })}
              </p>
            {/if}
          </li>
        {/each}
      </ul>
    {:else if !configured}
      <p class="empty" data-testid="notify-none">
        {t('notifyNoChannel')}
        {#if settingsLink}
          <a href={buildHash('settings', ['alerts'])} data-testid="notify-settings-link"
            >{t('notifySettingsLink')}</a
          >
        {/if}
      </p>
    {/if}

    {#if waitingService}
      <p class="line" data-testid="notify-ha-waiting">
        {t('notifyHaWaiting', { service: waitingService })}
        <a href={buildHash('settings', ['connections'])}>{t('notifyHaWaitingLink')}</a>
      </p>
    {/if}

    <dl class="facts">
      {#if configured}
        <dt>{t('notifyLastTest')}</dt>
        <dd data-testid="notify-last-test">
          {#if status.ntfy.last_test}
            {when(status.ntfy.last_test.at)} ·
            {status.ntfy.last_test.ok ? t('notifyTestOk') : t('notifyTestBad')}
          {:else}
            {t('notifyNever')}
          {/if}
        </dd>
        {#if status.health?.state === 'failing' && status.health.reason}
          <dt>{t('notifyDelivery')}</dt>
          <dd class="err-text" data-testid="notify-delivery">
            {status.health.reason}{#if status.health.pending?.length}
              <span class="block muted"
                >{t('notifyPending', { n: status.health.pending.length })}</span
              >{/if}
          </dd>
        {/if}
      {/if}
      <dt>{t('notifyDeadman')}</dt>
      <dd data-testid="notify-deadman">
        {#if status.deadman.configured}
          {status.deadman.healthy ? t('notifyDeadmanOk') : t('notifyDeadmanBad')}
          <span class="muted">
            · {t('notifyDeadmanAt', {
              server: status.deadman.server ?? '–',
              last: when(status.deadman.last_ok),
            })}</span
          >
          {#if !status.deadman.healthy && status.deadman.unhealthy_reason}
            <span class="block err-text">{status.deadman.unhealthy_reason}</span>
          {/if}
        {:else}
          {t('notifyDeadmanOff')}
        {/if}
      </dd>
    </dl>
    <ActionRow center loose class="notify-actions">
      <Button onclick={test} disabled={busy || !configured} data-testid="notify-test">
        <Icon name="bell" size={16} />{t('notifySendTest')}
      </Button>
      {#if outcomeText}
        <p
          class="outcome"
          class:bad={outcome !== 'sent'}
          role="status"
          data-testid="notify-test-outcome"
        >
          {outcomeText}
        </p>
      {/if}
    </ActionRow>
    {#if configured && settingsLink}
      <p class="caption muted">
        {t('notifyWhere')}
        <a href={buildHash('settings', ['alerts'])} data-testid="notify-settings-link"
          >{t('notifySettingsLink')}</a
        >
      </p>
    {/if}
  {/if}
</Card>

<style>
  p {
    margin: 0;
  }
  .verdict {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    margin-bottom: var(--space-3);
    font-weight: var(--fw-semibold);
  }
  .channels {
    list-style: none;
    margin: 0 0 var(--space-3);
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .channel {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    min-width: 0;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-1) var(--space-2);
  }
  .line {
    overflow-wrap: anywhere;
    font-size: var(--fs-caption);
  }
  .empty {
    margin-bottom: var(--space-3);
  }
  .facts {
    display: grid;
    grid-template-columns: minmax(7rem, max-content) minmax(0, 1fr);
    gap: var(--space-1) var(--space-3);
    margin: 0 0 var(--space-3);
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .block {
    display: block;
  }
  .err-text {
    color: var(--err-text);
  }
  :global(.notify-actions) {
    margin-bottom: var(--space-2);
  }
  .outcome {
    font-weight: var(--fw-semibold);
    color: var(--status-ok);
  }
  .outcome.bad {
    color: var(--err-text);
  }
  @container main (max-width: 30rem) {
    .facts {
      grid-template-columns: minmax(0, 1fr);
      gap: 0 var(--space-3);
    }
    dd {
      margin-bottom: var(--space-2);
    }
  }
</style>
