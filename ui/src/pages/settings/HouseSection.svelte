<!--
  My house: the facts about the house (the only place they are edited), the heat-loss estimate
  that starts from them (its switch in its header, with a link to Insights → House), whether the
  app shows hot water with what the pump reports about its tank, and the weather forecast with
  the location it uses.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import FeatureCard from '$components/settings/FeatureCard.svelte';
  import FieldGroup from '$components/settings/FieldGroup.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import HouseFields from '$components/house/HouseFields.svelte';
  import Icon from '$ui/Icon.svelte';
  import { getSignal } from '$lib/core/derive';
  import { INSTALLED_SIGNAL, reportedInstalled } from '$lib/core/hotWater.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { FACTS_GROUP } from '$lib/house/settings';
  import { featureSpec } from '$lib/settings/features';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import WeatherPanel from './WeatherPanel.svelte';

  let { live, schema, config }: { live: LiveStore; schema: ConfigSchema; config: ConfigDoc } =
    $props();

  const tank = $derived(
    reportedInstalled(getSignal(live.snapshot, INSTALLED_SIGNAL)?.value) ??
      config.hot_water?.installed ??
      null,
  );
  const tankKey = $derived(
    tank === null ? 'hotWaterTank_unknown' : tank ? 'hotWaterTank_yes' : 'hotWaterTank_no',
  );
</script>

<Card bare as="div" class="stack" data-help="settings/house.area" data-testid="house-section">
  <section class="subset" data-testid="house-subset-facts" data-help="settings/house.facts">
    <h2>{tOpt(`group_${FACTS_GROUP}`)}</h2>
    <HouseFields {schema} {config} />
  </section>
</Card>

<FeatureCard spec={featureSpec('house_basics')} {schema} {config}>
  <p class="muted link">
    {t('houseSectionText')}
    <a href={buildHash('insights', ['house'])} data-testid="house-section-link"
      >{t('houseSectionLink')}<Icon name="chevronRight" size={16} /></a
    >
  </p>
</FeatureCard>

<Card bare as="div" class="stack" data-help="settings/pump-duty.hot-water">
  <FieldGroup {schema} {config} groups={['pump']} />
  <p class="tank muted" data-testid="hot-water-tank" data-installed={tank ?? 'unknown'}>
    {t(tankKey)}
  </p>
</Card>

<WeatherPanel {schema} {config} />
<FixedFields {schema} {config} section="house" />

<style>
  .subset {
    display: grid;
    gap: var(--space-2);
  }
  .subset h2 {
    margin: 0;
    font-size: var(--fs-caption);
    font-weight: var(--fw-semibold);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }
  .link {
    margin: 0;
  }
  a {
    display: inline-flex;
    align-items: center;
    gap: 0.15rem;
    font-weight: var(--fw-medium);
  }
  .tank {
    margin: var(--space-2) 0 0;
    font-size: var(--fs-caption);
  }
</style>
