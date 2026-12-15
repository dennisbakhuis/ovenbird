<!--
  EnvelopeProof: the recorded corrections of the HeishaMon envelope rule under the checklist's
  "Fallback rule seen acting" item, for an admin to review. The corrections are recognised from
  pump readings that come over the MQTT broker, which any device on it can send, so they only
  prove the rule once an admin confirmed them. Shows the count, the first and the last correction
  with their values and, once confirmed, who confirmed it and when. "Confirm as proof" (only while
  unconfirmed) and "Clear evidence" (asks first) call `POST trial/envelope-proof`; both are for an
  admin (disabled once a request was refused for the role).

  Props: check (the envelope_proof TrialCheck), fmt (TrialFormat), admin (null until known),
  onadmin(admin) (what a response taught about the role), onchanged() (reload the checklist).
-->
<script lang="ts">
  import ActionRow from '$ui/ActionRow.svelte';
  import Button from '$ui/Button.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import { failureKind } from '$lib/core/api';
  import { t } from '$lib/core/settings.svelte';
  import {
    envelopeProofFacts,
    sendEnvelopeProof,
    type EnvelopeCorrection,
    type EnvelopeProofAction,
    type TrialCheck,
    type TrialFormat,
  } from '$lib/trial/trial';

  interface Props {
    check: TrialCheck;
    fmt: TrialFormat;
    admin: boolean | null;
    onadmin: (admin: boolean) => void;
    onchanged: () => void;
  }

  let { check, fmt, admin, onadmin, onchanged }: Props = $props();

  const facts = $derived(envelopeProofFacts(check, fmt));
  let busy = $state(false);
  let asking = $state(false);
  let error = $state<string | null>(null);

  const line = (entry: EnvelopeCorrection) => t('envelopeProofCorrection', { ...entry });

  async function act(action: EnvelopeProofAction): Promise<void> {
    busy = true;
    error = null;
    try {
      await sendEnvelopeProof(action);
      onadmin(true);
      asking = false;
      onchanged();
    } catch (failure) {
      const kind = failureKind(failure);
      if (kind === 'forbidden' || kind === 'unauthorized') {
        onadmin(false);
        error = t('trialErrorForbidden');
      } else if (kind === 'conflict') {
        error = t('envelopeProofNothing');
      } else {
        error = t('trialErrorFailed');
      }
    }
    busy = false;
  }
</script>

<div class="proof" data-testid="envelope-proof" data-state={facts.state ?? ''}>
  {#if facts.state === 'recorded'}
    <p class="caption muted" data-testid="envelope-proof-lead">{t('envelopeProofLead')}</p>
  {/if}
  <p class="count" data-testid="envelope-proof-count">
    {t('envelopeProofCount', { n: facts.count })}
  </p>
  <dl>
    {#if facts.first}
      <dt>{t('envelopeProofFirst')}</dt>
      <dd data-testid="envelope-proof-first">{line(facts.first)}</dd>
    {/if}
    {#if facts.last}
      <dt>{t('envelopeProofLast')}</dt>
      <dd data-testid="envelope-proof-last">{line(facts.last)}</dd>
    {/if}
  </dl>
  {#if facts.confirmed}
    <p class="caption" data-testid="envelope-proof-confirmed">
      {t('envelopeProofConfirmedBy', {
        by: facts.confirmed.by,
        time: facts.confirmed.time,
        n: facts.confirmed.count,
      })}
    </p>
  {/if}
  {#if admin === false}
    <p class="caption muted" data-testid="envelope-proof-admin-only">
      {t('envelopeProofAdminOnly')}
    </p>
  {/if}
  {#if asking}
    <p data-testid="envelope-proof-clear-ask">{t('envelopeProofClearAsk')}</p>
    <ActionRow>
      <Button
        variant="danger"
        size="sm"
        onclick={() => act('clear')}
        disabled={admin === false || busy}
        {busy}
        data-testid="envelope-proof-clear-yes">{t('envelopeProofClearYes')}</Button
      >
      <Button size="sm" onclick={() => (asking = false)} disabled={busy}
        >{t('envelopeProofCancel')}</Button
      >
    </ActionRow>
  {:else}
    <ActionRow>
      {#if facts.state === 'recorded'}
        <Button
          variant="primary"
          size="sm"
          onclick={() => act('confirm')}
          disabled={admin === false || busy}
          {busy}
          data-testid="envelope-proof-confirm">{t('envelopeProofConfirm')}</Button
        >
      {/if}
      <Button
        size="sm"
        onclick={() => (asking = true)}
        disabled={admin === false || busy}
        data-testid="envelope-proof-clear">{t('envelopeProofClear')}</Button
      >
    </ActionRow>
  {/if}
  {#if error}<InlineMessage tone="error" testid="envelope-proof-error">{error}</InlineMessage>{/if}
</div>

<style>
  .proof {
    display: grid;
    gap: var(--space-1);
    margin-top: var(--space-1);
  }
  .proof p {
    margin: 0;
  }
  dl {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 0.1rem var(--space-2);
    margin: 0;
    font-size: var(--fs-caption);
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    overflow-wrap: anywhere;
  }
</style>
