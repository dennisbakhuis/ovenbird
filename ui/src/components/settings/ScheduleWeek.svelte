<!--
  ScheduleWeek: the week of the time schedule. Seven day rows of 24 hours (on a phone one day at a
  time, chosen with a day picker), each with a lane per thing the schedule sets: the room target as
  a warm band with its °C value (warmer colour, higher target), the quiet level, the pump's power
  (an off period is red with the word "off"), and the feature switches. A hatched band applies only
  while its conditions hold. Blank means nothing is scheduled. The periods come from
  `weekSegments`, the controller's own state-based rule, so unsaved edits show at once.

  Props: segments (Segment[]), nowMs, zone, entryHref (builds the link to an entry, optional).
  A11y: every band has its text as its label; the entry list below is the table view.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Segmented from '$ui/Segmented.svelte';
  import { weekMinuteOf } from '$lib/schedule/engine';
  import { degrees, weekdayName, whatText } from '$lib/schedule/text';
  import { translateOptional } from '$lib/i18n';
  import { settings, t, tOpt } from '$lib/core/settings.svelte';
  import { NARROW_QUERY } from '$lib/core/breakpoints';
  import { SLOTS, WEEKDAYS, type ScheduleSlot, type Segment } from '$lib/schedule/types';

  interface Props {
    segments: Segment[];
    nowMs: number;
    zone: string;
    onpick?: (entryId: number) => void;
  }

  let { segments, nowMs, zone, onpick }: Props = $props();

  const language = $derived(settings.language);
  const say = (key: string, params: Record<string, string | number> = {}) =>
    translateOptional(language, key, params) ?? key;
  const nowMin = $derived(weekMinuteOf(nowMs, zone));
  const todayIndex = $derived(Math.min(6, Math.floor(nowMin / 1440)));
  const lanes = $derived(SLOTS.filter((slot) => segments.some((s) => s.slot === slot)));

  let narrow = $state(
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia(NARROW_QUERY).matches
      : false,
  );
  $effect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const query = window.matchMedia(NARROW_QUERY);
    const sync = () => (narrow = query.matches);
    sync();
    query.addEventListener('change', sync);
    return () => query.removeEventListener('change', sync);
  });

  let picked = $state<number | null>(null);
  const day = $derived(picked ?? todayIndex);
  const rows = $derived(narrow ? [day] : [0, 1, 2, 3, 4, 5, 6]);

  const warmth = $derived.by(() => {
    const targets = segments.flatMap((s) =>
      s.slot === 'room' && s.targetC !== null ? [s.targetC] : [],
    );
    return { lo: Math.min(...targets), hi: Math.max(...targets) };
  });
  const mix = (segment: Segment): number => {
    if (segment.targetC === null || warmth.hi === warmth.lo) return 30;
    return 12 + ((segment.targetC - warmth.lo) / (warmth.hi - warmth.lo)) * 38;
  };

  const clock = (minute: number): string => {
    const m = minute % 1440;
    const text = `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
    return minute > 0 && m === 0 ? '24:00' : text;
  };

  function pieces(slot: ScheduleSlot, index: number) {
    const from = index * 1440;
    const to = from + 1440;
    return segments
      .filter((s) => s.slot === slot && s.endMin > from && s.startMin < to)
      .map((s) => ({
        segment: s,
        left: ((Math.max(s.startMin, from) - from) / 1440) * 100,
        width: ((Math.min(s.endMin, to) - Math.max(s.startMin, from)) / 1440) * 100,
        from: clock(Math.max(s.startMin, from) - from),
        to: clock(Math.min(s.endMin, to) - from),
      }));
  }

  function label(segment: Segment): string {
    return whatText(segment, language, say);
  }

  function shown(segment: Segment): string {
    if (segment.slot === 'room' && segment.targetC !== null)
      return degrees(segment.targetC, language);
    if (segment.slot === 'quiet') return `${segment.value ?? 0}`;
    return segment.value === 1 ? t('scheduleOn') : t('scheduleOff');
  }

  function tone(segment: Segment): string {
    if (segment.slot === 'room') return 'room';
    if (segment.slot === 'quiet') return segment.value === 0 ? 'none' : 'quiet';
    return segment.value === 1 ? 'on' : segment.slot === 'power' ? 'pump-off' : 'off';
  }

  const ticks = [0, 6, 12, 18, 24];
</script>

<div
  class="week"
  class:narrow
  data-testid="schedule-week"
  role="group"
  aria-label={t('scheduleWeekLabel')}
>
  {#if narrow}
    <Segmented
      label={t('scheduleDayPicker')}
      value={day}
      options={WEEKDAYS.map((name, i) => ({
        value: i,
        label: weekdayName(name, language),
        testid: `schedule-day-${name}`,
      }))}
      onchange={(next) => (picked = next)}
      size="sm"
      fill
      testid="schedule-day-picker"
    />
  {/if}
  <div class="axis" aria-hidden="true">
    <span class="gutter"></span>
    <span class="scale">
      {#each ticks as hour (hour)}
        <span style:left="{(hour / 24) * 100}%">{hour}</span>
      {/each}
    </span>
  </div>
  {#each rows as index (index)}
    <div
      class="row"
      data-testid="schedule-row-{WEEKDAYS[index]}"
      class:today={index === todayIndex}
    >
      <span class="gutter name">{weekdayName(WEEKDAYS[index]!, language)}</span>
      <div class="lanes">
        {#each lanes as slot (slot)}
          <div class="lane lane-{slot}" data-lane={slot}>
            {#if narrow}<span class="lane-name">{tOpt(`scheduleLane_${slot}`)}</span>{/if}
            <div class="track">
              {#each pieces(slot, index) as piece (piece.segment.startMin)}
                {@const s = piece.segment}
                {@const text = t('scheduleBandTitle', {
                  what: label(s),
                  from: piece.from,
                  to: piece.to,
                  id: s.entryId,
                })}
                <Button
                  variant="bare"
                  class="band {tone(s)}{s.conditional ? ' conditional' : ''}{piece.width >=
                  (narrow ? 9 : 11)
                    ? ' wide'
                    : ''}"
                  style="left: {piece.left}%; width: {piece.width}%;{s.slot === 'room'
                    ? ` background: color-mix(in srgb, var(--brand-clay) ${mix(s)}%, var(--surface));`
                    : ''}"
                  title={s.conditional ? `${text}${t('scheduleBandConditional')}` : text}
                  aria-label={s.conditional ? `${text}${t('scheduleBandConditional')}` : text}
                  data-entry={s.entryId}
                  data-slot={slot}
                  data-tone={tone(s)}
                  data-conditional={s.conditional}
                  onclick={() => onpick?.(s.entryId)}
                >
                  <span class="value">{shown(s)}</span>
                </Button>
              {/each}
              {#if index === todayIndex}
                <i
                  class="now"
                  style:left="{((nowMin - index * 1440) / 1440) * 100}%"
                  data-testid="schedule-now"
                  title={t('scheduleNowMarker')}
                ></i>
              {/if}
            </div>
          </div>
        {/each}
      </div>
    </div>
  {/each}
  <ul class="legend">
    {#each lanes as slot (slot)}
      <li><span class="swatch lane-swatch-{slot}"></span>{tOpt(`scheduleLane_${slot}`)}</li>
    {/each}
    {#if segments.some((s) => s.conditional)}
      <li><span class="swatch conditional-swatch"></span>{t('scheduleLegendConditional')}</li>
    {/if}
    {#if segments.some((s) => s.slot === 'power' && s.value === 0)}
      <li><span class="swatch pump-off-swatch"></span>{t('scheduleLegendOff')}</li>
    {/if}
  </ul>
</div>

<style>
  .week {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    min-width: 0;
    width: 100%;
  }
  .axis,
  .row {
    display: grid;
    grid-template-columns: 2.6rem minmax(0, 1fr);
    gap: var(--space-2);
    align-items: stretch;
  }
  .scale {
    position: relative;
    height: 1rem;
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .scale span {
    position: absolute;
    transform: translateX(-50%);
  }
  .scale span:first-child {
    transform: none;
  }
  .scale span:last-child {
    transform: translateX(-100%);
  }
  .name {
    font-size: var(--fs-body);
    font-weight: var(--fw-semibold);
    align-self: center;
  }
  .row.today .name {
    color: var(--accent);
  }
  .lanes {
    display: flex;
    flex-direction: column;
    gap: 1px;
    padding: 1px 0;
    border-top: 1px solid var(--border);
  }
  .lane-name {
    display: block;
    color: var(--muted);
    font-size: var(--fs-caption);
    margin-top: var(--space-1);
  }
  .track {
    position: relative;
    height: 1.7rem;
    background: var(--surface-2);
    border-radius: var(--radius-s);
  }
  .lane-quiet .track,
  .lane-power .track,
  .lane-stove .track,
  .lane-summer .track,
  .lane-day_shift .track {
    height: 1.15rem;
  }
  .narrow .track {
    height: 2.4rem;
  }
  .track :global(.band) {
    position: absolute;
    top: 0;
    bottom: 0;
    min-width: 0;
    padding: 0 1px;
    border: none;
    border-right: 2px solid var(--surface);
    border-radius: var(--radius-s);
    font: inherit;
    font-size: var(--fs-caption);
    font-variant-numeric: tabular-nums;
    color: var(--text);
    overflow: hidden;
    white-space: nowrap;
    cursor: pointer;
    background: var(--surface-2);
  }
  .track :global(.band .value) {
    display: none;
  }
  .track :global(.band.wide .value) {
    display: inline;
  }
  .track :global(.band.quiet) {
    background: color-mix(in srgb, var(--series-quiet) 30%, var(--surface));
  }
  .track :global(.band.none) {
    background: transparent;
    color: var(--muted);
  }
  .track :global(.band.on) {
    background: var(--status-ok-bg);
    color: var(--status-ok);
  }
  .track :global(.band.off) {
    background: var(--status-unknown-bg);
    color: var(--status-unknown);
  }
  .track :global(.band.pump-off) {
    background: var(--status-stopped-bg);
    color: var(--status-stopped);
    font-weight: var(--fw-semibold);
    box-shadow: inset 0 0 0 1px var(--status-stopped);
  }
  .track :global(.band.conditional) {
    background-image: repeating-linear-gradient(
      135deg,
      transparent 0 5px,
      color-mix(in srgb, var(--text) 22%, transparent) 5px 7px
    );
    border-style: dashed;
    border-width: 0 2px 0 0;
  }
  .track :global(.band:hover),
  .track :global(.band:focus-visible) {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .now {
    position: absolute;
    top: -2px;
    bottom: -2px;
    width: 2px;
    transform: translateX(-50%);
    background: var(--accent);
    pointer-events: none;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-4);
    margin: var(--space-2) 0 0;
    padding: 0;
    list-style: none;
    color: var(--muted);
    font-size: var(--fs-caption);
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
  }
  .swatch {
    width: 0.9rem;
    height: 0.6rem;
    border-radius: var(--radius-2xs);
    background: var(--surface-2);
    border: 1px solid var(--border);
  }
  .lane-swatch-room {
    background: color-mix(in srgb, var(--brand-clay) 30%, var(--surface));
  }
  .lane-swatch-quiet {
    background: color-mix(in srgb, var(--series-quiet) 30%, var(--surface));
  }
  .lane-swatch-power,
  .pump-off-swatch {
    background: var(--status-stopped-bg);
    border-color: var(--status-stopped);
  }
  .lane-swatch-stove,
  .lane-swatch-summer,
  .lane-swatch-day_shift {
    background: var(--status-ok-bg);
  }
  .conditional-swatch {
    background-image: repeating-linear-gradient(
      135deg,
      transparent 0 3px,
      color-mix(in srgb, var(--text) 30%, transparent) 3px 4px
    );
  }
</style>
