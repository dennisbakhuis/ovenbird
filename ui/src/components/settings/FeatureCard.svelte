<!--
  FeatureCard: the block of one switchable feature inside its settings section. The header holds
  the feature's name, its state pill from `GET control/features`, an "Experimental" pill while an
  experimental feature is on, and its switch (the day shift gets off / shadow / on); a sentence
  says what it does. For an experimental feature (`spec.ack`) a checkbox accepts that it is
  experimental (`on` is offered only once it is ticked). Below come the feature's settings: the
  `children` when given, otherwise its own fields from `group` (basic in view, advanced in a fold).

  Props: spec (FeatureSpec), schema, config, group (schema group of the feature's fields),
  hide (field ids left out for now, such as the thresholds of the mode not chosen),
  children (custom body), headingLevel (2 or 3).
-->
<script lang="ts">
  import type { Snippet } from 'svelte';
  import Card from '$ui/Card.svelte';
  import Checkbox from '$ui/Checkbox.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Field from './Field.svelte';
  import FieldGroup from './FieldGroup.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { featureFieldIds, stateTone, type FeatureSpec } from '$lib/settings/features';
  import { featureStatus } from '$lib/settings/featureStatus.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';

  interface Props {
    spec: FeatureSpec;
    schema: ConfigSchema;
    config: ConfigDoc;
    group?: string;
    hide?: string[];
    headingLevel?: 2 | 3;
    help?: string;
    children?: Snippet;
  }

  let {
    spec,
    schema,
    config,
    group,
    hide = [],
    headingLevel = 2,
    help,
    children,
  }: Props = $props();

  const entry = $derived(featureStatus.entry(spec.id));
  const dayshift = $derived(featureStatus.dayshift);
  const own = $derived(featureFieldIds(schema, spec).filter((id) => !hide.includes(id)));
  const name = $derived(t(`feature_${spec.id}` as 'feature_stove'));
  const issues = (id: string) => ({
    errors: cfg.validation?.errors.filter((e) => e.field === id) ?? [],
    warnings: cfg.validation?.warnings.filter((e) => e.field === id) ?? [],
  });
  const notWorking = $derived(entry?.enabled === true && entry.state === 'off');
  const mode = $derived(String(draft.value(spec.switch, config) ?? 'off'));
  const acked = $derived(spec.ack === undefined || draft.value(spec.ack, config) === true);
  const ackLocked = $derived(spec.ack !== undefined && config.fields[spec.ack]?.locked === true);
  const onBlocked = $derived(!acked && mode !== 'on');
  const experimental = $derived(mode === 'on' && (entry?.experimental ?? spec.ack !== undefined));
  const modeOptions = $derived(
    (schema.fields[spec.switch]?.options ?? ['off', 'shadow', 'on']).map((value) => ({
      value,
      label: tOpt(`cfg.${spec.switch}.opt.${value}`) ?? value,
      disabled: value === 'on' && onBlocked,
      testid: `dayshift-mode-${value}`,
    })),
  );
  function acknowledge(checked: boolean): void {
    if (spec.ack) draft.set(spec.ack, checked, config);
  }
</script>

<Card
  bare
  as="section"
  class="feature"
  testid="feature-{spec.id}"
  data-state={entry?.state}
  data-help={help}
  aria-label={name}
>
  <header>
    <svelte:element this={`h${headingLevel}`} class="name">
      <Icon name={spec.icon} size={18} /><span>{name}</span>
    </svelte:element>
    <span class="pills">
      {#if experimental}
        <Pill tone="warn" testid="feature-experimental-{spec.id}">{t('featureExperimental')}</Pill>
      {/if}
      {#if entry}
        <Pill tone={stateTone(entry.state)} testid="feature-state-{spec.id}">
          {t(`featureState_${entry.state}` as 'featureState_off')}
        </Pill>
      {/if}
    </span>
    <div class="switch" class:wide={spec.threeWay} data-testid="feature-switch-{spec.id}">
      {#if spec.threeWay}
        <Field
          id={spec.switch}
          {schema}
          {config}
          {draft}
          hideLabel
          hideHelp
          {...issues(spec.switch)}
        >
          {#snippet editor(api)}
            <Segmented
              label={name}
              options={modeOptions}
              value={String(api.value ?? 'off')}
              onchange={(next) => api.set(next)}
              semantics="radio"
              appearance="joined"
              disabled={api.disabled}
              testid="dayshift-mode"
            />
          {/snippet}
        </Field>
      {:else}
        <Field
          id={spec.switch}
          {schema}
          {config}
          {draft}
          hideLabel
          hideHelp
          {...issues(spec.switch)}
        />
      {/if}
    </div>
  </header>
  <p class="what muted">{t(`featureHelp_${spec.id}` as 'featureHelp_stove')}</p>

  {#if spec.ack}
    <div class="ack" data-testid="feature-ack-{spec.id}" data-field={spec.ack}>
      <Checkbox
        checked={acked}
        disabled={ackLocked}
        label={t(`featureAck_${spec.id}` as 'featureAck_dayshift')}
        data-testid="feature-ack-input-{spec.id}"
        onchange={(e) => acknowledge(e.currentTarget.checked)}
      />
      {#if onBlocked}
        <p class="why" data-testid="feature-ack-why-{spec.id}">
          <Icon name="info" size={16} />{t('featureAckWhy')}
        </p>
      {/if}
    </div>
  {/if}
  {#if spec.threeWay && dayshift && dayshift.mode !== 'off'}
    <a class="see" href={buildHash('insights', ['why'])} data-testid="dayshift-see-now">
      {t('dayshiftSeeNow')}
      <Icon name="chevronRight" size={16} />
    </a>
  {/if}
  {#if notWorking}
    <p class="muted" data-testid="feature-not-working-{spec.id}">{t('featureNotWorking')}</p>
  {/if}

  {#if children}
    {@render children()}
  {:else if group && own.length > 0}
    <FieldGroup
      {schema}
      {config}
      groups={[group]}
      only={own}
      headings={false}
      more={t('featureMore')}
      testid="feature-fields-{spec.id}"
    />
  {/if}
</Card>

<style>
  :global(.feature) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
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
  .name :global(.icon) {
    color: var(--muted);
  }
  .what {
    margin: 0;
  }
  .switch {
    margin-left: auto;
  }
  .switch.wide {
    flex-basis: 100%;
    margin-left: 0;
  }
  .switch :global(.field) {
    padding: 0;
    border: none;
  }
  .switch :global(.field.inline) {
    grid-template-columns: auto auto;
    justify-content: start;
  }
  .switch :global(.field.inline .control) {
    justify-self: start;
  }
  .pills {
    display: inline-flex;
    flex-wrap: wrap;
    gap: var(--space-1);
  }
  .ack {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  .why {
    display: flex;
    align-items: flex-start;
    gap: var(--space-1);
    margin: 0;
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .why :global(.icon) {
    flex: none;
    margin-top: var(--space-1);
  }
  .see {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    align-self: flex-start;
    min-height: var(--control-h);
    font-weight: var(--fw-medium);
  }
</style>
