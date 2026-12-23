<!--
  KeysCard: the API keys (name, role, purpose, start of the key, state, who made it, when it was
  last used, when it expires), the tokens from the environment, a dialog to make a key and a
  confirmation to revoke one. Only an administrator can list, make and revoke keys; for any other
  role the card explains that and shows the environment tokens the access report carries.
-->
<script lang="ts">
  import { untrack } from 'svelte';
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Modal from '$ui/Modal.svelte';
  import Pill from '$ui/Pill.svelte';
  import Why from '$ui/Why.svelte';
  import {
    failureKind,
    fetchKeys,
    revokeKey,
    type ApiKeyEntry,
    type ApiKeyList,
    type SystemAccess,
  } from '$lib/core/api';
  import { formatDateTime } from '$lib/core/format';
  import { role } from '$lib/core/role.svelte';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';
  import { keyErrorCode } from '$lib/access/keys';
  import KeyDialog from './KeyDialog.svelte';

  let { access }: { access: SystemAccess | null } = $props();

  let list = $state<ApiKeyList | null>(null);
  let phase = $state<'loading' | 'ok' | 'forbidden' | 'failed'>('loading');
  let creating = $state(false);
  let revoking = $state<ApiKeyEntry | null>(null);
  let revokeBusy = $state(false);
  let revokeError = $state<string | null>(null);
  let notice = $state<string | null>(null);

  const lang = $derived(settings.language);
  const when = (iso: string | null) => (iso ? formatDateTime(iso, lang) : '–');
  const environment = $derived(
    list?.environment ??
      (access
        ? [
            {
              role: 'read' as const,
              variable: access.env_tokens.env.read,
              set: access.env_tokens.read === 'set',
            },
            {
              role: 'operate' as const,
              variable: access.env_tokens.env.operate,
              set: access.env_tokens.operate === 'set',
            },
          ]
        : []),
  );
  const TONE = { active: 'good', expired: 'warn', revoked: 'neutral' } as const;

  async function load(): Promise<void> {
    if (role.admin === false) {
      phase = 'forbidden';
      return;
    }
    try {
      list = await fetchKeys();
      phase = 'ok';
    } catch (error) {
      phase = failureKind(error) === 'forbidden' ? 'forbidden' : 'failed';
    }
  }

  $effect(() => {
    void role.admin;
    untrack(() => void load());
  });

  async function confirmRevoke(): Promise<void> {
    if (!revoking) return;
    const target = revoking;
    revokeBusy = true;
    revokeError = null;
    try {
      await revokeKey(target.id);
      revoking = null;
      notice = t('accRevokeDone', { name: target.name });
      await load();
    } catch (error) {
      revokeError = tOpt(`accErr_${keyErrorCode(error)}`) ?? t('accErr_failed');
    } finally {
      revokeBusy = false;
    }
  }
</script>

