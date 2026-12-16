<!--
  SettingLink: a small gear that links to the setting behind a term or a limit
  (`#/settings/<section>?field=<key>`); the section scrolls to the field and highlights it.
  Renders nothing without a field.

  Props: field (config key | null).
  A11y: a link named "Open the setting: Heating curve".
-->
<script lang="ts">
  import Icon from '$ui/Icon.svelte';
  import { cfg } from '$lib/core/cfg.svelte';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { fieldHash } from '$lib/settings/sections';

  let { field }: { field: string | null } = $props();

  $effect(() => {
    void cfg.loadSchema();
  });

  const name = $derived(field ? (tOpt(`cfg.${field}.label`) ?? field) : '');
  const label = $derived(t('settingLinkLabel', { name }));
</script>

{#if field}
  <a
    class="setting-link"
    href={fieldHash(cfg.schema, field)}
    title={label}
    aria-label={label}
    data-testid="setting-link"
    data-setting={field}><Icon name="gear" size={14} /></a
  >
{/if}

<style>
  .setting-link {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 24px;
    min-height: 24px;
    color: var(--muted);
    vertical-align: middle;
  }
  .setting-link:hover {
    color: var(--accent);
  }
</style>
