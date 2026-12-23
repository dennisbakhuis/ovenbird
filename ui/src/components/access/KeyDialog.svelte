<!--
  KeyDialog: makes an API key (name, role, purpose, expiry) and then shows its secret once. The
  secret lives only in this component and is cleared when the dialog closes or is destroyed.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import FormRow from '$ui/FormRow.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Modal from '$ui/Modal.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Select from '$ui/Select.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import { createKey, type ApiKeyEntry } from '$lib/core/api';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import {
    EXPIRY_CHOICES,
    MAX_DAYS,
    MAX_NAME,
    MIN_DAYS,
    expiryDays,
    keyErrorCode,
    nameValid,
    type ExpiryChoice,
  } from '$lib/access/keys';
  import SecretReveal from './SecretReveal.svelte';

  interface Props {
    onclose: () => void;
    oncreated: (key: ApiKeyEntry) => void;
  }

  let { onclose, oncreated }: Props = $props();

  let name = $state('');
  let role = $state<'read' | 'operate'>('read');
  let purpose = $state<'api' | 'mcp'>('api');
  let expiry = $state<ExpiryChoice>('none');
  let custom = $state<string | number | null>('');
  let busy = $state(false);
  let error = $state<string | null>(null);
  let secret = $state<string | null>(null);

  const days = $derived(expiryDays(expiry, custom));
  const nameError = $derived(
    name !== '' && !nameValid(name) ? t('accErr_name_invalid') : undefined,
  );
  const daysError = $derived(
    expiry === 'custom' && custom !== '' && custom !== null && Number.isNaN(days)
      ? t('accErr_expiry_invalid')
      : undefined,
  );
  const ready = $derived(nameValid(name) && !Number.isNaN(days));

  $effect(() => () => {
    secret = null;
  });

  function close(): void {
    secret = null;
    onclose();
  }

  async function submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (!ready || busy) return;
    busy = true;
    error = null;
    try {
      const made = await createKey({ name, role, purpose, expires_in_days: days });
      secret = made.secret;
      oncreated(made.key);
    } catch (failure) {
      const code = keyErrorCode(failure);
      error = tOpt(`accErr_${code}`) ?? t('accErr_failed');
    } finally {
      busy = false;
    }
  }
</script>

{#if secret}
  <Modal title={t('accSecretTitle')} onclose={close} testid="key-dialog">
    <SecretReveal {secret} onstored={close} />
  </Modal>
{:else}
  <Modal title={t('accNewTitle')} onclose={close} testid="key-dialog">
    <form id="key-form" class="form" onsubmit={submit}>
      <FormRow label={t('accName')} hint={t('accNameHint')} error={nameError}>
        {#snippet control({ id, describedby, invalid })}
          <TextInput
            {id}
            bind:value={name}
            maxlength={MAX_NAME}
            autocomplete="off"
            aria-describedby={describedby}
            {invalid}
            data-testid="key-name"
          />
        {/snippet}
      </FormRow>
      <div class="group">
        <Segmented
          label={t('accRoleLabel')}
          semantics="radio"
          appearance="radios"
          value={role}
          onchange={(value) => (role = value)}
          options={[
            { value: 'read', label: t('accRole_read'), testid: 'key-role-read' },
            { value: 'operate', label: t('accRole_operate'), testid: 'key-role-operate' },
          ]}
        />
        <p class="muted">{role === 'read' ? t('accRoleReadText') : t('accRoleOperateText')}</p>
      </div>
      <FormRow label={t('accPurposeLabel')} hint={t('accPurposeHint')}>
        {#snippet control({ id, describedby })}
          <Select
            {id}
            bind:value={purpose}
            aria-describedby={describedby}
            data-testid="key-purpose"
          >
            <option value="api">{t('accPurpose_api')}</option>
            <option value="mcp">{t('accPurpose_mcp')}</option>
          </Select>
        {/snippet}
      </FormRow>
      <FormRow label={t('accExpiryLabel')}>
        {#snippet control({ id })}
          <Select {id} bind:value={expiry} data-testid="key-expiry">
            {#each EXPIRY_CHOICES as choice (choice)}
              <option value={choice}>{tOpt(`accExp_${choice}`)}</option>
            {/each}
          </Select>
        {/snippet}
      </FormRow>
      {#if expiry === 'custom'}
        <FormRow label={t('accExpDays')} error={daysError}>
          {#snippet control({ id, describedby, invalid })}
            <TextInput
              {id}
              type="number"
              min={MIN_DAYS}
              max={MAX_DAYS}
              bind:value={custom}
              aria-describedby={describedby}
              {invalid}
              data-testid="key-days"
            />
          {/snippet}
        </FormRow>
      {/if}
      {#if error}
        <InlineMessage tone="error" icon testid="key-error">{error}</InlineMessage>
      {/if}
    </form>
    {#snippet footer()}
      <Button variant="ghost" onclick={close} data-testid="key-cancel">{t('accCancel')}</Button>
      <Button
        variant="primary"
        type="submit"
        form="key-form"
        {busy}
        disabled={!ready}
        data-testid="key-submit"
      >
        {busy ? t('accCreating') : t('accCreate')}
      </Button>
    {/snippet}
  </Modal>
{/if}

<style>
  .form {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
  .group {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
</style>
