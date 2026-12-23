<!--
  ForecastRibbon: the next 24 hours from the hourly forecast as one compact horizontal strip. Each
  hour is a cell tinted by its temperature (--ribbon-cold to --ribbon-warm within the strip), with the hour, the
  temperature and a sky icon (sun, part cloud, cloud, clear or cloudy night). "Show as table" lists every hour
  with temperature, sunshine and cloud cover. While the weather forecast is switched off a calm
  hint links to its switch in Settings → My house; while it is on but has no hours, nothing shows.

  Props: forecast (ForecastPoint[] | null; null while loading or unavailable), off (weather is
  configured off), nowMs (service clock).
  A11y: the strip is a list with a text summary; every cell reads "14:00, 7 °C, sunny"; the table
  is the full alternative.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import Icon from '$ui/Icon.svelte';
  import { chartText } from '$lib/core/chartSummary';
  import { formatClock, formatNumber, timeLocale } from '$lib/core/format';
  import type { IconName } from '$lib/core/icons';
  import { minus } from '$lib/core/minus';
  import { settings, t } from '$lib/core/settings.svelte';
  import { hourLabel, ribbonHours, skyOf, tempShare, type SkyKind } from '$lib/home/ribbon';
  import type { ForecastPoint } from '$lib/core/types';

  interface Props {
    forecast: ForecastPoint[] | null;
    off: boolean;
    nowMs: number;
  }

  let { forecast, off, nowMs }: Props = $props();

  const SKY_ICON: Record<SkyKind, IconName | null> = {
    sun: 'sun',
    part: 'cloud',
    cloud: 'cloud',
    night_clear: 'moon',
    night_cloudy: 'cloud',
    unknown: null,
  };

  const locale = $derived(settings.language);
  const hours = $derived(ribbonHours(forecast, nowMs));
  let showTable = $state(false);

  const num = (value: number | null, digits = 0) =>
    value === null ? '–' : minus(formatNumber(value, digits, locale));
  const skyText = (kind: SkyKind) => t(`ribbonSky_${kind}`);
  const tint = (share: number | null) =>
    share === null
      ? 'var(--surface-2)'
      : `color-mix(in srgb, var(--ribbon-warm) ${Math.round(share * 100)}%, var(--ribbon-cold))`;
  const known = $derived(hours.flatMap((hour) => (hour.tempC === null ? [] : [hour.tempC])));
  const summary = $derived(
    known.length === 0
      ? t('ribbonTitle')
      : t('ribbonSummary', {
          n: hours.length,
          min: num(Math.min(...known)),
          max: num(Math.max(...known)),
        }),
  );
</script>

{#if off}
  <p class="hint" data-testid="forecast-off">
    <Icon name="cloud" size={16} />
    {t('forecastOff')}
    <a class="hit" href="#/settings/house?field=weather_enabled">{t('weatherDisabledLink')}</a>
  </p>
{:else if hours.length > 0}
  <Card title={t('ribbonTitle')} icon="cloud" testid="forecast-ribbon" help="home.forecast">
    {#snippet actions()}
      <Why title={t('ribbonTitle')}><p>{t('ribbonWhy')}</p></Why>
      <a class="more hit" href="#/insights/weather">{t('ribbonMore')}</a>
    {/snippet}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <ol class="strip" aria-label={summary} tabindex="0" data-testid="forecast-strip">
      {#each hours as hour (hour.t)}
        {@const kind = skyOf(hour)}
        {@const icon = SKY_ICON[kind]}
        <li
          style:background={tint(tempShare(hour.tempC, hours))}
          data-testid="ribbon-hour"
          aria-label={`${formatClock(hour.t, locale)}, ${num(hour.tempC)} °C, ${skyText(kind)}`}
        >
          <span class="hr" aria-hidden="true">{hourLabel(hour.t, timeLocale(locale))}</span>
          <span class="sky" aria-hidden="true"
            >{#if icon}<Icon name={icon} size={16} />{/if}</span
          >
          <span class="deg" aria-hidden="true">{num(hour.tempC)}°</span>
        </li>
      {/each}
    </ol>
    <Button
      variant="link"
      aria-expanded={showTable}
      onclick={() => (showTable = !showTable)}
      data-testid="ribbon-table-toggle"
      >{chartText(locale, showTable ? 'hideTable' : 'showTable')}</Button
    >
    {#if showTable}
      <div class="table-wrap" data-testid="ribbon-table">
        <table>
          <caption class="visually-hidden">{t('ribbonTitle')}</caption>
          <thead>
            <tr>
              <th scope="col">{chartText(locale, 'time')}</th>
              <th scope="col" class="num">{t('ribbonTemp')} (°C)</th>
              <th scope="col" class="num">{t('ribbonSun')} (W/m²)</th>
              <th scope="col" class="num">{t('ribbonCloud')} (%)</th>
            </tr>
          </thead>
          <tbody>
            {#each hours as hour (hour.t)}
              <tr>
                <th scope="row">{formatClock(hour.t, locale)}</th>
                <td class="num">{num(hour.tempC, 1)}</td>
                <td class="num">{num(hour.sunWm2)}</td>
                <td class="num">{num(hour.cloudPct)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </Card>
{/if}

<style>
  .strip {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: minmax(2.1rem, 1fr);
    gap: 0;
    margin: 0 0 var(--space-1);
    padding: 0;
    list-style: none;
    overflow-x: auto;
    border-radius: var(--radius-sm);
    scrollbar-width: thin;
  }
  li {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: var(--space-2) 0 var(--space-1);
    font-variant-numeric: tabular-nums;
  }
  .hr {
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .sky {
    display: inline-flex;
    min-height: 16px;
    color: var(--text);
  }
  .deg {
    font-weight: var(--fw-semibold);
  }
  .hint {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-1);
    margin: 0;
    color: var(--muted);
  }
  .more {
    display: inline-flex;
    align-items: center;
    min-height: 24px;
    padding-inline: var(--space-1);
    font-size: var(--fs-caption);
  }
  @media (--narrow) {
    .more {
      min-height: var(--tap);
    }
  }
  .table-wrap {
    max-height: 18rem;
    overflow: auto;
  }
  table {
    border-collapse: collapse;
    width: 100%;
  }
  th,
  td {
    padding: 0.15rem var(--space-2);
    text-align: left;
  }
  .num {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
</style>
