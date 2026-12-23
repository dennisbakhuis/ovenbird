<!--
  NotifyTestButton: "Send test" for one notification channel, or "Send test ping" for the watchdog
  (`POST notifications/test` with that `channel`, operate role). It says what came back: arrived,
  failed with the service's redacted reason, not set up yet, not allowed, or wait (the test limit).
  The status after the test goes to `ontested`, so the Notifications card shows it as well.

  Props: channel (ntfy, telegram, home_assistant or deadman), disabled (nothing saved to test yet),
  ontested(status).
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import { failureKind, type FailureKind } from '$lib/core/api';
  import { t } from '$lib/core/settings.svelte';
  import { retryAfter } from '$lib/notify/notify';
  import {
    sendTestNotification,
    type NotificationStatus,
    type NotifyTest,
    type NotifyTestTarget,
  } from '$lib/system/about';

  interface Props {
    channel: NotifyTestTarget;
    disabled?: boolean;
    ontested?: (status: NotificationStatus) => void;
  }

  let { channel, disabled = false, ontested }: Props = $props();

  const ping = $derived(channel === 'deadman');

  let busy = $state(false);
  let result = $state<NotifyTest | null>(null);
  let failure = $state<FailureKind | null>(null);
  let retryS = $state<number | null>(null);

  async function test(): Promise<void> {
    busy = true;
    result = null;
    failure = null;
    try {
      const done = await sendTestNotification(channel);
      result = done.test;
      ontested?.(done.status);
    } catch (error) {
      failure = failureKind(error);
      retryS = retryAfter(error);
    } finally {
      busy = false;
    }
  }

  const text = $derived.by(() => {
    if (result) {
      if (result.ok) return ping ? t('notifyPingOk') : t('notifyChannelTestOk');
      const error = result.error ?? '–';
      return ping ? t('notifyPingBad', { error }) : t('notifyChannelTestBad', { error });
    }
    switch (failure) {
      case null:
        return null;
      case 'conflict':
        return t('notifyTestSaveFirst');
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
  const good = $derived(result?.ok === true);
</script>

<Button
  type="button"
  {busy}
  disabled={disabled || busy}
  onclick={test}
  data-testid="notify-{channel}-test"
>
  <Icon name="bell" size={16} />{ping ? t('notifySendPing') : t('notifySendTest')}
</Button>
{#if text}
  <p class="outcome" class:bad={!good} role="status" data-testid="notify-{channel}-test-outcome">
    {text}
  </p>
{/if}

<style>
  .outcome {
    margin: 0;
    font-weight: var(--fw-semibold);
    color: var(--status-ok);
    overflow-wrap: anywhere;
  }
  .outcome.bad {
    color: var(--err-text);
  }
</style>
