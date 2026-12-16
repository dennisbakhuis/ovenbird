<!--
  Setup: the setup guide (`#/setup`). Eight steps (heat pump, Home Assistant, room thermometer,
  heating type, heating curve, weather, notifications, comfort), each with a plain sentence, its
  state from the live facts (done, to do, optional, skipped) and a button to the exact setting,
  which brings the user back here (`?return=setup`). Then the phase track Watching, Trial run, In
  control from the control mode and `trial/status`, and the go-live checklist. Nothing blocks:
  the steps are a guide. `trial/status` refreshes every minute; an older service without it gets
  a calm line.
-->
<script lang="ts">
  import { poll } from '$lib/core/poll.svelte';
  import Card from '$ui/Card.svelte';
  import Checklist from '$components/trial/Checklist.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import { fetchTrialStatus, trialFormat, type TrialStatus } from '$lib/trial/trial';
  import Button from '$ui/Button.svelte';
  import Checkbox from '$ui/Checkbox.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';
  import { modeView } from '$lib/core/mode';
  import { buildHash } from '$lib/core/router.svelte';
  import { setupProgress } from '$lib/setup/progress.svelte';
  import {
    setupPhase,
    stepTarget,
    type SetupPhase,
    type SetupState,
    type SetupStepId,
  } from '$lib/setup/steps';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  const REFRESH_MS = 60_000;

  let status = $state<
    { phase: 'loading' } | { phase: 'failed' } | { phase: 'ok'; data: TrialStatus | null }
  >({ phase: 'loading' });
  let reloads = $state(0);

  const fmt = $derived(trialFormat(settings.language, live.clock));

  $effect(() => setupProgress.watch(ctl, live));
  $effect(() => setupProgress.settle());
  $effect(() => {
    void ctl.config?.version;
    void setupProgress.refreshVersions();
  });

  const PHASES: SetupPhase[] = ['watching', 'trial', 'control'];
  const STATE_TONE = {
    done: 'good',
    todo: 'warn',
    optional: 'neutral',
    skipped: 'neutral',
  } as const;
  const STATE_ICON = {
    done: 'check',
    todo: 'warning',
    optional: 'minus',
    skipped: 'minus',
  } as const;
  const trialState = $derived(status.phase === 'ok' ? (status.data?.summary?.state ?? null) : null);
  const track = $derived(
    setupPhase(modeView(ctl.control, ctl.decision, ctl.config).key, trialState),
  );
  const summary = $derived(setupProgress.summary);
  const steps = $derived(setupProgress.steps);

  function stepHref(id: SetupStepId): string {
    const { section, field } = stepTarget(id);
    return buildHash('settings', [section], { field, return: 'setup' });
  }

  function stateLabel(state: SetupState): string {
    return t(`setupState_${state}` as 'setupState_done');
  }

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

<Card title={t('setupStepsTitle')} icon="check" testid="setup-steps-card" help="setup.guide">
  {#if summary === null || steps === null}
    <p class="muted" data-testid="setup-loading">{t('loading')}</p>
  {:else}
    <p class="progress" data-testid="setup-progress">
      {t('setupProgress', { done: summary.done, total: summary.total })}
    </p>
    <div
      class="bar"
      role="progressbar"
      aria-label={t('setupStepsTitle')}
      aria-valuemin="0"
      aria-valuemax={summary.total}
      aria-valuenow={summary.done}
    >
      <span style:width="{(summary.done / summary.total) * 100}%"></span>
    </div>
    <ol class="steps" data-testid="setup-steps">
      {#each steps as step, index (step.id)}
        <li data-step={step.id} data-state={step.state} class="step {step.state}">
          <span class="mark" aria-hidden="true"
            ><Icon name={STATE_ICON[step.state]} size={18} /></span
          >
          <div class="text">
            <h3>
              <span class="num">{index + 1}.</span>
              {t(`setupStep_${step.id}` as 'setupStep_connect')}
              <Pill tone={STATE_TONE[step.state]} size="sm">{stateLabel(step.state)}</Pill>
            </h3>
            <p class="muted">{t(`setupStepText_${step.id}` as 'setupStepText_connect')}</p>
            {#if step.id === 'curve'}
              <Checkbox
                checked={setupProgress.curveReviewed}
                onchange={(event) => setupProgress.setCurveReviewed(event.currentTarget.checked)}
                data-testid="setup-curve-ok"
                label={t('setupCurveOk')}
              />
            {/if}
            <div class="row">
              <Button
                href={stepHref(step.id)}
                variant={step.state === 'todo' ? 'primary' : 'default'}
                size="sm"
                data-testid="setup-open-{step.id}"
              >
                {t(step.state === 'done' ? 'setupReview' : 'setupOpen')}
              </Button>
              {#if !step.required && step.state !== 'done'}
                <Button
                  variant="ghost"
                  size="sm"
                  onclick={() => setupProgress.skip(step.id, step.state !== 'skipped')}
                  data-testid="setup-skip-{step.id}"
                >
                  {step.state === 'skipped' ? t('setupUnskip') : t('setupSkip')}
                </Button>
              {/if}
            </div>
          </div>
        </li>
      {/each}
    </ol>
  {/if}
</Card>

<Card title={t('setupPhasesTitle')} icon="play" testid="setup-phases" help="setup.phases">
  <ol class="phases">
    {#each PHASES as item, index (item)}
      <li
        class="phase"
        class:current={item === track.phase}
        class:past={PHASES.indexOf(track.phase) > index}
        data-phase={item}
        aria-current={item === track.phase ? 'step' : undefined}
      >
        <strong
          >{item === 'trial' && track.paused
            ? t('setupPhaseTrialPaused')
            : t(`setupPhase_${item}` as 'setupPhase_watching')}</strong
        >
        <span class="muted">{t(`setupPhaseText_${item}` as 'setupPhaseText_watching')}</span>
      </li>
    {/each}
  </ol>
</Card>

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
  .progress {
    margin: 0;
    font-weight: var(--fw-semibold);
  }
  .bar {
    height: 0.5rem;
    border-radius: var(--radius-pill);
    background: var(--surface-2);
    border: 1px solid var(--border);
    overflow: hidden;
  }
  .bar span {
    display: block;
    height: 100%;
    background: var(--status-ok);
  }
  .steps,
  .phases {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-3);
  }
  .step {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: var(--space-3);
    padding-bottom: var(--space-3);
    border-bottom: 1px solid var(--border);
  }
  .step:last-child {
    border-bottom: none;
    padding-bottom: 0;
  }
  .step.done .mark {
    color: var(--status-ok);
  }
  .step.todo .mark {
    color: var(--status-limited);
  }
  .step .mark {
    color: var(--muted);
    padding-top: 0.15rem;
  }
  .text {
    display: grid;
    gap: var(--space-2);
    min-width: 0;
  }
  .text h3 {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-2);
    margin: 0;
    font-size: var(--fs-heading-sub);
  }
  .text p {
    margin: 0;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
  .phases {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .phase {
    display: grid;
    gap: 0.2rem;
    padding: var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius-control);
    background: var(--surface-2);
  }
  .phase.past {
    border-color: var(--status-ok);
  }
  .phase.current {
    border-color: var(--accent);
    background: var(--surface);
    box-shadow: 0 0 0 1px var(--accent);
  }
  @container main (max-width: 40rem) {
    .phases {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
