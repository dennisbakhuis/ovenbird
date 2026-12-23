<!--
  NtfyCard: the ntfy channel, saved with its own `PUT config/notify`: the server address, the
  topic (write-only, a secret: whoever knows it reads the messages) and an optional access token
  (write-only). A stored secret shows as such; typing a new one replaces it, "Remove ntfy" deletes
  the channel. A value set by the installation is locked and shows its variable. "Send test" sends
  a test to ntfy only. A refused change lists the service's reasons under the buttons.
-->
<script lang="ts">
  import ActionRow from '$ui/ActionRow.svelte';
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Details from '$ui/Details.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import NotifyTestButton from './NotifyTestButton.svelte';
  import SaveNowTag from './SaveNowTag.svelte';
  import { ApiError, failureKind, saveNotifyConnection } from '$lib/core/api';
  import { actionKey } from '$lib/core/control.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema, ValidationIssue } from '$lib/core/types';
  import { issueText } from '$lib/settings/issues';
  import {
    ntfyBody,
    ntfyTopicProblem,
    ntfyUrlProblem,
    removeNtfy,
    secretIsSet,
    storedText,
  } from '$lib/settings/notify';
  import type { NotificationStatus } from '$lib/system/about';

  interface Props {
    config: ConfigDoc;
    schema: ConfigSchema;
    onsaved?: (config: ConfigDoc) => void;
    ontested?: (status: NotificationStatus) => void;
  }

  let { config, schema, onsaved, ontested }: Props = $props();

  const urlField = $derived(config.fields['notify_ntfy_url']);
  const topicField = $derived(config.fields['notify_ntfy_topic']);
  const tokenField = $derived(config.fields['notify_ntfy_token']);
  const savedUrl = $derived(storedText(config, 'notify_ntfy_url'));
  const topicSet = $derived(secretIsSet(config, 'notify_ntfy_topic'));
  const tokenSet = $derived(secretIsSet(config, 'notify_ntfy_token'));
  const urlLocked = $derived(urlField?.locked === true);
  const topicLocked = $derived(topicField?.locked === true);
  const tokenLocked = $derived(tokenField?.locked === true);
  const active = $derived(savedUrl !== '' && topicSet);
  const stored = $derived(
    [urlField, topicField, tokenField].some((f) => f?.source === 'store' && !f.locked),
  );

  let url = $state('');
  let topic = $state('');
  let token = $state('');
  let edited = $state(false);
  let saving = $state(false);
  let failure = $state<string | null>(null);
  let issues = $state<ValidationIssue[]>([]);
  let notice = $state<string | null>(null);

  $effect(() => {
    if (!edited) url = savedUrl;
  });

  const urlBad = $derived(ntfyUrlProblem(url));
  const topicBad = $derived(ntfyTopicProblem(topic));
  const body = $derived(ntfyBody(config, url, topic, token));
  const canSave = $derived(
    !saving &&
      !urlBad &&
      !topicBad &&
      Object.keys(body).length > 0 &&
      !(urlLocked && topicLocked && tokenLocked),
  );

  async function save(remove = false): Promise<void> {
    failure = null;
    issues = [];
    notice = null;
    saving = true;
    try {
      const done = await saveNotifyConnection(remove ? removeNtfy(config) : body);
      topic = '';
      token = '';
      edited = false;
      notice = remove ? t('notifyRemovedNtfy') : t('notifySavedNtfy');
      onsaved?.(done.config);
    } catch (error) {
      if (error instanceof ApiError && error.status === 422) {
        issues = (error.body as { errors?: ValidationIssue[] } | null)?.errors ?? [];
        failure = t('notifyRefused');
      } else {
        failure = t(actionKey(failureKind(error)));
      }
    } finally {
      saving = false;
    }
  }

  function issueLine(issue: ValidationIssue): string {
    const label = issue.field ? (tOpt(`cfg.${issue.field}.label`) ?? issue.field) : '';
    const text = issueText(issue, undefined, tOpt);
    return label ? `${label}: ${text}` : text;
  }

  const lockedText = (id: string): string =>
    t('notifyLocked', { env: schema.fields[id]?.env ?? id });
</script>

