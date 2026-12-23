<!--
  WatchdogCard: the dead-man ("watchdog") ping, saved with its own `PUT config/notify`. One short
  line says what it is, with a "?" for the why. The address is write-only (the webhook id or check
  id in it is its only protection): a stored one shows as such, typing a new one replaces it. The
  interval is in minutes (1 to 60) and "Allow plain http" accepts an http:// address on the home
  network. Values set by the installation are locked and show their variable. "Send test ping"
  sends one ping now. A refused change lists the service's reasons under the buttons.
-->
<script lang="ts">
  import ActionRow from '$ui/ActionRow.svelte';
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import Stepper from '$ui/Stepper.svelte';
  import Switch from '$ui/Switch.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import Why from '$ui/Why.svelte';
  import NotifyTestButton from './NotifyTestButton.svelte';
  import SaveNowTag from './SaveNowTag.svelte';
  import { ApiError, failureKind, saveNotifyConnection } from '$lib/core/api';
  import { actionKey } from '$lib/core/control.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema, ValidationIssue } from '$lib/core/types';
  import { issueText } from '$lib/settings/issues';
  import {
    DEADMAN_INTERVAL,
    deadmanAllowsHttp,
    deadmanBody,
    deadmanMinutes,
    deadmanUrlProblem,
    removeDeadman,
    secretIsSet,
  } from '$lib/settings/notify';
  import type { NotificationStatus } from '$lib/system/about';

  interface Props {
    config: ConfigDoc;
    schema: ConfigSchema;
    onsaved?: (config: ConfigDoc) => void;
    ontested?: (status: NotificationStatus) => void;
  }

  let { config, schema, onsaved, ontested }: Props = $props();

  const urlField = $derived(config.fields['notify_deadman_url']);
  const intervalField = $derived(config.fields['notify_deadman_interval_s']);
  const httpField = $derived(config.fields['notify_deadman_allow_http']);
  const urlSet = $derived(secretIsSet(config, 'notify_deadman_url'));
  const savedMinutes = $derived(deadmanMinutes(config));
  const savedHttp = $derived(deadmanAllowsHttp(config));
  const urlLocked = $derived(urlField?.locked === true);
  const intervalLocked = $derived(intervalField?.locked === true);
  const httpLocked = $derived(httpField?.locked === true);
  const stored = $derived(
    [urlField, intervalField, httpField].some((f) => f?.source === 'store' && !f.locked),
  );

  let url = $state('');
  let minutes = $state(5);
  let allowHttp = $state(false);
  let edited = $state(false);
  let saving = $state(false);
  let failure = $state<string | null>(null);
  let issues = $state<ValidationIssue[]>([]);
  let notice = $state<string | null>(null);

  $effect(() => {
    if (!edited) {
      minutes = savedMinutes;
      allowHttp = savedHttp;
    }
  });

  const urlBad = $derived(deadmanUrlProblem(url, allowHttp));
  const body = $derived(deadmanBody(config, url, minutes, allowHttp));
  const canSave = $derived(
    !saving &&
      !urlBad &&
      Object.keys(body).length > 0 &&
      !(urlLocked && intervalLocked && httpLocked),
  );

  async function save(remove = false): Promise<void> {
    failure = null;
    issues = [];
    notice = null;
    saving = true;
    try {
      const done = await saveNotifyConnection(remove ? removeDeadman(config) : body);
      url = '';
      edited = false;
      notice = remove ? t('notifyRemovedDeadman') : t('notifySavedDeadman');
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
  data-testid="notify-deadman-card"
  data-help="settings/notify.watchdog"
>
  <SectionHeader title={t('notifyDeadmanTitle')} level={2} testid="notify-deadman-title">
    {#snippet actions()}
      <SaveNowTag />
      {#if urlSet}
        <Pill tone="good" icon="check" testid="notify-deadman-status">{t('notifyStatusSet')}</Pill>
      {:else}
        <Pill tone="neutral" testid="notify-deadman-status">{t('notifyStatusOptional')}</Pill>
      {/if}
    {/snippet}
  </SectionHeader>
  <div class="muted intro" data-testid="notify-deadman-intro">
    <span>{t('notifyDeadmanIntro')}</span>
    <Why title={t('notifyDeadmanWhyTitle')} testid="notify-deadman-why">
      <p>{t('notifyDeadmanWhy1')}</p>
      <p>{t('notifyDeadmanWhy2')}</p>
      <p>{t('notifyDeadmanWhy3')}</p>
    </Why>
  </div>

  <div class="field" data-testid="notify-deadman-url-row" data-field="notify_deadman_url">
    <label for="notify-deadman-url-input">{t('cfg.notify_deadman_url.label')}</label>
    <TextInput
      id="notify-deadman-url-input"
      type="password"
      autocomplete="off"
      spellcheck={false}
      placeholder={urlSet ? '••••••••' : t('notifyDeadmanPlaceholder')}
      aria-describedby="notify-deadman-url-hint"
      invalid={Boolean(urlBad)}
      disabled={urlLocked}
      value={url}
      oninput={(e) => {
        url = e.currentTarget.value;
        edited = true;
      }}
      data-testid="notify-deadman-url"
    />
    <p class="hint" id="notify-deadman-url-hint">
      {urlLocked
        ? lockedText('notify_deadman_url')
        : urlSet
          ? t('notifyDeadmanStored')
          : t('cfg.notify_deadman_url.help')}
    </p>
    {#if urlBad}
      <p class="error" role="alert">{t(`notifyProblem_${urlBad}`)}</p>
    {/if}
  </div>

  <div
    class="field"
    data-testid="notify-deadman-interval-row"
    data-field="notify_deadman_interval_s"
  >
    <label for="notify-deadman-interval-input">{t('cfg.notify_deadman_interval_s.label')}</label>
    <div class="narrow">
      <Stepper
        id="notify-deadman-interval-input"
        value={minutes}
        step={1}
        min={DEADMAN_INTERVAL.min / 60}
        max={DEADMAN_INTERVAL.max / 60}
        label={t('cfg.notify_deadman_interval_s.label')}
        unit="min"
        disabled={intervalLocked}
        onchange={(value) => {
          minutes = Math.round(value);
          edited = true;
        }}
        testid="notify-deadman-interval"
      />
    </div>
    <p class="hint">
      {intervalLocked
        ? lockedText('notify_deadman_interval_s')
        : t('cfg.notify_deadman_interval_s.help')}
    </p>
  </div>

  <div class="field" data-testid="notify-deadman-http-row" data-field="notify_deadman_allow_http">
    <label for="notify-deadman-http-input">{t('cfg.notify_deadman_allow_http.label')}</label>
    <Switch
      id="notify-deadman-http-input"
      aria-describedby="notify-deadman-http-hint"
      checked={allowHttp}
      disabled={httpLocked}
      state={allowHttp ? t('on') : t('off')}
      onchange={(e) => {
        allowHttp = e.currentTarget.checked;
        edited = true;
      }}
      data-testid="notify-deadman-http"
    />
    <p class="hint" id="notify-deadman-http-hint">
      {httpLocked
        ? lockedText('notify_deadman_allow_http')
        : t('cfg.notify_deadman_allow_http.help')}
    </p>
  </div>

  <ActionRow>
    <Button
      type="button"
      variant="primary"
      busy={saving}
      disabled={!canSave}
      onclick={() => save()}
      data-testid="notify-deadman-save"
    >
      {saving ? t('notifySaving') : t('notifySave')}
    </Button>
    {#if stored}
      <Button
        type="button"
        variant="ghost"
        disabled={saving}
        onclick={() => save(true)}
        data-testid="notify-deadman-remove">{t('notifyRemoveDeadman')}</Button
      >
    {/if}
    <NotifyTestButton channel="deadman" disabled={!urlSet || saving} {ontested} />
  </ActionRow>

  {#if notice}
    <InlineMessage tone="ok" icon role="status" testid="notify-deadman-notice"
      >{notice}</InlineMessage
    >
  {/if}
  {#if failure}
    <InlineMessage tone="error" icon testid="notify-deadman-failure">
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
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-1) var(--space-2);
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
  .narrow {
    max-width: 12rem;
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
  .issues {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
</style>
