<!--
  McpTab: what the MCP assistant is, its tools (read and action, from the generated catalogue), the
  settings of the MCP program, and the flow that makes a key of its own and shows the ready-made
  setup for Claude Code and Claude Desktop. The new key lives only in this component's state and is
  cleared by "I stored it", by leaving the page and by a new run.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import FormRow from '$ui/FormRow.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Select from '$ui/Select.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import Why from '$ui/Why.svelte';
  import { createKey } from '$lib/core/api';
  import { role } from '$lib/core/role.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { MAX_NAME, keyErrorCode, nameValid } from '$lib/access/keys';
  import {
    MCP_ENV,
    MCP_TOOLS,
    claudeCodeCommand,
    claudeDesktopConfig,
    serviceUrl,
  } from '$lib/access/mcp';
  import CopyButton from './CopyButton.svelte';
  import SecretReveal from './SecretReveal.svelte';

  const readTools = MCP_TOOLS.filter((tool) => tool.kind === 'read');
  const actionTools = MCP_TOOLS.filter((tool) => tool.kind === 'action');

  const MCP_EXPIRY = ['none', '30', '90', '365'] as const;

  let mode = $state<'read' | 'operate'>('read');
  let expiry = $state<(typeof MCP_EXPIRY)[number]>('none');
  let name = $state(t('accMcpNameDefault'));
  let busy = $state(false);
  let error = $state<string | null>(null);
  let secret = $state<string | null>(null);
  let actions = $state(false);

  const url = serviceUrl(
    typeof window === 'undefined' ? 'http://localhost/' : window.location.href,
  );
  const insecure = $derived(url.startsWith('http://'));
  const setup = $derived(secret ? { url, token: secret, actions } : null);
  const claudeCode = $derived(setup ? claudeCodeCommand(setup) : '');
  const desktop = $derived(setup ? claudeDesktopConfig(setup) : '');

  $effect(() => () => {
    secret = null;
  });

  async function create(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    if (!nameValid(name) || busy) return;
    busy = true;
    error = null;
    try {
      const made = await createKey({
        name,
        role: mode,
        purpose: 'mcp',
        expires_in_days: expiry === 'none' ? null : Number(expiry),
      });
      actions = mode === 'operate';
      secret = made.secret;
    } catch (failure) {
      error = tOpt(`accErr_${keyErrorCode(failure)}`) ?? t('accErr_failed');
    } finally {
      busy = false;
    }
  }

  function stored(): void {
    secret = null;
    name = t('accMcpNameDefault');
    expiry = 'none';
  }
</script>

<Card title={t('accMcpTitle')} icon="plug" testid="mcp-card" help="system/access.mcp">
  <div class="intro muted">
    <span>{t('accMcpIntro')}</span>
    <Why title={t('accMcpWhyTitle')} testid="mcp-why">
      <p>{t('accMcpWhy1')}</p>
      <p>{t('accMcpWhy2')}</p>
    </Why>
  </div>
  <p>
    <strong>{t('accMcpClients')}:</strong>
    {t('accMcpClientsText')}
  </p>
</Card>

<Card
  title={t('accMcpCreateTitle')}
  icon="lock"
  testid="mcp-create-card"
  help="system/access.mcp-key"
