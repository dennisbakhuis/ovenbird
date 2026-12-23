<!--
  House: the heat loss of the house now, the heat the heat pump gives it, how the heat loss was
  measured and the heat production by outside temperature, then a link to Settings → My house,
  where the facts about the house (the owner's answers) are edited; while none is set, a line
  asks for them.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import HouseBasics from '$components/house/HouseBasics.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { t } from '$lib/core/settings.svelte';
  import { anyFactSet } from '$lib/house/settings';

  let { ctl }: { live: LiveStore; ctl: ControlStore } = $props();
</script>

<h1>{t('houseTitle')}</h1>
<p class="lead muted" data-help="house.basics">{t('houseLead')}</p>

<div class="grid" data-testid="house-page">
  <HouseBasics />
  <Card
    title={t('houseFactsInputTitle')}
    subtitle={t('houseFactsInputSubtitle')}
    icon="home"
    testid="house-facts-input"
    help="house.inputs"
    span={12}
  >
    {#if ctl.config && !anyFactSet(ctl.config)}
      <p class="intro" data-testid="house-facts-intro">{t('houseFactsInputIntro')}</p>
    {/if}
    <a class="go" href={buildHash('settings', ['house'])} data-testid="house-facts-link"
      >{t('houseFactsLink')}<Icon name="chevronRight" size={16} /></a
    >
  </Card>
</div>

<style>
  .lead {
    margin: calc(-1 * var(--space-2)) 0 var(--space-4);
    max-width: 48rem;
  }
  .intro {
    margin: 0 0 var(--space-2);
  }
  .go {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    min-height: var(--control-h);
    font-weight: var(--fw-medium);
  }
</style>
