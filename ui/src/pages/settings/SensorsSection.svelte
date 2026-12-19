<!--
  Sensors: the room sensor with its live status, its behaviour (type, step, intervals, the
  cross-check) collapsed by topic; the extra MQTT sensors (an ordinary setting that goes through
  the review, after which they appear in the sensor lists); and which Home Assistant entities
  ovenbird reads (read-only: the settings pick them, plus any the installation lists).
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import Field from '$components/settings/Field.svelte';
  import FieldGroup from '$components/settings/FieldGroup.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import MqttInputsEditor from '$components/settings/MqttInputsEditor.svelte';
  import RoomStatusCard from '$components/settings/RoomStatusCard.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { signalName } from '$lib/core/signalView';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import { asMqttInputs } from '$lib/settings/mqtt';
  import { fieldsOf } from '$lib/core/schema';

  interface Props {
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { ctl, schema, config }: Props = $props();

  const INPUTS = 'mqtt_inputs';
  const ON_CHANGE = new Set([
    'control_room_step_k',
    'control_room_alive_decay_start_s',
    'control_room_alive_decay_end_s',
    'control_room_silence_limit_s',
    'control_room_liveness_signals',
  ]);
  const PERIODIC = new Set(['control_room_report_interval_s']);

  $effect(() => {
    void config.version;
    void cfg.loadSignals();
  });

  const profile = $derived(String(draft.value('control_room_profile', config) ?? 'periodic'));
  const sensorFields = $derived(
    fieldsOf(schema, ['room'], ['basic', 'advanced']).filter(
      (id) =>
        id !== 'control_room_signal' &&
        id !== 'control_comfort_c' &&
        !(profile === 'on_change' ? PERIODIC : ON_CHANGE).has(id),
    ),
  );
  const room = $derived(ctl.control?.room ?? null);
  const nameOf = (signal: string) => {
    const lists = cfg.signals
      ? [cfg.signals.room, cfg.signals.liveness, cfg.signals.crosscheck]
      : [];
    const name = lists.flat().find((c) => c.signal === signal)?.name;
    return signalName(signal, name, tOpt);
  };
  const inputs = $derived(asMqttInputs(draft.value(INPUTS, config)));
  const base = $derived(config.fields['heishamon_base']?.value);
  const entities = $derived.by(() => {
    const value = config.fields['ha_entities']?.value;
    return Array.isArray(value) ? value.map(String) : [];
  });
  const issues = (id: string) => ({
    errors: cfg.validation?.errors.filter((e) => e.field === id) ?? [],
    warnings: cfg.validation?.warnings.filter((e) => e.field === id) ?? [],
  });
</script>

<Card bare class="sensors-card" data-testid="room-sensor-card" data-help="settings/room.sensor">
  <Field
    id="control_room_signal"
    {schema}
    {config}
    {draft}
    wide
    signals={cfg.signals}
    signalsState={cfg.signalsState}
    {...issues('control_room_signal')}
  />
  <RoomStatusCard {room} {nameOf} help="settings/room.status" />
  <FieldGroup
    {schema}
    {config}
    groups={['room']}
    only={sensorFields}
    collapsed
    title={t('roomSensorBehaviour')}
    level={2}
    icon="settings"
    testid="room-sensor-behaviour"
    helpTarget="settings/room.behaviour"
  />
</Card>

{#if schema.fields[INPUTS]}
  <Card bare as="div" class="sensors-card" data-testid="mqtt-inputs-card">
    <SectionHeader title={t('mqttInputsTitle')} level={2} testid="mqtt-inputs-title" />
    <p class="muted intro">{t('mqttInputsIntro')}</p>
    <Field
      id={INPUTS}
      {schema}
      {config}
      {draft}
      wide
      hideLabel
      helpTarget="settings/mqtt.inputs"
      {...issues(INPUTS)}
    >
      {#snippet editor(api)}
        <MqttInputsEditor
          {inputs}
          base={typeof base === 'string' ? base : undefined}
          errors={issues(INPUTS).errors}
          disabled={api.disabled}
          onchange={(next) => api.set(next)}
        />
      {/snippet}
    </Field>
  </Card>
{/if}

{#if schema.fields['grid_net_power_signal']}
  <Card bare as="div" class="sensors-card" data-testid="grid-solar" data-help="settings/ha.grid">
    <SectionHeader title={t('gridSolarTitle')} level={2} testid="grid-solar-title" />
    <p class="muted intro">{t('gridSolarIntro')}</p>
    <FieldGroup {schema} {config} groups={['grid']} headings={false} testid="grid-solar-fields" />
  </Card>
{/if}

<Card bare as="div" class="sensors-card" data-testid="ha-sensors" data-help="settings/ha.sensors">
  <SectionHeader title={t('haSensorsTitle')} level={2} />
  <p class="muted" data-testid="ha-pump-mqtt">{t('haPumpViaMqtt')}</p>
  <p class="muted">{t('haSensorsHint')}</p>
  {#if entities.length > 0}
    <p class="muted small" data-testid="ha-extra">
      {t('haExtraEntities', { list: entities.join(', ') })}
    </p>
  {/if}
</Card>

<FixedFields {schema} {config} section="sensors" />

<style>
  :global(.sensors-card) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
  .small {
    font-size: var(--fs-caption);
  }
</style>