>
  <p class="muted">{t('accMcpCreateIntro')}</p>
  {#if role.admin === false}
    <InlineMessage tone="info" icon testid="mcp-forbidden">{t('accMcpForbidden')}</InlineMessage>
  {:else if secret && setup}
    <SecretReveal {secret} onstored={stored}>
      <InlineMessage tone="info" icon testid="mcp-setup-note">
        {t('accMcpSetupKeyOnce')}
      </InlineMessage>
      <section class="block" data-testid="mcp-claude-code">
        <h3>{t('accMcpClaudeCode')}</h3>
        <p class="muted">{t('accMcpClaudeCodeText')}</p>
        <pre data-testid="mcp-claude-code-command">{claudeCode}</pre>
        <CopyButton text={claudeCode} testid="mcp-claude-code-copy" />
      </section>
      <section class="block" data-testid="mcp-desktop">
        <h3>{t('accMcpDesktop')}</h3>
        <p class="muted">{t('accMcpDesktopText')}</p>
        <pre data-testid="mcp-desktop-config">{desktop}</pre>
        <CopyButton text={desktop} testid="mcp-desktop-copy" />
      </section>
      <p class="muted">{t('accMcpUrlNote')}</p>
      {#if insecure}<p class="muted">{t('accMcpHttpNote')}</p>{/if}
    </SecretReveal>
  {:else}
    <form class="form" onsubmit={create}>
      <div class="group">
        <Segmented
          label={t('accMcpMode')}
          semantics="radio"
          appearance="radios"
          value={mode}
          onchange={(value) => (mode = value)}
          options={[
            { value: 'read', label: t('accMcpMode_read'), testid: 'mcp-mode-read' },
            { value: 'operate', label: t('accMcpMode_operate'), testid: 'mcp-mode-operate' },
          ]}
        />
        <p class="muted">
          {mode === 'read' ? t('accMcpModeReadText') : t('accMcpModeOperateText')}
        </p>
      </div>
      <FormRow label={t('accName')} hint={t('accNameHint')}>
        {#snippet control({ id, describedby })}
          <TextInput
            {id}
            bind:value={name}
            maxlength={MAX_NAME}
            autocomplete="off"
            aria-describedby={describedby}
            data-testid="mcp-name"
          />
        {/snippet}
      </FormRow>
      <FormRow label={t('accExpiryLabel')} hint={t('accMcpExpiryHint')}>
        {#snippet control({ id, describedby })}
          <Select {id} bind:value={expiry} aria-describedby={describedby} data-testid="mcp-expiry">
            {#each MCP_EXPIRY as choice (choice)}
              <option value={choice}>{tOpt(`accExp_${choice}`)}</option>
            {/each}
          </Select>
        {/snippet}
      </FormRow>
      {#if error}<InlineMessage tone="error" icon testid="mcp-error">{error}</InlineMessage>{/if}
      <div>
        <Button
          variant="primary"
          type="submit"
          {busy}
          disabled={!nameValid(name)}
          data-testid="mcp-create"
        >
          {t('accMcpCreate')}
        </Button>
      </div>
    </form>
  {/if}
</Card>

<Card
  title={t('accMcpToolsTitle')}
  icon="cpu"
  testid="mcp-tools-card"
  help="system/access.mcp-tools"
>
  <p class="muted">{t('accMcpToolsIntro')}</p>
  <h3>{t('accMcpToolsRead')}</h3>
  <ul class="tools" data-testid="mcp-tools-read">
    {#each readTools as tool (tool.name)}
      <li data-tool={tool.name}>
        <code>{tool.name}</code>
        <span class="text">{tool.description.split('\n')[0]}</span>
      </li>
    {/each}
  </ul>
  <h3>{t('accMcpToolsAction')}</h3>
  <ul class="tools" data-testid="mcp-tools-action">
    {#each actionTools as tool (tool.name)}
      <li data-tool={tool.name}>
        <code>{tool.name}</code>
        <span class="text">{tool.description.split('\n')[0]}</span>
      </li>
    {/each}
  </ul>
</Card>

<Card title={t('accMcpEnvTitle')} icon="gear" testid="mcp-env-card" help="system/access.mcp-env">
  <p class="muted">{t('accMcpEnvIntro')}</p>
  <ul class="tools">
    {#each MCP_ENV as variable (variable.name)}
      <li data-env={variable.name}>
        <code>{variable.name}</code>
        <span class="caption">
          {variable.required
            ? t('accMcpEnvRequired')
            : variable.default !== null
              ? t('accMcpEnvDefault', { value: variable.default })
              : ''}
        </span>
        <span class="text">{variable.description}</span>
      </li>
    {/each}
  </ul>
</Card>

<style>
  .intro {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
  }
  .form,
  .block,
  .group {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .form {
    gap: var(--space-4);
  }
  h3 {
    margin: 0;
    font-size: var(--fs-body);
  }
  p {
    margin: 0;
  }
  pre {
    margin: 0;
    padding: var(--space-2) var(--space-3);
    background: var(--surface-2, var(--surface));
    border: 1px solid var(--border);
    border-radius: var(--radius-sm, 6px);
    overflow-x: auto;
    max-width: 100%;
    font-size: var(--fs-caption);
  }
  .tools {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .tools li {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    align-items: baseline;
  }
  .text {
    flex: 1 1 18rem;
    min-width: 0;
  }
</style>
