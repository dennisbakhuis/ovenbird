<!--
  Comfort & away: the comfort target first (large stepper with the room now on a comfort-band
  meter), then boost, away and summer mode, each with its switch in its header and its defaults
  below. The comfort target, the boost and away defaults and the summer threshold save straight
  away (quick save) when nothing else is in the draft.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import BandMeter from '$components/charts/BandMeter.svelte';
  import Field from '$components/settings/Field.svelte';
  import FeatureCard from '$components/settings/FeatureCard.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import ScheduleCard from '$components/settings/ScheduleCard.svelte';
  import Stepper from '$ui/Stepper.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { formatDelta } from '$lib/core/fieldFormat';
  import { formatNumber } from '$lib/core/format';
  import { settings, t } from '$lib/core/settings.svelte';
  import { featureSpec } from '$lib/settings/features';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';

  interface Props {
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { ctl, schema, config }: Props = $props();

  const HALF_BAND_K = 0.5;
  const MANUAL = ['boost', 'away'] as const;

  const locale = $derived(settings.language);
  const room = $derived(ctl.control?.room ?? null);
  const comfortDef = $derived(schema.fields['control_comfort_c']);
  const issues = (id: string) => ({
    errors: cfg.validation?.errors.filter((e) => e.field === id) ?? [],
    warnings: cfg.validation?.warnings.filter((e) => e.field === id) ?? [],
  });
</script>

<Card
  bare
  class="room-section-card room-section-comfort"
  data-testid="comfort-card"
  data-help="settings/room.comfort"
>
  <Field id="control_comfort_c" {schema} {config} {draft} wide {...issues('control_comfort_c')}>
    {#snippet editor(api)}
      {@const target = typeof api.value === 'number' ? api.value : null}
      <div class="comfort-row">
        <div class="stepper">
          <Stepper
            id="field-control_comfort_c"
            value={target ?? 21}
            step={comfortDef?.step ?? 0.1}
            min={comfortDef?.min ?? undefined}
            max={comfortDef?.max ?? undefined}
            label={t('cfg.control_comfort_c.label')}
            unit="°C"
            size="lg"
            disabled={api.disabled}
            invalid={api.invalid}
            onchange={(v) => api.set(v)}
            testid="comfort-stepper"
          />
        </div>
        <div class="meter">
          {#if target !== null && room?.value !== null && room?.value !== undefined}
            <p class="now">
              {t('roomNowValue', { value: formatNumber(room.value, 1, locale) })}
              <span class="delta">{formatDelta(target, room.value, locale)}&#8239;K</span>
            </p>
            <BandMeter
              label={t('roomNowLabel')}
              value={room.value}
              {target}
              low={target - HALF_BAND_K}
              high={target + HALF_BAND_K}
              showValue={false}
            />
          {:else}
            <p class="muted">{t('roomStatusNone')}</p>
          {/if}
        </div>
      </div>
    {/snippet}
  </Field>
</Card>

{#each MANUAL as id (id)}
  <FeatureCard spec={featureSpec(id)} {schema} {config} group="manual" help="{id}.switch" />
{/each}
<ScheduleCard {schema} {config} />
<FeatureCard spec={featureSpec('summer')} {schema} {config} group="summer" help="summer.switch" />
<FixedFields {schema} {config} section="comfort" />

<style>
  :global(.room-section-card) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .comfort-row {
    display: grid;
    grid-template-columns: minmax(12rem, 16rem) minmax(0, 1fr);
    gap: var(--space-3) var(--space-5);
    align-items: center;
  }
  .meter {
    min-width: 0;
  }
  .now {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin: 0;
    font-weight: var(--fw-semibold);
  }
  .delta {
    padding: 0 0.45rem;
    border-radius: var(--radius-pill);
    background: var(--surface-2);
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  @container main (max-width: 40rem) {
    .comfort-row {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
