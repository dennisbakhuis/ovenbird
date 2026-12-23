<!--
  LoginTab: who you are (role and how you got it), the login (on or off, the administrator,
  trusted proxies, ingress) and the publish gates. Everything is read-only: it is set in the
  environment of the service, and each item names its variable.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import Why from '$ui/Why.svelte';
  import type { AuthMe, SystemAccess } from '$lib/core/api';
  import { formatDateTime } from '$lib/core/format';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';

  interface Props {
    access: SystemAccess;
    me: AuthMe | null;
  }

  let { access, me }: Props = $props();

  const lang = $derived(settings.language);
  const login = $derived(access.login);
  const gates = $derived(access.gates);
  const caller = $derived(access.caller);
  const authOff = $derived(login.auth === 'off');
</script>

{#snippet env(name: string)}
  <span class="env"
    ><code>{name}</code> <span class="caption">{t('accChange', { env: name })}</span></span
  >
{/snippet}

{#if authOff}
  <InlineMessage tone="warn" icon role="status" size="md" testid="auth-off-notice">
    <strong>{t('accAuthOffTitle')}.</strong>
    {t('accAuthOffText')}
  </InlineMessage>
{/if}

<Card title={t('accYouTitle')} icon="eye" testid="you-card" help="system/access.login">
  <div class="intro muted">
    <span>{t('accYouIntro')}</span>
    <Why title={t('accYouWhyTitle')} testid="you-why">
      <p>{t('accYouWhy1')}</p>
      <p>{t('accYouWhy2')}</p>
    </Why>
  </div>
  <dl class="facts">
    <dt>{t('accRole')}</dt>
    <dd data-testid="you-role">
      <Pill tone={caller.role === 'admin' ? 'good' : 'info'}>{tOpt(`accRole_${caller.role}`)}</Pill>
      <span class="caption block">{tOpt(`accRoleText_${caller.role}`)}</span>
    </dd>
    <dt>{t('accVia')}</dt>
    <dd data-testid="you-via">{tOpt(`accVia_${caller.via}`)}</dd>
    {#if me?.key}
      <dt>{t('accKeyUsed')}</dt>
      <dd data-testid="you-key">
        {t('accKeyUsedValue', {
          name: me.key.name,
          when: me.key.expires_at ? formatDateTime(me.key.expires_at, lang) : t('accKeyNoExpiry'),
        })}
      </dd>
    {/if}
  </dl>
</Card>

<Card title={t('accLoginTitle')} icon="lock" testid="login-card" help="system/access.login-state">
  <div class="intro muted">
    <span>{t('accLoginIntro')}</span>
    <Why title={t('accLoginTitle')} testid="login-why">
      <p>{t('accEnvOnlyWhy1')}</p>
      <p>{t('accEnvOnlyWhy2')}</p>
    </Why>
  </div>
  <p class="muted">{t('accEnvOnly')}</p>
  <dl class="facts">
    <dt>{t('accAuth')}</dt>
    <dd data-testid="login-auth">
      <Pill tone={authOff ? 'warn' : 'good'}>{tOpt(`accAuth_${login.auth}`)}</Pill>
      {@render env(login.env.auth)}
    </dd>
    <dt>{t('accAdminConfigured')}</dt>
    <dd data-testid="login-admin">
      {login.admin_configured ? t('accAdminConfiguredYes') : t('accAdminConfiguredNo')}
    </dd>
    {#if login.admin_username}
      <dt>{t('accAdminUser')}</dt>
      <dd data-testid="login-user">
        <code>{login.admin_username}</code>
        {@render env(login.env.admin_username)}
      </dd>
    {/if}
    <dt>{t('accAdminPassword')}</dt>
    <dd data-testid="login-password">
      {login.admin_password === 'set' ? t('accSet') : t('accUnset')}
      {@render env(login.env.admin_password)}
    </dd>
    <dt>{t('accIngress')}</dt>
    <dd data-testid="login-ingress">
      {login.ingress ? t('accIngressOn') : t('accIngressOff')}
      {@render env(login.env.ingress)}
    </dd>
    <dt>{t('accProxies')}</dt>
    <dd data-testid="login-proxies">
      {#if login.trusted_proxies.length > 0}
        <code>{login.trusted_proxies.join(', ')}</code>
      {:else}
        {t('accNone')}
      {/if}
      <span class="caption block">{t('accProxiesText')}</span>
      {@render env(login.env.trusted_proxies)}
    </dd>
  </dl>
</Card>

<Card title={t('accGatesTitle')} icon="power" testid="gates-card" help="system/access.gates">
  <div class="intro muted">
    <span>{t('accGatesIntro')}</span>
    <Why title={t('accGatesWhyTitle')} testid="gates-why">
      <p>{t('accGatesWhy1')}</p>
      <p>{t('accGatesWhy2')}</p>
    </Why>
  </div>
  <dl class="facts">
    <dt>{t('accGateMode')}</dt>
    <dd data-testid="gate-mode">
      {tOpt(`modeName_${gates.control_mode}`)}
      {@render env(gates.env.control_mode)}
    </dd>
    <dt>{t('accGateEffective')}</dt>
    <dd data-testid="gate-effective">{tOpt(`modeName_${gates.effective_mode}`)}</dd>
    <dt>{t('accGateCommands')}</dt>
    <dd data-testid="gate-commands">
      {gates.allow_commands ? t('accYes') : t('accNo')}
      {@render env(gates.env.allow_commands)}
    </dd>
    <dt>{t('accGateBrokers')}</dt>
    <dd data-testid="gate-brokers">
      {#if gates.command_brokers.length > 0}
        <code>{gates.command_brokers.join(', ')}</code>
      {:else}
        {t('accNone')}
      {/if}
      {@render env(gates.env.command_brokers)}
    </dd>
    <dt>{t('accGateBrokerListed')}</dt>
    <dd data-testid="gate-listed">{gates.broker_listed ? t('accYes') : t('accNo')}</dd>
    <dt>{t('accGateSimulation')}</dt>
    <dd data-testid="gate-simulation">
      {gates.simulation ? t('accYes') : t('accNo')}
      {@render env(gates.env.simulation)}
    </dd>
    <dt>{t('accGatePublishing')}</dt>
    <dd data-testid="gate-publishing">
      <Pill tone={gates.publishing ? 'good' : 'neutral'}>
        {gates.publishing ? t('accYes') : t('accNo')}
      </Pill>
    </dd>
    {#if gates.refusals.length > 0}
      <dt>{t('accGateRefusals')}</dt>
      <dd data-testid="gate-refusals">
        <ul>
          {#each gates.refusals as refusal (refusal)}<li>{refusal}</li>{/each}
        </ul>
      </dd>
    {/if}
  </dl>
</Card>

<style>
  .intro {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
  }
  .facts {
    display: grid;
    grid-template-columns: minmax(10rem, 16rem) 1fr;
    gap: var(--space-2) var(--space-4);
    margin: 0;
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  dd ul {
    margin: 0;
    padding-left: var(--space-4);
  }
  .block,
  .env {
    display: block;
  }
  p {
    margin: 0;
  }
  @container main (max-width: 40rem) {
    .facts {
      grid-template-columns: 1fr;
      gap: 0;
    }
    dd {
      margin-bottom: var(--space-2);
    }
  }
</style>
