<!--
  Settings: the overview (search, a line per section, what is switched on), then one page per
  section. Desktop (wide main container) has a section rail on the left; narrow screens get a
  section picker instead of a clipped tab row. A `?field=<key>` link opens the fold that holds
  the field, scrolls it into view and highlights it briefly; following the same link again
  highlights it again. A `?field=` link without a section (made before the schema loaded) moves
  on to the field's section once the schema is known. For a field the section shows only under a condition (the fixed water
  temperature with the heating curve off, say) it says when the field is shown instead. The draft bar sits fixed at the
  bottom; the app shell keeps the last field reachable above it.
-->
<script lang="ts">
  import { tick } from 'svelte';
  import Card from '$ui/Card.svelte';
  import Select from '$ui/Select.svelte';
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import { acknowledgeReset } from '$lib/core/api';
  import { cfg } from '$lib/core/cfg.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { actionKey, classifyError } from '$lib/core/control.svelte';
  import { draft } from '$lib/core/draft.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { buildHash, router } from '$lib/core/router.svelte';
  import { sectionOf, SECTIONS, type SectionId } from '$lib/core/schema';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { featureStatus } from '$lib/settings/featureStatus.svelte';
  import {
    hiddenField,
    sectionChanges,
    sectionOfField,
    type ShownWhen,
  } from '$lib/settings/sections';
  import AlertsSection from './settings/AlertsSection.svelte';
  import AppSection from './settings/AppSection.svelte';
  import ComfortSection from './settings/ComfortSection.svelte';
  import ConnectionsSection from './settings/ConnectionsSection.svelte';
  import DataSection from './settings/DataSection.svelte';
  import HeatingSection from './settings/HeatingSection.svelte';
  import HouseSection from './settings/HouseSection.svelte';
  import Overview from './settings/Overview.svelte';
  import ProtectionSection from './settings/ProtectionSection.svelte';
  import QuietSection from './settings/QuietSection.svelte';
  import SensorsSection from './settings/SensorsSection.svelte';
  import StoveSection from './settings/StoveSection.svelte';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  $effect(() => {
    void cfg.loadSchema();
  });

  const section = $derived(sectionOf(router.location.sub[0]));
  const schema = $derived(cfg.schema);
  const config = $derived(ctl.config);
  const missing = $derived(cfg.schemaState === 'missing' || ctl.configMissing);
  const sectionName = (id: SectionId) => t(`section_${id}` as 'section_comfort');
  const changes = (id: SectionId) => sectionChanges(schema, draft.changes, id);
  const field = $derived(router.location.query['field']);
  const backToSetup = $derived(router.location.query['return'] === 'setup');
  /** This device keeps its preferences in the browser: it shows, and stays mounted, without the configuration. */
  const ownPrefs = $derived(section?.id === 'app');

  $effect(() => {
    void ctl.config?.version;
    return featureStatus.watch();
  });

  const HIGHLIGHT_MS = 2400;
  let content = $state<HTMLElement | null>(null);

  const frame = () => new Promise((resolve) => requestAnimationFrame(() => resolve(null)));

  function find(id: string): HTMLElement | null {
    return content?.querySelector<HTMLElement>(`[data-field="${CSS.escape(id)}"]`) ?? null;
  }

  async function open(details: Iterable<HTMLDetailsElement>): Promise<void> {
    let opened = false;
    for (const node of details) {
      if (!node.open) {
        node.open = true;
        opened = true;
      }
    }
    if (opened) {
      await frame();
      await tick();
    }
  }

  let hidden = $state<{ id: string; when: ShownWhen } | null>(null);

  async function reveal(id: string): Promise<void> {
    hidden = null;
    const when = config ? hiddenField(id, (other) => draft.value(other, config)) : null;
    if (when) {
      hidden = { id, when };
      return;
    }
    for (let i = 0; i < 40 && !find(id); i += 1) {
      const holder = content?.querySelector<HTMLElement>(`[data-fields~="${CSS.escape(id)}"]`);
      if (holder) await open(holder.querySelectorAll('details'));
      if (find(id)) break;
      await frame();
    }
    const target = find(id);
    if (!target) return;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    target.scrollIntoView({ block: 'center', behavior: still ? 'auto' : 'smooth' });
    target.classList.remove('field-highlight');
    void target.offsetWidth;
    target.classList.add('field-highlight');
    setTimeout(() => target.classList.remove('field-highlight'), HIGHLIGHT_MS);
    target
      .querySelector<HTMLElement>('input, select, textarea, button:not([aria-haspopup])')
      ?.focus({ preventScroll: true });
  }

  $effect(() => {
    const id = field;
    if (section || !id || !schema) return;
    const target = sectionOfField(schema, id);
    if (target) window.location.replace(buildHash('settings', [target], { field: id }));
  });

  let revealed = '';
  $effect(() => {
    const id = field;
    const key = `${section?.id ?? ''}?${id ?? ''}`;
    if (!id || !section || !schema || !config || !content) {
      revealed = '';
      hidden = null;
      return;
    }
    if (key === revealed) return;
    revealed = key;
    void tick().then(() => reveal(id));
  });

  function again(event: MouseEvent): void {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey) return;
    const link = (event.target as Element | null)?.closest?.('a[href]');
    const id = field;
    if (!link || !id || link.getAttribute('href') !== window.location.hash) return;
    void tick().then(() => reveal(id));
  }

  function pick(event: Event): void {
    const id = (event.currentTarget as HTMLSelectElement).value;
    router.navigate('settings', id === 'overview' ? [] : [id]);
  }

  let ackError = $state<string | null>(null);
  async function acknowledge(): Promise<void> {
    ackError = null;
    try {
      const done = await acknowledgeReset();
      ctl.config = done.config;
      void ctl.refresh();
    } catch (error) {
      ackError = t(actionKey(classifyError(error)));
    }
  }