<Card title={t('accKeysTitle')} icon="lock" testid="keys-card" help="system/access.keys">
  <div class="intro muted">
    <span>{t('accKeysIntro')}</span>
    <Why title={t('accKeysWhyTitle')} testid="keys-why">
      <p>{t('accKeysWhy1')}</p>
      <p>{t('accKeysWhy2')}</p>
      <p>{t('accKeysWhy3')}</p>
    </Why>
  </div>

  {#if phase === 'loading'}
    <p class="muted">{t('loading')}</p>
  {:else if phase === 'failed'}
    <InlineMessage tone="error" icon testid="keys-failed">{t('accKeysLoadFailed')}</InlineMessage>
  {:else if phase === 'forbidden'}
    <InlineMessage tone="info" icon testid="keys-forbidden">
      {t('accKeysForbidden', { role: role.role ? t(`accRole_${role.role}`) : '–' })}
    </InlineMessage>
  {:else if list}
    <div class="bar">
      <Button variant="primary" icon="plus" onclick={() => (creating = true)} data-testid="key-new">
        {t('accKeyNew')}
      </Button>
      <span class="muted" data-testid="keys-count">
        {t('accKeysCount', { n: list.active, max: list.max_active })}
      </span>
    </div>
    {#if notice}
      <InlineMessage tone="ok" icon role="status" testid="keys-notice">{notice}</InlineMessage>
    {/if}
    {#if list.keys.length === 0}
      <p class="muted" data-testid="keys-empty">{t('accKeysEmpty')}</p>
    {:else}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
      <div class="scroll" role="region" aria-label={t('accKeysTitle')} tabindex="0">
        <table data-testid="keys-table">
          <thead>
            <tr>
              <th scope="col">{t('accColName')}</th>
              <th scope="col">{t('accColRole')}</th>
              <th scope="col">{t('accColPurpose')}</th>
              <th scope="col">{t('accColPrefix')}</th>
              <th scope="col">{t('accColState')}</th>
              <th scope="col">{t('accColCreated')}</th>
              <th scope="col">{t('accColLastUsed')}</th>
              <th scope="col">{t('accColExpires')}</th>
              <th scope="col"><span class="visually-hidden">{t('accColActions')}</span></th>
            </tr>
          </thead>
          <tbody>
            {#each list.keys as key (key.id)}
              <tr class:dim={key.state === 'revoked'} data-key={key.name} data-state={key.state}>
                <th scope="row">{key.name}</th>
                <td>{tOpt(`accRole_${key.role}`)}</td>
                <td>{tOpt(`accPurpose_${key.purpose}`)}</td>
                <td><code>{key.prefix}…</code></td>
                <td>
                  <Pill tone={TONE[key.state]} testid="key-state">
                    {tOpt(`accState_${key.state}`)}
                  </Pill>
                  {#if key.revoked_at}
                    <span class="caption block"
                      >{t('accRevokedAt', { when: when(key.revoked_at) })}</span
                    >
                  {/if}
                </td>
                <td>{t('accCreatedBy', { when: when(key.created_at), by: key.created_by })}</td>
                <td>
                  {#if key.last_used_at}
                    {t('accLastUsedFrom', {
                      when: when(key.last_used_at),
                      from: key.last_used_from ?? '–',
                    })}
                  {:else}
                    <span class="muted">{t('accNotUsed')}</span>
                  {/if}
                </td>
                <td>{key.expires_at ? when(key.expires_at) : t('accNever')}</td>
                <td>
                  {#if key.state !== 'revoked'}
                    <Button
                      size="sm"
                      variant="danger"
                      aria-label={t('accRevokeLabel', { name: key.name })}
                      onclick={() => {
                        revokeError = null;
                        revoking = key;
                      }}
                      data-testid="key-revoke"
                    >
                      {t('accRevoke')}
                    </Button>
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  {/if}

  {#if environment.length > 0 && phase !== 'loading'}
    <section class="env" data-testid="keys-env">
      <h3>{t('accEnvTitle')}</h3>
      <p class="muted">{t('accEnvText')}</p>
      <ul>
        {#each environment as token (token.variable)}
          <li data-token={token.role}>
            <span>{t('accEnvRole', { role: t(`accRole_${token.role}`) })}</span>
            <code>{token.variable}</code>
            <Pill tone={token.set ? 'good' : 'neutral'}
              >{token.set ? t('accSet') : t('accUnset')}</Pill
            >
            <span class="caption">{t('accEnvFrom')}</span>
          </li>
        {/each}
      </ul>
    </section>
  {/if}
</Card>

{#if creating}
  <KeyDialog
    onclose={() => (creating = false)}
    oncreated={() => {
      notice = null;
      void load();
    }}
  />
{/if}

{#if revoking}
  <Modal
    title={t('accRevokeTitle', { name: revoking.name })}
    onclose={() => (revoking = null)}
    testid="revoke-dialog"
  >
    <p>{t('accRevokeText')}</p>
    {#if revokeError}
      <InlineMessage tone="error" icon testid="revoke-error">{revokeError}</InlineMessage>
    {/if}
    {#snippet footer()}
      <Button variant="ghost" onclick={() => (revoking = null)} data-testid="revoke-cancel">
        {t('accCancel')}
      </Button>
      <Button
        variant="danger"
        busy={revokeBusy}
        onclick={confirmRevoke}
        data-testid="revoke-confirm"
      >
        {t('accRevokeConfirm')}
      </Button>
    {/snippet}
  </Modal>
{/if}

<style>
  .intro {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
  }
  .bar {
    display: flex;
    gap: var(--space-3);
    align-items: center;
    flex-wrap: wrap;
  }
  .scroll {
    position: relative;
    min-width: 0;
    overflow-x: auto;
  }
  tr.dim {
    opacity: 0.55;
  }
  .block {
    display: block;
  }
  h3 {
    margin: 0;
  }
  .env ul {
    list-style: none;
    margin: var(--space-2) 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .env li {
    display: flex;
    gap: var(--space-2);
    align-items: center;
    flex-wrap: wrap;
  }
  p {
    margin: 0;
  }
</style>
