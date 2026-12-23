<!--
  More: the phone's fifth tab. The setup guide, help (opens the drawer) and About (Advanced →
  Health), then, in expert view only, a link to every Advanced tab.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import VersionLink from '$components/shell/VersionLink.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { IconName } from '$lib/core/icons';
  import type { LiveStore } from '$lib/core/live.svelte';
  import { modeView } from '$lib/core/mode';
  import { ADVANCED_TABS, tabHash, type AdvancedTab } from '$lib/core/router.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import { help } from '$lib/help/store.svelte';
  import type { MessageKey } from '$lib/i18n';

  let { live, ctl }: { live: LiveStore; ctl: ControlStore } = $props();

  const ADVANCED: Record<AdvancedTab, { icon: IconName; line: MessageKey }> = {
    golive: { icon: 'play', line: 'moreGoliveLine' },
    shadow: { icon: 'eye', line: 'moreShadowLine' },
    replay: { icon: 'undo', line: 'moreReplayLine' },
    signals: { icon: 'chart', line: 'moreSignalsAbout' },
    health: { icon: 'check', line: 'moreHealthLine' },
    data: { icon: 'download', line: 'moreDataLine' },
    access: { icon: 'plug', line: 'moreAccessLine' },
  };

  const view = $derived(modeView(ctl.control, ctl.decision, ctl.config));
  const aboutLine = $derived(
    t('moreSystemLine', {
      mode: t(`modeShort_${view.key}` as MessageKey),
      state:
        live.snapshot === null
          ? '–'
          : live.snapshot.heishamon.alive
            ? t('heishamonOnline')
            : t('heishamonOffline'),
    }),
  );
  const signalCount = $derived(Object.keys(live.snapshot?.signals ?? {}).length);
  const advanced = $derived(
    ADVANCED_TABS.map((tab) => ({
      tab,
      href: tabHash('advanced', ADVANCED_TABS, tab),
      icon: ADVANCED[tab].icon,
      title: t(`tab_${tab}`),
      line:
        tab === 'signals' && signalCount
          ? t('moreSignalsCount', { n: signalCount })
          : t(ADVANCED[tab].line),
    })),
  );
</script>

<header class="head">
  <h1>{t('moreTitle')}</h1>
  <VersionLink version={live.health?.version ?? null} testid="more-version" prefix />
</header>

{#snippet entry(icon: IconName, title: string, line: string)}
  <span class="glyph"><Icon name={icon} size={22} /></span>
  <span class="text">
    <span class="title">{title}</span>
    <span class="line">{line}</span>
  </span>
  <Icon name="chevronRight" size={18} class="go" />
{/snippet}

<ul class="links" data-testid="more-links" data-help="more.links">
  <li>
    <Card bare as="a" class="more-link" href="#/setup" data-testid="more-setup">
      {@render entry('check', t('navSetup'), t('moreSetupLine'))}
    </Card>
  </li>
  <li>
    <Button
      variant="bare"
      class="card-like more-link"
      onclick={() => help.show()}
      aria-expanded={help.open}
      data-testid="more-help"
    >
      {@render entry('why', t('helpTitle'), t('moreHelpLine'))}
    </Button>
  </li>
  <li>
    <Card bare as="a" class="more-link" href="#/advanced/health" data-testid="more-about">
      {@render entry('info', t('navAbout'), aboutLine)}
    </Card>
  </li>
</ul>

{#if settings.expert}
  <h2 class="group" id="more-advanced">{t('navAdvanced')}</h2>
  <ul class="links" aria-labelledby="more-advanced" data-testid="more-advanced">
    {#each advanced as item (item.tab)}
      <li>
        <Card bare as="a" class="more-link" href={item.href} data-testid="more-advanced-{item.tab}">
          {@render entry(item.icon, item.title, item.line)}
        </Card>
      </li>
    {/each}
  </ul>
{/if}

<style>
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 0 var(--space-3);
  }
  .group {
    margin: var(--space-5) 0 var(--space-3);
    font-size: var(--fs-emph);
  }
  .links {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: var(--space-3);
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 20rem), 1fr));
  }
  .links :global(.card-like) {
    width: 100%;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: var(--card-pad);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  :global(.more-link) {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    min-height: 4.25rem;
    text-decoration: none;
    color: var(--text);
  }
  :global(.more-link:hover) {
    border-color: var(--accent);
  }
  .glyph {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.5rem;
    height: 2.5rem;
    border-radius: var(--radius);
    background: var(--surface-2);
    color: var(--accent);
    flex: none;
  }
  .text {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
    flex: 1;
    min-width: 0;
  }
  .title {
    font-weight: var(--fw-semibold);
    font-size: var(--fs-emph);
  }
  .line {
    color: var(--muted);
    font-size: var(--fs-body);
  }
  :global(.more-link) :global(.go) {
    color: var(--muted);
  }
</style>
