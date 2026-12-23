<!--
  CopyButton: copies a text to the clipboard and says so. `text` is only read when pressed.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import { t } from '$lib/core/settings.svelte';

  interface Props {
    text: string;
    label?: string;
    testid?: string;
  }

  let { text, label, testid = 'copy' }: Props = $props();

  let state = $state<'idle' | 'copied' | 'failed'>('idle');

  async function copy(): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      state = 'copied';
    } catch {
      state = 'failed';
    }
  }
</script>

<span class="copy">
  <Button size="sm" icon="copy" onclick={copy} aria-label={label} data-testid={testid}>
    {t('accCopy')}
  </Button>
  <span class="note muted" role="status" data-testid="{testid}-state">
    {#if state === 'copied'}{t('accCopied')}{:else if state === 'failed'}{t('accCopyFailed')}{/if}
  </span>
</span>

<style>
  .copy {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    flex-wrap: wrap;
  }
</style>
