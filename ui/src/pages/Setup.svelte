<!--
  Setup: the setup guide (`#/setup`). For now the go-live checklist from live facts with a lead
  line; each item links to the page with its facts. Loads `trial/status` and refreshes every
  minute; an older service without it gets a calm line.
-->
<script lang="ts">
  import { poll } from '$lib/core/poll.svelte';
  import Card from '$ui/Card.svelte';
  import Checklist from '$components/trial/Checklist.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import { fetchTrialStatus, trialFormat, type TrialStatus } from '$lib/trial/trial';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  const REFRESH_MS = 60_000;

  let status = $state<
    { phase: 'loading' } | { phase: 'failed' } | { phase: 'ok'; data: TrialStatus | null }
  >({ phase: 'loading' });
  let reloads = $state(0);

  const fmt = $derived(trialFormat(settings.language, live.clock));

  $effect(() => {
    void reloads;
    return poll(
      async (signal) => {
        try {
          const data = await fetchTrialStatus(signal);
          if (!signal.aborted) status = { phase: 'ok', data };
        } catch {
          if (!signal.aborted && status.phase !== 'ok') status = { phase: 'failed' };
        }
      },
      { intervalMs: REFRESH_MS },
    );
  });
</script>

<h1>{t('setupTitle')}</h1>
<p class="lead muted" data-testid="setup-lead">{t('setupLead')}</p>

<Card
  title={t('trialChecklistTitle')}
  icon="check"
  testid="setup-checklist-card"
  help="system/trial.checklist"
>
  {#if status.phase === 'loading'}
    <p class="muted">{t('trialLoading')}</p>
  {:else if status.phase === 'failed'}
    <p class="muted">{t('trialFailed')}</p>
  {:else if status.data === null}
    <p class="muted" data-testid="trial-missing">{t('trialMissing')}</p>
  {:else}
    <Checklist
      status={status.data}
      {fmt}
      admin={ctl.admin}
      onadmin={(admin) => (ctl.admin = admin)}
      onchanged={() => (reloads += 1)}
    />
  {/if}
</Card>

<style>
  .lead {
    margin: 0 0 var(--space-3);
    max-width: 60rem;
  }
</style>
