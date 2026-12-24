<!--
  Alerts & notifications: where alarms go besides this app and which alarms ovenbird raises.
  ntfy (server, topic, token), Telegram (bot token and chat id), the Home Assistant notify service
  and the watchdog ping (address, interval, plain http) are connections, each saved at once with
  its own `PUT config/notify` (admin) and each with its own test button; the channel status with
  "Send test" to every channel follows. What is sent (lowest severity, events, language) saves
  straight away (quick save) when nothing else is in the draft. Then the room-too-cold alarm, the
  start-count alarm (its switch in its header) and the defrost low-flow policy, which are ordinary
  settings.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import FeatureCard from '$components/settings/FeatureCard.svelte';
  import Field from '$components/settings/Field.svelte';
  import FieldGroup from '$components/settings/FieldGroup.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import NotifyConnectionCard from '$components/settings/NotifyConnectionCard.svelte';
  import NtfyCard from '$components/settings/NtfyCard.svelte';
  import WatchdogCard from '$components/settings/WatchdogCard.svelte';
  import NotificationsCard from '$components/system/NotificationsCard.svelte';
  import { failureKind } from '$lib/core/api';
  import { cfg } from '$lib/core/cfg.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { poll } from '$lib/core/poll.svelte';
  import { t } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import { retryAfter, type TestFailure } from '$lib/notify/notify';
  import { notifyHealth } from '$lib/notify/notifyHealth.svelte';
  import { featureSpec } from '$lib/settings/features';
  import {
    fetchNotifications,
    sendTestNotification,
    type NotificationStatus,
  } from '$lib/system/about';

  interface Props {
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { ctl, schema, config }: Props = $props();

  const SETTINGS = [
    'notify_min_severity',
    'notify_events',
    'notify_house_curve_proposal',
    'notify_language',
  ] as const;
  const COLD = ['safety_room_floor_k', 'safety_room_floor_sustain_s'];
  const board = $derived(
    schema.groups
      .flatMap((group) => (group.id === 'monitors' ? group.fields : []))
      .filter((id) => id.startsWith('board_')),
  );
  const known = $derived(SETTINGS.filter((id) => schema.fields[id]));
  const monitors = $derived(
    schema.groups
      .flatMap((group) => (group.id === 'monitors' ? group.fields : []))
      .filter((id) => !id.startsWith('safety_starts_') && !id.startsWith('board_')),
  );

  let status = $state<NotificationStatus | null | undefined>(undefined);
  let failed = $state(false);

  $effect(() => {
    void config.version;
    return poll(
      async (signal) => {
        try {
          status = await fetchNotifications(signal);
          notifyHealth.set(status);
          failed = false;
        } catch {
          if (!signal.aborted) failed = true;
        }
      },
      { intervalMs: 60_000 },
    );
  });

  async function test(): Promise<TestFailure | null> {
    try {
      const result = await sendTestNotification();
      status = result.status;
      notifyHealth.set(result.status);
      return null;
    } catch (error) {
      return { kind: failureKind(error), retryS: retryAfter(error) };
    }
  }

  function tested(next: NotificationStatus): void {
    status = next;
    notifyHealth.set(next);
  }

  function saved(next: ConfigDoc): void {
    ctl.config = next;
    void ctl.refresh();
  }

  const issues = (id: string) => ({
    errors: cfg.validation?.errors.filter((e) => e.field === id) ?? [],
    warnings: cfg.validation?.warnings.filter((e) => e.field === id) ?? [],
  });
</script>

<p class="muted intro" data-testid="notify-intro" data-help="settings/notify.what">
  {t('notifyIntro')}
</p>

<NtfyCard {config} {schema} onsaved={saved} ontested={tested} />
<NotifyConnectionCard channel="telegram" {config} {schema} onsaved={saved} ontested={tested} />
<NotifyConnectionCard
  channel="home_assistant"
  {config}
  {schema}
  onsaved={saved}
  ontested={tested}
/>
<WatchdogCard {config} {schema} onsaved={saved} ontested={tested} />
<NotificationsCard {status} {failed} ontest={test} settingsLink={false} />

{#if known.length > 0}
  <Card
    bare
    as="div"
    class="alerts-card"
    data-testid="notify-what"
    data-help="settings/notify.what"
  >
    <SectionHeader title={t('notifyWhatTitle')} level={2} testid="notify-what-title" />
    <p class="muted">{t('notifyWhatIntro')}</p>
    {#each known as id (id)}
      <Field {id} {schema} {config} {draft} {...issues(id)} />
    {/each}
  </Card>
{/if}

<Card bare as="div" class="alerts-card" data-testid="alerts-monitors">
  <SectionHeader title={t('alertsMonitorsTitle')} level={2} />
  <FieldGroup
    {schema}
    {config}
    groups={['monitors']}
    only={monitors.filter((id) => COLD.includes(id))}
    collapsed
    title={t('alertsRoomCold')}
    icon="thermometer"
    testid="room-monitor"
    helpTarget="settings/room.monitor"
  />
  <FieldGroup
    {schema}
    {config}
    groups={['monitors']}
    only={monitors.filter((id) => !COLD.includes(id))}
    collapsed
    title={t('alertsDefrost')}
    icon="snowflake"
    testid="defrost-monitor"
  />
  <FieldGroup
    {schema}
    {config}
    groups={['monitors']}
    only={board}
    collapsed
    title={t('alertsBoard')}
    icon="cpu"
    testid="board-monitor"
  />
</Card>

<FeatureCard
  spec={featureSpec('starts_alarm')}
  {schema}
  {config}
  group="monitors"
  help="starts-alarm.switch"
/>
<FixedFields {schema} {config} section="alerts" />

<style>
  :global(.alerts-card) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
</style>