</script>

<svelte:window onclick={again} />

<div class="page">
  {#if backToSetup}
    <p class="back-setup">
      <a href="#/setup" data-testid="settings-back-setup">
        <Icon name="chevronRight" size={16} class="flip" />{t('settingsBackToSetup')}
      </a>
    </p>
  {/if}
  <h1>
    {#if section}
      <a class="crumb" href={buildHash('settings')}>{t('settingsPageTitle')}</a>
      <span class="here"
        ><Icon name="chevronRight" size={18} /><span>{sectionName(section.id)}</span></span
      >
    {:else}
      {t('settingsPageTitle')}
    {/if}
  </h1>

  {#if missing && !ownPrefs}
    <Card bare data-testid="unavailable">
      <p>{t('unavailable')}</p>
    </Card>
  {:else if (!schema || !config) && !ownPrefs}
    <p class="muted" data-testid="settings-loading">
      {cfg.schemaState === 'failed' ? t('settingsFailed') : t('loading')}
    </p>
  {:else}
    {#if config?.reset_pending}
      <Card bare class="settings-reset" data-testid="reset-pending" role="alert">
        <p><Icon name="warning" size={18} />{t('resetPending')}</p>
        <Button type="button" variant="primary" onclick={acknowledge} data-testid="reset-ack">
          {t('resetAcknowledge')}
        </Button>
        {#if ackError}<p class="error">{ackError}</p>{/if}
      </Card>
    {/if}

    <div class="layout">
      <nav class="rail" aria-label={t('settingsTabs')} data-testid="settings-rail">
        <ul>
          <li>
            <a href={buildHash('settings')} aria-current={section ? undefined : 'page'}>
              <Icon name="settings" size={18} />
              <span class="label">{t('settingsOverview')}</span>
            </a>
          </li>
          {#each SECTIONS as s (s.id)}
            {@const n = changes(s.id)}
            <li>
              <a
                href={buildHash('settings', [s.id])}
                aria-current={section?.id === s.id ? 'page' : undefined}
                data-testid="rail-{s.id}"
              >
                <Icon name={s.icon} size={18} />
                <span class="label">{sectionName(s.id)}</span>
                {#if n > 0}<span class="count" aria-label={t('sectionChanges', { n })}>{n}</span
                  >{/if}
              </a>
            </li>
          {/each}
        </ul>
      </nav>

      <div class="content" bind:this={content}>
        {#if section}
          <label class="picker" data-testid="settings-picker">
            <span class="visually-hidden">{t('settingsPicker')}</span>
            <Icon name={section.icon} size={20} />
            <Select class="picker-select" block={false} value={section.id} onchange={pick}>
              <option value="overview">{t('settingsOverview')}</option>
              {#each SECTIONS as s (s.id)}
                {@const n = changes(s.id)}
                <option value={s.id}
                  >{sectionName(s.id)}{n > 0 ? ` · ${t('pickerChanges', { n })}` : ''}</option
                >
              {/each}
            </Select>
            <Icon name="chevronDown" size={18} />
          </label>
        {/if}

        {#if hidden && section}
          <p class="hidden-hint" role="status" data-testid="field-hidden-hint">
            <Icon name="info" size={18} />
            <span
              >{t('fieldHiddenHint', { name: tOpt(`cfg.${hidden.id}.label`) ?? hidden.id })}
              {t(hidden.when)}</span
            >
          </p>
        {/if}
        {#if ownPrefs}
          <AppSection />
        {:else if !schema || !config}
          <!-- unreachable: the branches above wait for both -->
        {:else if !section}
          <Overview {ctl} {schema} {config} />
        {:else if section.id === 'comfort'}
          <ComfortSection {ctl} {schema} {config} />
        {:else if section.id === 'quiet'}
          <QuietSection {schema} {config} />
        {:else if section.id === 'stove'}
          <StoveSection {ctl} {schema} {config} />
        {:else if section.id === 'alerts'}
          <AlertsSection {ctl} {schema} {config} />
        {:else if section.id === 'house'}
          <HouseSection {live} {schema} {config} />
        {:else if section.id === 'heating'}
          <HeatingSection {live} {ctl} {schema} {config} />
        {:else if section.id === 'sensors'}
          <SensorsSection {ctl} {schema} {config} />
        {:else if section.id === 'protection'}
          <ProtectionSection {live} {schema} {config} />
        {:else if section.id === 'connections'}
          <ConnectionsSection {live} {ctl} {schema} {config} />
        {:else if section.id === 'data'}
          <DataSection {ctl} {schema} {config} />
        {/if}
      </div>
    </div>
  {/if}
</div>

<style>
  .back-setup {
    margin: 0 0 var(--space-2);
  }
  .back-setup :global(.flip) {
    transform: rotate(180deg);
  }
  .back-setup a {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    min-height: var(--tap);
  }
  h1 {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--space-1);
  }
  h1 :global(.icon) {
    color: var(--muted);
  }
  .here {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
  }
  @container main (max-width: 52rem) {
    .here {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
    }
    .crumb {
      color: var(--text);
      font-weight: var(--fw-semibold);
    }
  }
  .crumb {
    display: inline-flex;
    align-items: center;
    color: var(--muted);
    text-decoration: none;
    font-weight: var(--fw-medium);
  }
  @media (--narrow), (pointer: coarse) {
    .crumb {
      min-height: var(--tap);
    }
  }
  .crumb:hover {
    color: var(--accent);
    text-decoration: underline;
  }
  .layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-5);
    align-items: start;
  }
  .rail {
    display: none;
  }
  .content {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .content > :global(p) {
    max-width: 60ch;
  }
  .picker {
    position: relative;
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--tap);
    padding: 0 var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--muted);
  }
  .picker:focus-within {
    outline: 3px solid var(--accent);
    outline-offset: 2px;
  }
  .picker :global(.picker-select) {
    padding: 0;
    flex: 1;
    min-width: 0;
    min-height: var(--tap);
    border: none;
    background: transparent;
    color: var(--text);
    font-weight: var(--fw-semibold);
    appearance: none;
    -webkit-appearance: none;
    cursor: pointer;
  }
  .picker :global(.picker-select:focus-visible) {
    outline: none;
  }
  .picker :global(.icon:last-child) {
    pointer-events: none;
  }
  @container main (min-width: 52rem) {
    .layout {
      grid-template-columns: 13.5rem minmax(0, 1fr);
    }
    .rail {
      display: block;
      position: sticky;
      top: var(--space-4);
    }
    .picker {
      display: none;
    }
  }
  .rail ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .rail a {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    min-height: var(--control-h);
    padding: 0 0.7rem;
    border-radius: var(--radius-control);
    color: var(--muted);
    text-decoration: none;
    font-weight: var(--fw-semibold);
  }
  .rail a:hover {
    background: var(--surface-2);
    color: var(--text);
  }
  .rail a[aria-current='page'] {
    background: var(--accent-soft);
    color: var(--accent);
  }
  .rail .label {
    flex: 1;
    min-width: 0;
  }
  .count {
    min-width: 1.3rem;
    padding: 0 0.35rem;
    border-radius: var(--radius-pill);
    background: var(--accent);
    color: var(--on-accent);
    font-size: var(--fs-caption);
    text-align: center;
  }
  :global(.settings-reset) {
    margin-bottom: var(--space-4);
    background: var(--warn-bg);
    color: var(--warn-text);
  }
  :global(.settings-reset) p {
    display: flex;
    gap: 0.4rem;
    margin-top: 0;
  }
  .error {
    color: var(--err-text);
  }
  .hidden-hint {
    display: flex;
    align-items: flex-start;
    gap: var(--space-2);
    margin: 0 0 var(--space-3);
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius);
    background: var(--surface-2);
    color: var(--text);
  }
  .hidden-hint :global(.icon) {
    flex: none;
    margin-top: 0.1rem;
    color: var(--muted);
  }
  .content :global(.field-highlight) {
    border-radius: var(--radius-sm);
    animation: field-highlight 2.4s ease-out;
  }
  @keyframes field-highlight {
    0%,
    40% {
      background: var(--status-manual-bg);
      box-shadow: 0 0 0 4px var(--status-manual-bg);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .content :global(.field-highlight) {
      animation: none;
      background: var(--status-manual-bg);
      box-shadow: 0 0 0 4px var(--status-manual-bg);
    }
  }
</style>
