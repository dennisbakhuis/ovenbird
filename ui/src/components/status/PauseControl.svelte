<!--
  PauseControl: switch ovenbird off (pause) or, while paused, on again after a confirmation that
  names the first thing it will send. The same flow as the mode sheet; renders nothing when the
  mode allows neither.

  Props: ctl (ControlStore), testid (prefix of the button test ids).
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import {
    actionKey,
    classifyError,
    type ActionError,
    type ControlStore,
  } from '$lib/core/control.svelte';
  import { firstWriteText } from '$lib/core/controlText';
  import { modeView } from '$lib/core/mode';
  import PumpOffNotice from '$components/shell/PumpOffNotice.svelte';
  import { settings, t } from '$lib/core/settings.svelte';

  let { ctl, testid = 'problem' }: { ctl: ControlStore; testid?: string } = $props();

  const view = $derived(modeView(ctl.control, ctl.decision, ctl.config));
  const resumeText = $derived(firstWriteText(ctl.decision, settings.language));

  let confirming = $state(false);
  let busy = $state(false);
  let failure = $state<ActionError | null>(null);

  async function run(action: () => Promise<ActionError | null>): Promise<void> {
    busy = true;
    failure = null;
    try {
      failure = await action();
    } catch (error) {
      failure = classifyError(error);
    }
    busy = false;
    confirming = false;
  }
</script>

{#if view.canPause}
  <PumpOffNotice control={ctl.control} decision={ctl.decision} variant="warn" />
  <Button onclick={() => run(() => ctl.pause())} disabled={busy} data-testid="{testid}-pause">
    <Icon name="pause" size={16} />{t('pause')}
  </Button>
{:else if view.canResume}
  {#if confirming}
    <span class="confirm">
      <span>{t('resumeConfirm')}</span>
      <span>{resumeText}</span>
      <span class="row">
        <Button
          variant="primary"
          onclick={() => run(() => ctl.resume())}
          disabled={busy}
          data-testid="{testid}-resume-confirm"
        >
          {t('resume')}
        </Button>
        <Button onclick={() => (confirming = false)}>{t('cancel')}</Button>
      </span>
    </span>
  {:else}
    <Button onclick={() => (confirming = true)} disabled={busy} data-testid="{testid}-resume">
      <Icon name="play" size={16} />{t('resume')}
    </Button>
  {/if}
{/if}
{#if failure !== null}
  <InlineMessage tone="error">{t(actionKey(failure))}</InlineMessage>
{/if}

<style>
  .confirm {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
</style>
