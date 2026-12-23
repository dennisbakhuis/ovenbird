<!--
  Advanced → Access & API (`#/advanced/access[/keys|api|mcp]`): four tabs. "You and the login"
  (role, login and publish gates, read-only), "API keys" (list, make, revoke), "API" (address,
  authentication, reference) and "AI assistant (MCP)" (tools and a key with ready-made setup).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Tabs from '$ui/Tabs.svelte';
  import ApiCard from '$components/access/ApiCard.svelte';
  import KeysCard from '$components/access/KeysCard.svelte';
  import LoginTab from '$components/access/LoginTab.svelte';
  import McpTab from '$components/access/McpTab.svelte';
  import OpenApiBrowser from '$components/access/OpenApiBrowser.svelte';
  import { fetchAccess, fetchAuthMe, type AuthMe, type SystemAccess } from '$lib/core/api';
  import { buildHash, router } from '$lib/core/router.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { t } from '$lib/core/settings.svelte';

  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  let _props: { live: LiveStore; ctl: ControlStore } = $props();

  const TABS = ['login', 'keys', 'api', 'mcp'] as const;
  type Tab = (typeof TABS)[number];

  let access = $state<SystemAccess | null>(null);
  let me = $state<AuthMe | null>(null);
  let phase = $state<'loading' | 'ok' | 'failed'>('loading');

  const active = $derived<Tab>(TABS.find((tab) => tab === router.location.sub[1]) ?? 'login');
  const items = $derived(
    TABS.map((tab) => ({
      id: tab,
      label: t(`accTab_${tab}`),
      href: buildHash('advanced', tab === 'login' ? ['access'] : ['access', tab]),
    })),
  );

  onMount(() => {
    const controller = new AbortController();
    fetchAuthMe(controller.signal)
      .then((body) => (me = body))
      .catch(() => {});
    fetchAccess(controller.signal)
      .then((body) => {
        access = body;
        phase = 'ok';
      })
      .catch(() => {
        if (!controller.signal.aborted) phase = 'failed';
      });
    return () => controller.abort();
  });
</script>

<p class="muted" data-testid="access-intro">{t('accIntro')}</p>

<div data-help="system/access.tabs">
  <Tabs {items} {active} label={t('accTabs')} />
</div>

{#if phase === 'loading'}
  <p class="muted">{t('loading')}</p>
{:else if phase === 'failed' || access === null}
  <InlineMessage tone="error" icon testid="access-failed">{t('accLoadFailed')}</InlineMessage>
{:else}
  <div class="stack" data-testid="access-{active}">
    {#if active === 'login'}
      <LoginTab {access} {me} />
    {:else if active === 'keys'}
      <KeysCard {access} />
    {:else if active === 'api'}
      <ApiCard {access} />
      <OpenApiBrowser />
    {:else}
      <McpTab />
    {/if}
  </div>
{/if}

<style>
  .stack {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
    margin-top: var(--space-4);
  }
</style>
