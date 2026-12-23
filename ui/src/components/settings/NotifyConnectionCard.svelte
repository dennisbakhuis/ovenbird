<!--
  NotifyConnectionCard: one notification channel that is set up in the app, saved with its own
  `PUT config/notify`: Telegram (bot token, write-only, and chat id) or the Home Assistant notify
  service. A token that is stored shows as such; typing a new one replaces it, "Remove" deletes
  the channel, "Send test" sends a test to this channel only. Values set by the installation are locked and show their variable. A refused change
  lists the service's reasons under the buttons. The Home Assistant channel says when the Home
  Assistant connection it needs is missing and links to it.
-->
<script lang="ts">
  import ActionRow from '$ui/ActionRow.svelte';
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Details from '$ui/Details.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import NotifyTestButton from './NotifyTestButton.svelte';
  import SaveNowTag from './SaveNowTag.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import { ApiError, failureKind, saveNotifyConnection } from '$lib/core/api';
  import { actionKey } from '$lib/core/control.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema, ValidationIssue } from '$lib/core/types';
  import { issueText } from '$lib/settings/issues';
  import {
    chatProblem,
    haConnectionSet,
    REMOVE_HA_SERVICE,
    REMOVE_TELEGRAM,
    serviceProblem,
    storedText,
    telegramBody,
    tokenIsSet,
    tokenProblem,
    type NotifyBody,
  } from '$lib/settings/notify';
  import type { NotificationStatus } from '$lib/system/about';

  interface Props {
    channel: 'telegram' | 'home_assistant';
    config: ConfigDoc;
    schema: ConfigSchema;
    onsaved?: (config: ConfigDoc) => void;
    ontested?: (status: NotificationStatus) => void;
  }

  let { channel, config, schema, onsaved, ontested }: Props = $props();

  const telegram = $derived(channel === 'telegram');
  const tokenField = $derived(config.fields['notify_telegram_token']);
  const chatField = $derived(config.fields['notify_telegram_chat_id']);
  const serviceField = $derived(config.fields['notify_ha_service']);
  const savedChat = $derived(storedText(config, 'notify_telegram_chat_id'));
  const savedService = $derived(storedText(config, 'notify_ha_service'));
  const tokenSet = $derived(tokenIsSet(config));
  const tokenLocked = $derived(tokenField?.locked === true);
  const chatLocked = $derived(chatField?.locked === true);
  const serviceLocked = $derived(serviceField?.locked === true);
  const haReady = $derived(haConnectionSet(config));
  const stored = $derived(
    telegram
      ? (tokenField?.source === 'store' || chatField?.source === 'store') &&
          !tokenLocked &&
          !chatLocked
      : serviceField?.source === 'store' && !serviceLocked,
  );
  const active = $derived(telegram ? tokenSet && savedChat !== '' : savedService !== '' && haReady);

  let chat = $state('');
  let token = $state('');
  let service = $state('');
  let edited = $state(false);
  let saving = $state(false);
  let failure = $state<string | null>(null);
  let issues = $state<ValidationIssue[]>([]);
  let notice = $state<string | null>(null);

  $effect(() => {
    if (!edited) {
      chat = savedChat;
      service = savedService;
    }
  });

  const chatBad = $derived(chatProblem(chat));
  const tokenBad = $derived(tokenProblem(token));
  const serviceBad = $derived(serviceProblem(service));
  const canSave = $derived(
    !saving &&
      (telegram
        ? !chatBad &&
          !tokenBad &&
          (chat.trim() !== savedChat || token.trim() !== '') &&
          !(tokenLocked && chatLocked)
        : !serviceBad && service.trim() !== savedService && !serviceLocked),
  );

  function reset(): void {
    failure = null;
    issues = [];
    notice = null;
  }

  async function save(remove = false): Promise<void> {
    reset();
    saving = true;
    const body: NotifyBody = remove
      ? telegram
        ? REMOVE_TELEGRAM
        : REMOVE_HA_SERVICE
      : telegram
        ? telegramBody(config, chat, token)
        : { ha_service: service.trim() || null };
    try {
      const done = await saveNotifyConnection(body);
      token = '';
      edited = false;
      notice = telegram
        ? remove
          ? t('notifyRemovedTelegram')
          : t('notifySavedTelegram')
        : remove
          ? t('notifyRemovedService')
          : t('notifySavedService');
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

<Card
  bare
  class="notify-card"
  data-testid="notify-{channel}-card"
  data-help="settings/notify.{telegram ? 'telegram' : 'home-assistant'}"
>
  <SectionHeader
    title={telegram ? t('notifyTelegramTitle') : t('notifyHaTitle')}
    level={2}
    testid="notify-{channel}-title"
  >
    {#snippet actions()}
      <SaveNowTag />
      {#if active}
        <Pill tone="good" icon="check" testid="notify-{channel}-status">{t('notifyStatusSet')}</Pill
        >
      {:else if !telegram && savedService !== '' && !haReady}
        <Pill tone="warn" icon="warning" testid="notify-{channel}-status"
          >{t('notifyStatusNeedsHa')}</Pill
        >
      {:else}
        <Pill tone="neutral" testid="notify-{channel}-status">{t('notifyStatusNotSet')}</Pill>
      {/if}
    {/snippet}
  </SectionHeader>
  <p class="muted intro">{telegram ? t('notifyTelegramIntro') : t('notifyHaIntro')}</p>

  {#if telegram}
    <div class="field" data-testid="notify-token-row" data-field="notify_telegram_token">
      <label for="notify-token-input">{t('cfg.notify_telegram_token.label')}</label>
      <TextInput
        id="notify-token-input"
        type="password"
        autocomplete="off"
        spellcheck={false}
        placeholder={tokenSet ? '••••••••' : t('notifyTokenPlaceholder')}
        aria-describedby="notify-token-hint"
        invalid={Boolean(tokenBad)}
        disabled={tokenLocked}
        value={token}
        oninput={(e) => {
          token = e.currentTarget.value;
          edited = true;
        }}
        data-testid="notify-token"
      />
      <p class="hint" id="notify-token-hint">
        {tokenLocked
          ? lockedText('notify_telegram_token')
          : tokenSet
            ? t('notifyTokenStored')
            : t('notifyTokenNone')}
      </p>
      {#if tokenBad}
        <p class="error" role="alert">{t(`notifyProblem_${tokenBad}`)}</p>
      {/if}
    </div>

    <div class="field" data-testid="notify-chat-row" data-field="notify_telegram_chat_id">
      <label for="notify-chat-input">{t('cfg.notify_telegram_chat_id.label')}</label>
      <TextInput
        id="notify-chat-input"
        type="text"
        autocomplete="off"
        spellcheck={false}
        placeholder={t('notifyChatPlaceholder')}
        aria-describedby="notify-chat-hint"
        invalid={Boolean(chatBad)}
        disabled={chatLocked}
        value={chat}
        oninput={(e) => {
          chat = e.currentTarget.value;
          edited = true;
        }}
        data-testid="notify-chat"
      />
      <p class="hint" id="notify-chat-hint">
        {chatLocked ? lockedText('notify_telegram_chat_id') : t('cfg.notify_telegram_chat_id.help')}
      </p>
      {#if chatBad}
        <p class="error" role="alert">{t(`notifyProblem_${chatBad}`)}</p>
      {/if}
    </div>

    <Details
      summary={t('notifyTelegramHelp')}
      id="notify-telegram-help"
      testid="notify-telegram-help"
    >
      <ol class="steps">
        <li>{t('notifyTelegramStep1')}</li>
        <li>{t('notifyTelegramStep2')}</li>
        <li>{t('notifyTelegramStep3')}</li>
        <li>{t('notifyTelegramStep4')}</li>
      </ol>
    </Details>
  {:else}
    <div class="field" data-testid="notify-service-row" data-field="notify_ha_service">
      <label for="notify-service-input">{t('cfg.notify_ha_service.label')}</label>
      <TextInput
        id="notify-service-input"
        type="text"
        autocomplete="off"
        spellcheck={false}
        placeholder={t('notifyServicePlaceholder')}
        aria-describedby="notify-service-hint"
        invalid={Boolean(serviceBad)}
        disabled={serviceLocked}
        value={service}
        oninput={(e) => {
          service = e.currentTarget.value;
          edited = true;
        }}
        data-testid="notify-service"
      />
      <p class="hint" id="notify-service-hint">
        {serviceLocked ? lockedText('notify_ha_service') : t('notifyHaServiceHint')}
      </p>
      {#if serviceBad}
        <p class="error" role="alert">{t(`notifyProblem_${serviceBad}`)}</p>
      {/if}
    </div>

    {#if !haReady}
      <InlineMessage tone="warn" icon testid="notify-ha-needs-connection">
        {t('notifyHaNeedsConnection')}
        <a href={buildHash('settings', ['connections'])} data-testid="notify-ha-link"
          >{t('notifyHaConnectionLink')}</a
        >
      </InlineMessage>
    {/if}
  {/if}

  <ActionRow>
    <Button
      type="button"
      variant="primary"
      busy={saving}
      disabled={!canSave}
      onclick={() => save()}
      data-testid="notify-{channel}-save"
    >
      {saving ? t('notifySaving') : t('notifySave')}
    </Button>
    {#if stored}
      <Button
        type="button"
        variant="ghost"
        disabled={saving}
        onclick={() => save(true)}
        data-testid="notify-{channel}-remove"
        >{telegram ? t('notifyRemoveTelegram') : t('notifyRemoveService')}</Button
      >
    {/if}
    <NotifyTestButton {channel} disabled={!active || saving} {ontested} />
  </ActionRow>

  {#if notice}
    <InlineMessage tone="ok" icon role="status" testid="notify-{channel}-notice">
      {notice}
    </InlineMessage>
  {/if}
  {#if failure}
    <InlineMessage tone="error" icon testid="notify-{channel}-failure">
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
  :global(.notify-card) {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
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
    padding-left: 1.25rem;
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
