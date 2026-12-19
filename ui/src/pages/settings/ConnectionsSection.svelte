<!--
  Connections: the MQTT broker (test, then save; the service reverts a broker without HeishaMon
  data after 60 s) and Home Assistant (address and write-only token, test and save). Both save
  straight away instead of going through the settings draft; the cards say so.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Field from '$components/settings/Field.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import HaConnectionCard from '$components/settings/HaConnectionCard.svelte';
  import MqttConnectionCard from '$components/settings/MqttConnectionCard.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';

  interface Props {
    live: LiveStore;
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { live, ctl, schema, config }: Props = $props();

  const linkUp = $derived(live.snapshot?.links?.ha ?? null);

  function saved(next: ConfigDoc): void {
    ctl.config = next;
    void ctl.refresh();
  }

  function haSaved(next: ConfigDoc): void {
    saved(next);
    void cfg.loadSignals();
  }

  function settled(): void {
    void ctl.refresh();
    void cfg.loadSignals();
  }
</script>

<MqttConnectionCard {config} {schema} onsaved={saved} onsettled={settled} />
<HaConnectionCard {config} {schema} {linkUp} onsaved={haSaved} />
{#if schema.fields['heishamon_host']}
  <Card bare as="div" testid="heishamon-host">
    <Field
      id="heishamon_host"
      {schema}
      {config}
      {draft}
      errors={cfg.validation?.errors.filter((e) => e.field === 'heishamon_host') ?? []}
      warnings={cfg.validation?.warnings.filter((e) => e.field === 'heishamon_host') ?? []}
    />
  </Card>
{/if}
<FixedFields {schema} {config} section="connections" />
