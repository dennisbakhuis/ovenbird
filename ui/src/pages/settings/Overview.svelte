<!--
  Settings overview: a search box over every setting (labels in English and Dutch, help, config
  keys, section names and synonyms; a result opens the field in its section), a way into the
  setup guide, then one line per section with its current values (not a description) and a dot
  for unsaved changes, then a read-only "What's switched on" list whose entries open each
  feature's switch.
-->
<script lang="ts">
  import Card from '$ui/Card.svelte';
  import Icon from '$ui/Icon.svelte';
  import Pill from '$ui/Pill.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import { asCurve } from '$lib/core/curve';
  import { draft } from '$lib/core/draft.svelte';
  import { asWindows, curveText, formatValue } from '$lib/core/fieldFormat';
  import { formatClock, formatNumber } from '$lib/core/format';
  import { buildHash } from '$lib/core/router.svelte';
  import { SECTIONS, type SectionId } from '$lib/core/schema';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';
  import { signalName } from '$lib/core/signalView';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import { loadAllLanguages, loadedDictionaries, type MessageKey } from '$lib/i18n';
  import { FEATURES, isSwitchedOn, stateTone } from '$lib/settings/features';
  import { featureStatus } from '$lib/settings/featureStatus.svelte';
  import { haHost } from '$lib/settings/ha';
  import { asMqttInputs } from '$lib/settings/mqtt';
  import { haConnectionSet, storedText } from '$lib/settings/notify';
  import { buildIndex, searchSettings } from '$lib/settings/search';
  import { fieldHash, hiddenField, sectionChanges } from '$lib/settings/sections';

  interface Props {
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { ctl, schema, config }: Props = $props();

  const locale = $derived(settings.language);
  const words = $derived({
    on: t('on'),
    off: t('off'),
    none: t('fieldNone'),
    forever: t('retentionForeverValue'),
  });
  const value = (id: string) => draft.value(id, config);
  const show = (id: string) => formatValue(schema.fields[id], value(id), locale, words);
  const num = (id: string, digits = 1) => {
    const v = value(id);
    return typeof v === 'number' ? formatNumber(v, digits, locale) : '–';
  };
  const label = (id: string) => tOpt(`cfg.${id}.label`) ?? id;
  const hiddenNow = (id: string) => hiddenField(id, (other) => draft.value(other, config));
  const sectionName = (id: SectionId) => t(`section_${id}` as MessageKey);

  let query = $state('');
  let dictionaries = $state(loadedDictionaries());
  $effect(() => {
    void loadAllLanguages().then((all) => (dictionaries = all));
  });
  const index = $derived(
    buildIndex(schema, dictionaries, {
      expert: settings.expert,
      simulation: config.fields['simulation']?.value === true,
    }),
  );
  const hits = $derived(searchSettings(index, query));
  const searching = $derived(query.trim().length >= 2);
  const hitHref = (section: SectionId, field: string | null) =>
    field ? fieldHash(schema, field) : buildHash('settings', [section]);

  const room = $derived(ctl.control?.room ?? null);
  const stove = $derived(ctl.control?.stove ?? null);
  const windows = $derived(asWindows(value('control_quiet_windows')) ?? []);
  const curveWords = $derived(curveText(asCurve(value('control_curve')) ?? [], locale));
  const emitter = $derived(String(value('control_emitter') ?? ''));
  const roomSignal = $derived.by(() => {
    const signal = value('control_room_signal');
    return typeof signal === 'string' && signal ? signalName(signal, undefined, tOpt) : null;
  });
  const broker = $derived.by(() => {
    const host = config.fields['mqtt_host']?.value;
    const port = config.fields['mqtt_port']?.value;
    return typeof host === 'string' && host ? (port ? `${host}:${String(port)}` : host) : null;
  });
  const haUrl = $derived(
    typeof config.fields['ha_url']?.value === 'string' ? config.fields['ha_url'].value : null,
  );
  const notifyChannels = $derived(
    [
      storedText(config, 'notify_ntfy_url') && config.fields['notify_ntfy_topic']?.value === 'set'
        ? t('notifyChannel_ntfy')
        : '',
      config.fields['notify_telegram_token']?.value === 'set' &&
      storedText(config, 'notify_telegram_chat_id')
        ? t('notifyChannel_telegram')
        : '',
      storedText(config, 'notify_ha_service') && haConnectionSet(config)
        ? t('notifyChannel_home_assistant')
        : '',
    ]
      .filter(Boolean)
      .join(' · '),
  );
  const severity = $derived(
    tOpt(`cfg.notify_min_severity.opt.${String(value('notify_min_severity'))}`) ??
      String(value('notify_min_severity') ?? '–'),
  );

  function summary(id: SectionId): string {
    switch (id) {
      case 'comfort':
        return room && room.value !== null
          ? t('overviewComfortLine', {
              target: num('control_comfort_c'),
              room: formatNumber(room.value, 1, locale),
            })
          : t('overviewComfortNoRoom', { target: num('control_comfort_c') });
      case 'quiet':
        if (value('control_quiet_enabled') === false) return t('off');
        return windows.length === 0
          ? t('quietNone')
          : windows
              .map((w) => t('quietWindowText', { start: w.start, end: w.end, level: w.level }))
              .join(' · ');
      case 'stove':
        if (value('control_stove_enabled') !== true) return t('off');
        return stove?.active && stove.since
          ? t('overviewStoveActive', { time: formatClock(stove.since, locale) })
          : t(value('control_stove_auto') === false ? 'overviewStoveManual' : 'overviewStoveAuto', {
              k: num('control_stove_backoff_k'),
            });
      case 'alerts':
        return `${notifyChannels || t('overviewNoChannel')} · ${t('overviewNotifyLine', { severity })}`;
      case 'house': {
        const area = value('house_floor_area_m2');
        return t('overviewHouseLine', {
          area: area === null || area === undefined ? '–' : num('house_floor_area_m2', 0),
          weather: value('weather_enabled') === true ? t('on') : t('off'),
        });
      }
      case 'heating':
        return `${tOpt(`cfg.control_emitter.opt.${emitter}`) ?? emitter} · ${
          value('control_weather_compensation') === false
            ? t('overviewFixedLine', { value: num('control_fixed_water_c') })
            : t('overviewCurveLine', { water: curveWords.water, outside: curveWords.outside })
        }`;
      case 'sensors':
        return `${roomSignal ?? t('overviewRoomNone')} · ${t('overviewMqttInputs', {
          n: asMqttInputs(value('mqtt_inputs')).length,
        })}`;
      case 'protection':
        return `${num('control_min_setpoint_c', 0)}–${num('control_max_supply_c', 0)} °C · ${t(
          'overviewBehaviour',
          { deadband: show('control_deadband_k'), dwell: show('control_dwell_s') },
        )}`;
      case 'connections':
        return `MQTT ${broker ?? '–'} · Home Assistant ${haHost(haUrl) ?? t('haStatusNotSet')}`;
      case 'data':
        return `v${config.version} · ${label('history_raw_days')} ${show('history_raw_days')}`;
      case 'app':
        return [
          settings.preference === 'auto'
            ? t('langAuto')
            : t(`langName_${settings.preference}` as MessageKey),
          t(`theme_${settings.theme}` as MessageKey),
          settings.expert ? t('expertView') : '',
        ]
          .filter(Boolean)
          .join(' · ');
    }
  }

  const features = $derived(
    FEATURES.map((spec) => ({
      spec,
      on: isSwitchedOn(spec, value(spec.switch)),
      entry: featureStatus.entry(spec.id),
    })),
  );
</script>

<div class="overview" data-testid="settings-overview">
  <div class="search" role="search" data-testid="settings-search" data-help="settings.search">
    <label for="settings-search-input" class="search-label">
      <Icon name="search" size={18} /><span>{t('settingsSearchLabel')}</span>
    </label>
    <TextInput
      id="settings-search-input"
      type="search"
      autocomplete="off"
      spellcheck={false}
      placeholder={t('settingsSearchPlaceholder')}
      bind:value={query}
      aria-describedby="settings-search-status"
      data-testid="settings-search-input"
    />
    <p id="settings-search-status" class="visually-hidden" aria-live="polite">
      {searching ? t('settingsSearchCount', { n: hits.length }) : ''}
    </p>
    {#if searching}
      {#if hits.length === 0}
        <p class="muted none" data-testid="settings-search-none">{t('settingsSearchNone')}</p>
      {:else}
        <ul class="hits" data-testid="settings-search-results">
          {#each hits as hit (`${hit.section}:${hit.field ?? ''}`)}
            <li>
              <a
                href={hitHref(hit.section, hit.field)}
                data-testid="settings-hit"
                data-field={hit.field ?? undefined}
                data-section={hit.section}
              >
                <span class="hit-name"
                  >{hit.field ? label(hit.field) : sectionName(hit.section)}</span
                >
                <span class="hit-where muted">
                  {sectionName(hit.section)}{#if settings.expert && hit.field}
                    · <code>{hit.field}</code>{/if}
                </span>
                {#if hit.field && hiddenNow(hit.field)}
                  <span class="hit-hidden muted" data-testid="settings-hit-hidden"
                    >{t(hiddenNow(hit.field)!)}</span
                  >
                {/if}
                <Icon name="chevronRight" size={16} />
              </a>
            </li>
          {/each}
        </ul>
      {/if}
    {/if}
  </div>

  <Card bare as="a" class="setup-link" href={buildHash('setup')} data-testid="overview-setup">
    <span class="tile"><Icon name="check" size={20} /></span>
    <span class="setup-text">
      <span class="name">{t('navSetup')}</span>
      <span class="muted">{t('overviewSetupLine')}</span>
    </span>
    <Icon name="chevronRight" size={18} />
  </Card>

  <ul class="sections" data-help="settings.cards" aria-label={t('settingsTabs')}>
    {#each SECTIONS as s (s.id)}
      {@const n = sectionChanges(schema, draft.changes, s.id)}
      <li>
        <a
          href={buildHash('settings', [s.id])}
          data-testid="section-{s.id}"
          data-help={s.id === 'data' ? 'settings.locked' : undefined}
        >
          <span class="tile"><Icon name={s.icon} size={20} /></span>
          <span class="text">
            <span class="name">
              {sectionName(s.id)}
              {#if n > 0}
                <span class="dot" title={t('sectionChanges', { n })}
                  ><span class="visually-hidden">{t('sectionChanges', { n })}</span></span
                >
              {/if}
            </span>
            <span class="line" data-testid="overview-{s.id}">{summary(s.id)}</span>
          </span>
          <Icon name="chevronRight" size={18} />
        </a>
      </li>
    {/each}
  </ul>

  <Card
    bare
    as="section"
    class="switched"
    testid="overview-features"
    aria-labelledby="switched-on"
    data-help="settings.switched"
  >
    <h2 id="switched-on">{t('overviewSwitchedOn')}</h2>
    <p class="muted intro">{t('overviewSwitchedOnIntro')}</p>
    <ul>
      {#each features as item (item.spec.id)}
        <li>
          <a
            href={fieldHash(schema, item.spec.switch)}
            data-testid="switched-{item.spec.id}"
            data-on={item.on}
          >
            <Icon name={item.spec.icon} size={18} />
            <span class="name">{t(`feature_${item.spec.id}` as MessageKey)}</span>
            {#if item.entry}
              <Pill tone={stateTone(item.entry.state)} size="sm">
                {t(`featureState_${item.entry.state}` as MessageKey)}
              </Pill>
            {:else}
              <Pill tone={item.on ? 'ok' : 'neutral'} size="sm">
                {item.on ? t('on') : t('off')}
              </Pill>
            {/if}
          </a>
        </li>
      {/each}
    </ul>
  </Card>
</div>

<style>
  .overview {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
  .search {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .search-label {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    font-weight: var(--fw-semibold);
  }
  .search-label :global(.icon) {
    color: var(--muted);
  }
  .none {
    margin: 0;
  }
  .hits,
  .sections,
  :global(.switched) ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .hits {
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    box-shadow: var(--shadow-card);
  }
  .hits li + li,
  .sections li + li {
    border-top: 1px solid var(--border);
  }
  .hits a {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 var(--space-2);
    min-height: var(--tap);
    padding: var(--space-1) var(--space-3);
    color: var(--text);
    text-decoration: none;
  }
  .hits a:hover .hit-name {
    color: var(--accent);
  }
  .hit-name {
    font-weight: var(--fw-semibold);
  }
  .hit-hidden {
    flex-basis: 100%;
    order: 3;
    font-size: var(--fs-caption);
  }
  .hit-where {
    flex: 1;
    font-size: var(--fs-caption);
  }
  .hit-where code {
    font-family: var(--font-mono);
  }
  :global(.setup-link) {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    color: var(--text);
    text-decoration: none;
  }
  :global(.setup-link):hover .name {
    color: var(--accent);
  }
  .setup-text {
    flex: 1;
    display: flex;
    flex-direction: column;
  }
  .setup-text .muted {
    font-size: var(--fs-caption);
  }
  .sections {
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    box-shadow: var(--shadow-card);
    overflow: hidden;
  }
  .sections a {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    min-height: var(--tap);
    padding: var(--space-2) var(--space-3);
    color: var(--text);
    text-decoration: none;
  }
  .sections a:focus-visible {
    outline-offset: -3px;
  }
  .sections a:hover {
    background: color-mix(in srgb, var(--surface-2) 50%, var(--surface));
  }
  .tile {
    flex: none;
    display: inline-grid;
    place-items: center;
    width: 2rem;
    height: 2rem;
    border-radius: var(--radius-control);
    background: var(--accent-soft);
    color: var(--accent);
  }
  .sections a > :global(.icon:last-child),
  :global(.setup-link) > :global(.icon:last-child) {
    color: var(--muted);
  }
  .sections a:hover .name {
    color: var(--accent);
  }
  .text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    font-weight: var(--fw-semibold);
  }
  .line {
    color: var(--muted);
    font-size: var(--fs-caption);
    font-variant-numeric: tabular-nums;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--accent);
  }
  :global(.switched) {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  :global(.switched) h2 {
    margin: 0;
    font-size: var(--fs-heading-section);
  }
  .intro {
    margin: 0;
    font-size: var(--fs-caption);
  }
  :global(.switched) ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(16rem, 100%), 1fr));
    gap: 0 var(--space-4);
  }
  :global(.switched) a {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: var(--tap);
    color: var(--text);
    text-decoration: none;
  }
  :global(.switched) a :global(.icon) {
    color: var(--muted);
  }
  :global(.switched) a .name {
    flex: 1;
    font-weight: var(--fw-medium);
  }
  :global(.switched) a:hover .name {
    color: var(--accent);
  }
</style>
