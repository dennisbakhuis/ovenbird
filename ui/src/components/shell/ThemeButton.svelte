<!--
  The colour-scheme switch in the top bar: one tap moves automatic → light → dark → automatic.
  The icon shows the current choice (half circle, sun, moon), the label names it and the next
  one, and a polite live region says the new choice. Settings → This device has the same
  choice as a list.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Icon from '$ui/Icon.svelte';
  import { settings, t } from '$lib/core/settings.svelte';
  import type { ThemePreference } from '$lib/core/theme';
  import type { IconName } from '$lib/core/icons';

  const ORDER: ThemePreference[] = ['auto', 'light', 'dark'];
  const ICON: Record<ThemePreference, IconName> = { auto: 'contrast', light: 'sun', dark: 'moon' };
  const NAME = {
    auto: 'themeName_auto',
    light: 'themeName_light',
    dark: 'themeName_dark',
  } as const;

  let announced = $state('');

  const next = $derived(ORDER[(ORDER.indexOf(settings.theme) + 1) % ORDER.length] ?? 'auto');
  const name = (value: ThemePreference) => t(NAME[value]);
  const label = $derived(t('themeCycle', { current: name(settings.theme), next: name(next) }));

  function cycle(): void {
    settings.setTheme(next);
    announced = t('themeNow', { current: name(settings.theme) });
  }
</script>

<Button
  class="tool hit theme-tool"
  aria-label={label}
  title={label}
  onclick={cycle}
  data-testid="theme-button"
  data-theme-choice={settings.theme}
>
  <Icon name={ICON[settings.theme]} size={20} />
</Button>
<span class="visually-hidden" aria-live="polite" data-testid="theme-announce">{announced}</span>
