<!--
  Notifications section: where alarms go besides this app. Telegram (bot token and chat id) and the
  Home Assistant notify service are connections, each saved with its own `PUT config/notify` (admin);
  what is sent (lowest severity, events, language) are ordinary settings that go into the draft and
  are applied through review. A pointer to Advanced → Health, where the test is sent and each
  channel's state shows. ntfy stays in the environment and is only mentioned.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import SectionHeader from '$ui/SectionHeader.svelte';
  import Field from '$components/settings/Field.svelte';
  import NotifyConnectionCard from '$components/settings/NotifyConnectionCard.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { t } from '$lib/core/settings.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';

  interface Props {
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { ctl, schema, config }: Props = $props();

  const SETTINGS = ['notify_min_severity', 'notify_events', 'notify_language'] as const;
  const known = $derived(SETTINGS.filter((id) => schema.fields[id]));

  function saved(next: ConfigDoc): void {
    ctl.config = next;
    void ctl.refresh();
  }

  const issues = (id: string) => ({
    errors: cfg.validation?.errors.filter((e) => e.field === id) ?? [],
    warnings: cfg.validation?.warnings.filter((e) => e.field === id) ?? [],
  });
</script>

<p class="muted intro" data-testid="notify-intro" data-help="settings/notify.intro">
  {t('notifyIntro')}
  {t('notifyNtfyNote')}
</p>

<NotifyConnectionCard channel="telegram" {config} {schema} onsaved={saved} />
<NotifyConnectionCard channel="home_assistant" {config} {schema} onsaved={saved} />

{#if known.length > 0}
  <Card
    bare
    as="div"
    class="notify-what"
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

<Card bare as="div" class="notify-test" data-testid="notify-test-pointer">
  <p class="muted">{t('notifyTestHint')}</p>
  <a href={buildHash('advanced', ['health'])} data-testid="notify-system-link"
    >{t('notifyTestLink')}<Icon name="chevronRight" size={16} /></a
  >
</Card>

<style>
  :global(.notify-what),
  :global(.notify-test) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  p {
    margin: 0;
  }
  a {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    font-weight: var(--fw-medium);
  }
</style>