<Card bare class="notify-card" data-testid="notify-ntfy-card" data-help="settings/notify.ntfy">
  <SectionHeader title={t('notifyNtfyTitle')} level={2} testid="notify-ntfy-title">
    {#snippet actions()}
      <SaveNowTag />
      {#if active}
        <Pill tone="good" icon="check" testid="notify-ntfy-status">{t('notifyStatusSet')}</Pill>
      {:else}
        <Pill tone="neutral" testid="notify-ntfy-status">{t('notifyStatusNotSet')}</Pill>
      {/if}
    {/snippet}
  </SectionHeader>
  <p class="muted intro">{t('notifyNtfyIntro')}</p>

  <div class="field" data-testid="notify-ntfy-url-row" data-field="notify_ntfy_url">
    <label for="notify-ntfy-url-input">{t('cfg.notify_ntfy_url.label')}</label>
    <TextInput
      id="notify-ntfy-url-input"
      type="url"
      autocomplete="off"
      spellcheck={false}
      placeholder="https://ntfy.sh"
      aria-describedby="notify-ntfy-url-hint"
      invalid={Boolean(urlBad)}
      disabled={urlLocked}
      value={url}
      oninput={(e) => {
        url = e.currentTarget.value;
        edited = true;
      }}
      data-testid="notify-ntfy-url"
    />
    <p class="hint" id="notify-ntfy-url-hint">
      {urlLocked ? lockedText('notify_ntfy_url') : t('cfg.notify_ntfy_url.help')}
    </p>
    {#if urlBad}
      <p class="error" role="alert">{t(`notifyProblem_${urlBad}`)}</p>
    {/if}
  </div>

  <div class="field" data-testid="notify-ntfy-topic-row" data-field="notify_ntfy_topic">
    <label for="notify-ntfy-topic-input">{t('cfg.notify_ntfy_topic.label')}</label>
    <TextInput
      id="notify-ntfy-topic-input"
      type="password"
      autocomplete="off"
      spellcheck={false}
      placeholder={topicSet ? '••••••••' : t('notifyNtfyTopicPlaceholder')}
      aria-describedby="notify-ntfy-topic-hint"
      invalid={Boolean(topicBad)}
      disabled={topicLocked}
      value={topic}
      oninput={(e) => {
        topic = e.currentTarget.value;
        edited = true;
      }}
      data-testid="notify-ntfy-topic"
    />
    <p class="hint" id="notify-ntfy-topic-hint">
      {topicLocked
        ? lockedText('notify_ntfy_topic')
        : topicSet
          ? t('notifySecretStored')
          : t('cfg.notify_ntfy_topic.help')}
    </p>
    {#if topicBad}
      <p class="error" role="alert">{t(`notifyProblem_${topicBad}`)}</p>
    {/if}
  </div>

  <div class="field" data-testid="notify-ntfy-token-row" data-field="notify_ntfy_token">
    <label for="notify-ntfy-token-input">{t('cfg.notify_ntfy_token.label')}</label>
    <TextInput
      id="notify-ntfy-token-input"
      type="password"
      autocomplete="off"
      spellcheck={false}
      placeholder={tokenSet ? '••••••••' : t('notifyOptional')}
      aria-describedby="notify-ntfy-token-hint"
      disabled={tokenLocked}
      value={token}
      oninput={(e) => {
        token = e.currentTarget.value;
        edited = true;
      }}
      data-testid="notify-ntfy-token"
    />
    <p class="hint" id="notify-ntfy-token-hint">
      {tokenLocked
        ? lockedText('notify_ntfy_token')
        : tokenSet
          ? t('notifySecretStored')
          : t('cfg.notify_ntfy_token.help')}
    </p>
  </div>

  <Details summary={t('notifyNtfyHelp')} id="notify-ntfy-help" testid="notify-ntfy-help">
    <ol class="steps">
      <li>{t('notifyNtfyStep1')}</li>
      <li>{t('notifyNtfyStep2')}</li>
      <li>{t('notifyNtfyStep3')}</li>
      <li>{t('notifyNtfyStep4')}</li>
    </ol>
  </Details>

  <ActionRow>
    <Button
      type="button"
      variant="primary"
      busy={saving}
      disabled={!canSave}
      onclick={() => save()}
      data-testid="notify-ntfy-save"
    >
      {saving ? t('notifySaving') : t('notifySave')}
    </Button>
    {#if stored}
      <Button
        type="button"
        variant="ghost"
        disabled={saving}
        onclick={() => save(true)}
        data-testid="notify-ntfy-remove">{t('notifyRemoveNtfy')}</Button
      >
    {/if}
    <NotifyTestButton channel="ntfy" disabled={!active || saving} {ontested} />
  </ActionRow>

  {#if notice}
    <InlineMessage tone="ok" icon role="status" testid="notify-ntfy-notice">{notice}</InlineMessage>
  {/if}
  {#if failure}
    <InlineMessage tone="error" icon testid="notify-ntfy-failure">
      {failure}
      {#if issues.length > 0}
        <ul class="issues">
          {#each issues as issue (`${issue.field}-${issue.code}`)}
            <li>{issueLine(issue)}</li>
          {/each}
        </ul>
      {/if}
    </InlineMessage>
  {/if}
</Card>

<style>
  .intro {
    margin: 0;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    max-width: 36rem;
  }
  .field label {
    font-weight: var(--fw-semibold);
  }
  .hint,
  .error {
    margin: 0;
    font-size: var(--fs-caption);
  }
  .hint {
    color: var(--muted);
  }
  .error {
    color: var(--err-text);
  }
  .steps {
    margin: 0;
    padding-left: var(--space-5);
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    overflow-wrap: anywhere;
  }
  .issues {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
</style>
