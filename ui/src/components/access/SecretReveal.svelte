<!--
  SecretReveal: a new key's secret, shown once. The parent owns the secret and drops it when this
  closes; nothing here stores it anywhere (no store, no localStorage).
-->
<script lang="ts">
  import type { Snippet } from 'svelte';
  import Button from '$ui/Button.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import { t } from '$lib/core/settings.svelte';
  import CopyButton from './CopyButton.svelte';

  interface Props {
    secret: string;
    onstored: () => void;
    children?: Snippet;
  }

  let { secret, onstored, children }: Props = $props();
</script>

<div class="reveal" data-testid="secret-reveal">
  <InlineMessage tone="warn" icon role="alert" testid="secret-warning">
    {t('accSecretWarn')}
  </InlineMessage>
  <div class="field">
    <label for="secret-value">{t('accSecretLabel')}</label>
    <TextInput
      id="secret-value"
      class="secret"
      readonly
      value={secret}
      spellcheck="false"
      autocomplete="off"
      data-testid="secret-value"
      onfocus={(event) => event.currentTarget.select()}
    />
    <CopyButton text={secret} testid="secret-copy" />
  </div>
  {@render children?.()}
  <div class="done">
    <Button variant="primary" onclick={onstored} data-testid="secret-stored"
      >{t('accStored')}</Button
    >
  </div>
</div>

<style>
  .reveal {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  :global(.secret) {
    font-family: var(--font-mono, ui-monospace, monospace);
  }
  .done {
    display: flex;
    justify-content: flex-end;
  }
</style>
