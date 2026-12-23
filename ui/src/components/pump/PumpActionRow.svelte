<!--
  PumpActionRow: one one-shot pump action of pro mode (force defrost, error reset). Run… opens a
  dialog with a plain warning and a checkbox to confirm; only then is the action sent. The row
  shows why it is not available now, the progress of a request and the last request.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Checkbox from '$ui/Checkbox.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Modal from '$ui/Modal.svelte';
  import Why from '$ui/Why.svelte';
  import { ApiError, pumpRefusal } from '$lib/core/api';
  import { actorText } from '$lib/activity/audit';
  import { formatDateTime } from '$lib/core/format';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';
  import type { PumpActionInfo } from '$lib/core/types';
  import CommandProgress from './CommandProgress.svelte';

  interface Props {
    action: PumpActionInfo;
    error: string | null;
    admin: boolean | null;
    onrun: (id: string) => Promise<void>;
  }

  let { action, error: pumpError, admin, onrun }: Props = $props();

  const FINISHED = ['verified', 'failed', 'refused', 'dropped'];
  const locale = $derived(settings.language);
  const name = $derived(tOpt(`pumpAction_${action.id}`) ?? action.id);
  const text = $derived(
    t(`pumpActionText_${action.id}` as 'pumpActionText_force_defrost', { error: pumpError ?? '–' }),
  );
  const done = $derived(
    t(`pumpActionDone_${action.id}` as 'pumpActionDone_force_defrost', {
      minutes: Math.round(action.timeout_s / 60),
    }),
  );
  const reason = $derived(
    action.refusal ? (tOpt(`pumpRefusal_${action.refusal.code}`) ?? action.refusal.message) : null,
  );

  let open = $state(false);
  let understood = $state(false);
  let busy = $state(false);
  let failure = $state<string | null>(null);
  let submitted = $state(false);
  let before = $state<string | null>(null);

  const status = $derived<string | null>(
    !submitted
      ? null
      : action.last && action.last.at !== before
        ? (action.last.status ?? 'queued')
        : 'queued',
  );
  const finished = $derived(submitted && status !== null && FINISHED.includes(status));

  function start(): void {
    understood = false;
    failure = null;
    open = true;
  }

  function refusalText(caught: ApiError): string {
    const refused = pumpRefusal(caught);
    const known = refused ? tOpt(`pumpRefusal_${refused.code}`) : undefined;
    if (known) return known;
    if (caught.status === 409) return t('pumpErr409');
    if (caught.status === 401) return t('actionUnauthorized');
    if (caught.status === 403) return t('actionForbidden');
    return t('actionFailed');
  }

  async function confirm(): Promise<void> {
    if (!understood) return;
    busy = true;
    failure = null;
    try {
      before = action.last?.at ?? null;
      await onrun(action.id);
      submitted = true;
      open = false;
    } catch (caught) {
      failure = caught instanceof ApiError ? refusalText(caught) : t('actionFailed');
    }
    busy = false;
  }
</script>

<div
  class="row"
  data-testid="pump-action-{action.id}"
  data-help="pump.pro-{action.id.replaceAll('_', '-')}"
>
  <div class="name">
    <strong>{name}</strong>
    <Why title={name} testid="pump-action-why-{action.id}">
      <p>{text}</p>
      <p>{done}</p>
      <p class="muted">{t('pumpSignal')}: <code>{action.signal}</code></p>
    </Why>
  </div>
  {#if admin !== false}
    <div class="actions">
      <Button
        onclick={start}
        disabled={!action.available || busy}
        title={reason ?? undefined}
        data-testid="pump-action-run-{action.id}"
      >
        {t('pumpActionRun')}
      </Button>
    </div>
  {/if}
  {#if admin === false}
    <p class="note muted">{t('pumpNotAdmin')}</p>
  {:else if reason}
    <p class="note muted" data-testid="pump-action-refusal-{action.id}">
      {t('pumpRefused', { reason })}
    </p>
  {/if}
  {#if submitted}
    <div class="status" data-testid="pump-action-status-{action.id}">
      <CommandProgress {status} />
      {#if finished}
        <Button variant="link" class="pump-link" onclick={() => (submitted = false)}
          >{t('pumpDismiss')}</Button
        >
      {/if}
    </div>
  {:else if action.last}
    <p class="note muted" data-testid="pump-action-last-{action.id}">
      {t('pumpActionLast', {
        at: formatDateTime(action.last.at, locale),
        by: actorText(action.last.by),
        status: action.last.status
          ? (tOpt(`cmd_${action.last.status}`) ?? action.last.status)
          : t('pumpStatusUnknown'),
      })}
    </p>
  {/if}
</div>

{#if open}
  <Modal
    title={t('pumpActionConfirmTitle', { name })}
    onclose={() => (open = false)}
    testid="pump-action-dialog"
  >
    <InlineMessage tone="warn" icon size="md" testid="pump-action-warning">{text}</InlineMessage>
    <p>{done}</p>
    <Checkbox
      bind:checked={understood}
      label={t('pumpActionConfirmCheck')}
      data-testid="pump-action-understood"
    />
    {#if failure}<InlineMessage tone="error" testid="pump-action-error">{failure}</InlineMessage
      >{/if}
    {#snippet footer()}
      <Button onclick={() => (open = false)}>{t('cancel')}</Button>
      <Button
        type="button"
        variant="primary"
        disabled={!understood || busy}
        onclick={confirm}
        data-testid="pump-action-confirm"
      >
        {t('pumpActionSend')}
      </Button>
    {/snippet}
  </Modal>
{/if}

<style>
  .row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: var(--space-1) var(--space-4);
    align-items: center;
    padding: var(--space-2) 0;
    border-bottom: 1px solid var(--border);
  }
  .row:last-child {
    border-bottom: 0;
  }
  .name {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-width: 0;
  }
  .note,
  .status {
    grid-column: 1 / -1;
    margin: 0;
    font-size: var(--fs-body);
  }
  .status {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
  }
</style>
