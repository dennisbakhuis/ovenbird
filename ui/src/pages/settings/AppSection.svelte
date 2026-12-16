<!--
  This device: the preferences this browser keeps for itself (language, theme, expert view), which
  apply at once and are not part of the configuration, then links to the setup guide and to
  About (Advanced → Health).
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import Switch from '$ui/Switch.svelte';
  import { buildHash } from '$lib/core/router.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import { THEME_PREFERENCES } from '$lib/core/theme';
  import { LANGUAGES, type LanguagePreference, type MessageKey } from '$lib/i18n';

  const LANGUAGE_OPTIONS: LanguagePreference[] = ['auto', ...LANGUAGES];

  const languageOptions = $derived(
    LANGUAGE_OPTIONS.map((option) => ({
      value: option,
      label: option === 'auto' ? t('langAuto') : t(`langName_${option}` as MessageKey),
      testid: `language-${option}`,
    })),
  );
  const themeOptions = $derived(
    THEME_PREFERENCES.map((option) => ({
      value: option,
      label: t(`theme_${option}` as MessageKey),
      testid: `theme-${option}`,
    })),
  );
</script>

<p class="muted intro">{t('appSectionIntro')}</p>

<Card bare as="div" class="app-prefs" testid="app-prefs">
  <fieldset class="choice">
    <legend><Icon name="globe" size={18} />{t('language')}</legend>
    <Segmented
      options={languageOptions}
      value={settings.preference}
      onchange={(option) => settings.setPreference(option)}
      semantics="radio"
      appearance="joined"
      name="ovenbird-language"
      label={t('language')}
      tint
    />
    {#if settings.preference === 'auto'}
      <p class="hint">
        {t('langBrowser', {
          language: t(`langName_${settings.browserLanguage}` as MessageKey),
        })}
      </p>
    {/if}
  </fieldset>
  <fieldset class="choice">
    <legend><Icon name="contrast" size={18} />{t('menuTheme')}</legend>
    <Segmented
      options={themeOptions}
      value={settings.theme}
      onchange={(option) => settings.setTheme(option)}
      semantics="radio"
      appearance="joined"
      name="ovenbird-theme"
      label={t('menuTheme')}
      tint
    />
  </fieldset>
  <div class="choice expert" data-help="settings.expert">
    <label class="expert-label" for="expert-view">
      <Icon name="cpu" size={18} />{t('expertView')}
    </label>
    <Switch
      id="expert-view"
      checked={settings.expert}
      onchange={(event) => settings.setExpert(event.currentTarget.checked)}
      state={settings.expert ? t('on') : t('off')}
      aria-describedby="expert-view-hint"
      data-testid="expert-view"
    />
    <p class="hint" id="expert-view-hint">{t('expertViewHint')}</p>
  </div>
</Card>

<Card bare as="div" class="app-links" testid="app-links">
  <a href={buildHash('setup')} data-testid="app-setup">
    <Icon name="check" size={18} /><span>{t('navSetup')}</span><Icon
      name="chevronRight"
      size={16}
    />
  </a>
  <a href={buildHash('advanced', ['health'])} data-testid="app-about">
    <Icon name="info" size={18} /><span>{t('appAbout')}</span><Icon name="chevronRight" size={16} />
  </a>
</Card>

<style>
  .intro {
    margin: 0;
  }
  :global(.app-prefs) {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
  .choice {
    border: none;
    margin: 0;
    padding: 0;
    min-width: 0;
  }
  legend,
  .expert-label {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    padding: 0;
    margin-bottom: var(--space-2);
    font-weight: var(--fw-semibold);
  }
  legend :global(.icon),
  .expert-label :global(.icon) {
    color: var(--muted);
  }
  .expert {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 0 var(--space-2);
  }
  .expert-label {
    margin-bottom: 0;
  }
  .hint {
    margin: var(--space-2) 0 0;
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .expert .hint {
    grid-column: 1 / -1;
    margin-top: 0;
  }
  :global(.app-links) {
    display: flex;
    flex-direction: column;
  }
  :global(.app-links) a {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--tap);
    font-weight: var(--fw-semibold);
    text-decoration: none;
  }
  :global(.app-links) a span {
    flex: 1;
  }
  :global(.app-links) a + a {
    border-top: 1px solid var(--border);
  }
</style>
