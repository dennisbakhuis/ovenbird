<!--
  HouseCurveCard: Settings → Heating → House curve. The mode (off, advise, on) goes through the
  settings draft like any setting. Below it: the curve in use (what the house loses per degree),
  the candidate the nightly fit proposes with its uncertainty and how it would have done the
  last seven days, the reasons it is not offered yet, and the buttons Approve, Roll back and
  Refit. Approving and rolling back ask for confirmation; only an admin can use the buttons. The
  confirmation compares the candidate with the active curve, or with the configured heating curve
  on the first approval, and says when the figures take effect in mode on. Figures edited by hand
  after an approval carry an "edited by hand" badge.

  While mode on is locked (HOUSE_CURVE_ON_LOCKED), the On option is disabled with the
  reason below the switch.

  Props: ctl, schema, config.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import Modal from '$ui/Modal.svelte';
  import Pill from '$ui/Pill.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Why from '$ui/Why.svelte';
  import Field from './Field.svelte';
  import SourceBadges from '$components/housecurve/SourceBadges.svelte';
  import FieldGroup from './FieldGroup.svelte';
  import { failureKind } from '$lib/core/api';
  import { actionKey, type ControlStore } from '$lib/core/control.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { role } from '$lib/core/role.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { settings, t, tc, tOpt } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import {
    HOUSE_CURVE_ON_LOCKED,
    actionFailureKey,
    approvalShiftAt,
    approveHouseCurve,
    backtestSummary,
    bandOf,
    candidateShiftAt,
    canApprove,
    canRollback,
    numOr,
    refitHouseCurve,
    rollbackHouseCurve,
    shownParams,
    wattsPerDegree,
  } from '$lib/housecurve/housecurve';
  import { createHouseCurve } from '$lib/housecurve/useHouseCurve.svelte';
  import { notify } from '$ui/Banner.svelte';

  interface Props {
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { ctl, schema, config }: Props = $props();

  const MODE = 'control_house_curve_mode';
  const LIMITS = [
    'control_house_curve_max_deviation_k',
    'control_house_curve_integral_limit_k',
    'control_house_curve_target_rate_k_per_h',
    'control_house_curve_use_sun',
  ];

  const curve = createHouseCurve();
  $effect(() => curve.start());

  const lang = $derived(settings.language);
  const data = $derived(curve.state.data);
  const hasMode = $derived(schema.fields[MODE] !== undefined);
  const mode = $derived(String(draft.value(MODE, config) ?? 'off'));
  const params = $derived(data ? shownParams(data) : null);
  const candidate = $derived(data?.candidate ?? null);
  const backtest = $derived(data ? backtestSummary(data.backtest) : null);
  const isAdmin = $derived(role.admin ?? ctl.admin ?? false);
  const readOnlyWhy = $derived(isAdmin ? null : t('hcAdminOnly'));
  const LEAD = [
    'control_forecast_lead_enabled',
    'control_forecast_lead_h',
    'control_forecast_lead_weight_now',
    'control_forecast_lead_max_disagreement_k',
    'control_forecast_lead_max_age_s',
    'control_forecast_lead_bias_window_h',
    'control_forecast_lead_max_bias_k',
  ];
  const PARAMS = [
    'control_house_curve_h_w_per_k',
    'control_house_curve_g_w',
    'control_house_curve_sun_w_per_wm2',
    'control_house_curve_k_w_per_k',
    'control_house_curve_flow_lpm',
    'control_house_curve_flow_min_lpm',
    'control_house_curve_flow_max_lpm',
    'control_house_curve_c_full_k',
    'control_house_curve_c_cycle_k',
    'control_house_curve_q_full_w',
    'control_house_curve_candidate_id',
  ];
  const leadIds = $derived(LEAD.filter((id) => schema.fields[id] !== undefined));
  const paramIds = $derived(PARAMS.filter((id) => schema.fields[id] !== undefined));
  const limitIds = $derived(LIMITS.filter((id) => schema.fields[id] !== undefined));
  const shifts = $derived(
    data
      ? [-10, 0, 10].flatMap((outside) => {
          const shift = candidateShiftAt(data.curves, outside);
          return shift ? [{ outside, ...shift }] : [];
        })
      : [],
  );
  const approvalShifts = $derived(
    data
      ? [-10, 0, 10].flatMap((outside) => {
          const shift = approvalShiftAt(data.curves, outside);
          return shift ? [{ outside, ...shift }] : [];
        })
      : [],
  );
  const againstConfigured = $derived(approvalShifts[0]?.against === 'configured');
  const modeOptions = $derived(
    (schema.fields[MODE]?.options ?? ['off', 'advise', 'on']).map((value) => ({
      value,
      label: tOpt(`cfg.${MODE}.opt.${value}`) ?? value,
      testid: `hc-mode-${value}`,
      disabled: value === 'on' && HOUSE_CURVE_ON_LOCKED,
    })),
  );
  const onLocked = $derived(modeOptions.some((option) => option.disabled));

  let confirm = $state<'approve' | 'rollback' | null>(null);
  let busy = $state(false);
  let failure = $state<string | null>(null);

  const num = (v: number | null | undefined, digits = 1) => numOr(v, digits, lang);
  const activeBand = $derived(bandOf(params?.bands.h));
  const candidateBand = $derived(bandOf(candidate?.bands.h));

  async function run(action: 'approve' | 'rollback'): Promise<void> {
    if (!data) return;
    busy = true;
    failure = null;
    try {
      if (action === 'approve' && candidate) await approveHouseCurve(candidate.id);
      else await rollbackHouseCurve();
      notify(t(action === 'approve' ? 'hcApproved' : 'hcRolledBack'), {
        testid: `hc-${action}-done`,
      });
      confirm = null;
      curve.refresh();
      void ctl.refresh();
    } catch (error) {
      const kind = failureKind(error);
      failure = t(actionFailureKey(error, actionKey(kind)));
    } finally {
      busy = false;
    }
  }

  async function refit(): Promise<void> {
    busy = true;
    failure = null;
    try {
      await refitHouseCurve();
      notify(t('hcRefitStarted'), { testid: 'hc-refit-done' });
      curve.refresh();
    } catch (error) {
      failure = t(actionKey(failureKind(error)));
    } finally {
      busy = false;
    }
  }
</script>

<Card
  bare
  as="section"
  class="feature"
  testid="house-curve-card"
  data-mode={data?.mode}
  data-help="settings/house-curve.card"
  aria-label={t('hcCardTitle')}
>
  <header>
    <h2 class="name"><Icon name="chart" size={18} /><span>{t('hcCardTitle')}</span></h2>
    <span class="pills">
      {#if data}
        <Pill
          tone={data.mode === 'on' ? 'good' : data.mode === 'advise' ? 'info' : 'neutral'}
          testid="hc-card-mode"
        >
          {tc('hcMode_', data.mode)}
        </Pill>
        <Pill tone={data.status === 'fallback' ? 'warn' : 'plain'} testid="hc-card-status">
          {tc('hcStatus_', data.status)}
        </Pill>
      {/if}
    </span>
    <Why title={t('hcCardTitle')}><p>{t('hcCardWhy')}</p></Why>
  </header>
  <p class="what muted">{t('hcCardWhat')}</p>

  {#if hasMode}
    <div class="mode" data-help="settings/house-curve.mode" data-testid="hc-mode-switch">
      <Field id={MODE} {schema} {config} {draft} hideLabel hideHelp>
        {#snippet editor(api)}
          <Segmented
            label={t('hcModeLabel')}
            options={modeOptions}
            value={String(api.value ?? 'off')}
            onchange={(next) => api.set(next)}
            semantics="radio"
            appearance="joined"
            disabled={api.disabled}
            testid="hc-mode"
          />
        {/snippet}
      </Field>
      <p class="muted hint" data-testid="hc-mode-hint">{tc('hcModeHint_', mode)}</p>
      {#if onLocked}
        <p class="muted hint" data-testid="hc-mode-on-locked">
          {t('check_house_curve_on_locked')}
        </p>
      {/if}
    </div>
  {/if}

  {#if curve.state.phase === 'missing'}
    <p class="muted" data-testid="hc-card-missing">{t('hcMissing')}</p>
  {:else if curve.state.phase === 'failed'}
    <p class="muted" data-testid="hc-card-failed">{t('hcErrorText')}</p>
  {:else if data}
    <div class="summary" data-help="settings/house-curve.candidate" data-testid="hc-summary">
      {#if params && data.active}
        <p data-testid="hc-active">
          <strong>{t('hcActiveTitle')}</strong>
          {t('hcLossPerDegree', { h: num(wattsPerDegree(params) ?? 0, 0) })}
          {#if activeBand}
            <span class="muted">({num(activeBand[0], 0)} – {num(activeBand[1], 0)})</span>
          {/if}
          {#if data.active.edited}
            <Pill tone="warn" testid="hc-active-edited">{t('hcEdited')}</Pill>
          {/if}
        </p>
        {#if data.active.edited}
          <p class="muted" data-testid="hc-active-edited-why">{t('hcEditedWhy')}</p>
        {/if}
      {:else}
        <p class="muted" data-testid="hc-no-active">{t('hcNoActive')}</p>
      {/if}
      {#if candidate}
        <div class="candidate" data-testid="hc-candidate" data-credible={candidate.credible}>
          <p>
            <strong>{t('hcCandidateTitle')}</strong>
            <Pill tone={candidate.credible ? 'good' : 'warn'} testid="hc-candidate-credible">
              {candidate.credible ? t('hcCredible') : t('hcNotCredible')}
            </Pill>
          </p>
          <p data-testid="hc-candidate-loss">
            {t('hcLossPerDegree', { h: num(candidate.h_w_per_k, 0) })}
            {#if candidateBand}
              <span class="muted">({num(candidateBand[0], 0)} – {num(candidateBand[1], 0)})</span>
            {/if}
          </p>
          <p class="muted" data-testid="hc-candidate-days">
            {t('hcCandidateDays', {
              days: candidate.days_used ?? 0,
              span: num(candidate.span_k, 0),
              band: num(candidate.band_at_minus10_k, 1),
            })}
          </p>
          {#if shifts.length > 0}
            <ul class="shifts" data-testid="hc-candidate-shifts">
              {#each shifts as s (s.outside)}
                <li>
                  {t('hcShiftAt', {
                    outside: num(s.outside, 0),
                    from: num(s.active),
                    to: num(s.candidate),
                  })}
                </li>
              {/each}
            </ul>
          {/if}
          {#if backtest}
            <p data-testid="hc-backtest">
              {t('hcBacktest', {
                days: backtest.days,
                mean: num(backtest.meanAbsK, 1),
                worst: num(backtest.worstK, 1),
              })}
            </p>
          {/if}
          <SourceBadges params={candidate} />
        </div>
      {:else}
        <p class="muted" data-testid="hc-no-candidate">{t('hcNoCandidate')}</p>
      {/if}
    </div>

    <div class="reasons" data-help="settings/house-curve.reasons" data-testid="hc-reasons">
      {#if data.why_not.length > 0}
        <p><strong>{t('hcWhyNotTitle')}</strong></p>
        <ul>
          {#each data.why_not as reason (reason)}
            <li>{tc('hcWhyNot_', reason, { error: data.learner_error ?? '–' })}</li>
          {/each}
        </ul>
      {:else}
        <p class="muted">{t('hcWhyNotNone')}</p>
      {/if}
    </div>

    <div class="actions" data-help="settings/house-curve.approve" data-testid="hc-actions">
      <Button
        variant="primary"
        disabled={!isAdmin || !canApprove(data)}
        onclick={() => (confirm = 'approve')}
        data-testid="hc-approve"
      >
        {t('hcApprove')}
      </Button>
      <Button
        disabled={!isAdmin || !canRollback(data)}
        onclick={() => (confirm = 'rollback')}
        data-testid="hc-rollback"
      >
        {t('hcRollback')}
      </Button>
      <Button disabled={!isAdmin} onclick={refit} {busy} data-testid="hc-refit">
        {t('hcRefit')}
      </Button>
      <a class="go" href={buildHash('insights', ['house-curve'])} data-testid="hc-insights-link"
        >{t('hcSeeInsights')}<Icon name="chevronRight" size={16} /></a
      >
    </div>
    {#if readOnlyWhy}<p class="muted" data-testid="hc-admin-only">{readOnlyWhy}</p>{/if}
    {#if failure && confirm === null}<p class="error" role="alert">{failure}</p>{/if}
  {/if}

  {#if limitIds.length > 0}
    <FieldGroup
      {schema}
      {config}
      groups={['house_curve']}
      only={limitIds}
      headings={false}
      more={t('hcLimits')}
      testid="hc-limits"
    />
  {/if}
  {#if leadIds.length > 0}
    <FieldGroup
      {schema}
      {config}
      groups={['weather']}
      only={leadIds}
      headings={false}
      more={t('hcLeadMore')}
      testid="hc-lead"
    />
  {/if}
  {#if settings.expert && paramIds.length > 0}
    <FieldGroup
      {schema}
      {config}
      groups={['house_curve']}
      only={paramIds}
      headings={false}
      more={t('hcParamsMore')}
      testid="hc-params"
    />
  {/if}
</Card>

{#if confirm && data}
  <Modal
    title={t(confirm === 'approve' ? 'hcApproveTitle' : 'hcRollbackTitle')}
    onclose={() => (confirm = null)}
    testid="hc-confirm"
  >
    {#if confirm === 'approve' && candidate}
      <p>
        {t('hcApproveText', {
          h: num(candidate.h_w_per_k, 0),
          days: candidate.days_used ?? 0,
        })}
      </p>
      {#if approvalShifts.length > 0}
        {#if againstConfigured}<p class="muted" data-testid="hc-confirm-against-configured">
            {t('hcShiftAgainstConfigured')}
          </p>{/if}
        <ul class="shifts" data-testid="hc-confirm-shifts">
          {#each approvalShifts as s (s.outside)}
            <li>
              {t('hcShiftAt', {
                outside: num(s.outside, 0),
                from: num(s.from),
                to: num(s.to),
              })}
            </li>
          {/each}
        </ul>
      {/if}
      {#if data.mode === 'on'}<p data-testid="hc-confirm-next-tick">
          {t('hcApproveNextTick')}
        </p>{:else}<p class="muted">
          {t('hcApproveNotOn', { mode: tc('hcMode_', data.mode) })}
        </p>{/if}
    {:else if data.previous}
      <p>{t('hcRollbackText', { h: num(data.previous.h_w_per_k, 0) })}</p>
    {/if}
    {#if failure}<p class="error" role="alert" data-testid="hc-confirm-error">{failure}</p>{/if}
    {#snippet footer()}
      <Button onclick={() => (confirm = null)}>{t('cancel')}</Button>
      <Button
        variant="primary"
        {busy}
        onclick={() => run(confirm as 'approve' | 'rollback')}
        data-testid="hc-confirm-go"
      >
        {t(confirm === 'approve' ? 'hcApprove' : 'hcRollback')}
      </Button>
    {/snippet}
  </Modal>
{/if}

<style>
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1) var(--space-2);
  }
  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    margin: 0;
    font-size: var(--fs-emph);
  }
  .pills {
    display: inline-flex;
    gap: var(--space-1);
    margin-right: auto;
  }
  .what,
  .hint {
    margin: 0;
  }
  .mode,
  .summary,
  .reasons {
    display: grid;
    gap: var(--space-1);
  }
  .summary p,
  .reasons p,
  .candidate p {
    margin: 0;
  }
  .candidate {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-2) var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
  }
  .shifts {
    margin: 0;
    padding-left: var(--space-4);
    font-variant-numeric: tabular-nums;
  }
  .reasons ul {
    margin: 0;
    padding-left: var(--space-4);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .go {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    margin-left: auto;
    font-weight: var(--fw-medium);
  }
  .error {
    color: var(--status-stopped);
    margin: 0;
  }
</style>
