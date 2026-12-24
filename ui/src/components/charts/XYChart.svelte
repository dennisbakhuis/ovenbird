<!--
  XYChart: lines, bands and points over a numeric x axis (an outside temperature), for curves
  that are not time series. A line is a list of segments; a dashed segment marks a stretch that
  lies outside the data it was learned from. A band is a shaded range between two point lists.
  Points differ in shape as well as colour (dot, ring, cross). Vertical rules mark a range edge
  (dashed) and a marker names "now". Moving over the plot reads every line at that x below the
  chart; a table view lists the lines and the points.

  Props: title, xLabel, yLabel, lines (id, label, color, segments, width), bands (id, label,
  color, upper, lower), points (x, y, mark, label), marks (id -> label, color, shape, faded),
  rules (x, label), marker (x, y, label) | null, xDigits, digits, height (240), summary, table.
  A11y: role="img" with a generated summary, native tooltips on points, a table.
-->
<script lang="ts" module>
  export interface XYSegment {
    points: [number, number][];
    dashed?: boolean;
  }

  export interface XYLine {
    id: string;
    label: string;
    color: string;
    segments: XYSegment[];
    width?: number;
  }

  export interface XYBand {
    id: string;
    label: string;
    color: string;
    upper: [number, number][];
    lower: [number, number][];
  }

  export interface XYMark {
    label: string;
    color: string;
    shape: 'dot' | 'ring' | 'cross';
    faded?: boolean;
  }

  export interface XYPoint {
    x: number;
    y: number;
    mark: string;
    label: string;
  }

  export interface XYRule {
    x: number;
    label: string;
  }

  export interface XYMarker {
    x: number;
    y: number;
    label: string;
  }
</script>

<script lang="ts">
  import Button from '$ui/Button.svelte';
  import { axisFor, linearScale, niceTicks, type Point } from '$lib/core/chart';
  import { chartText, formatNum } from '$lib/core/chartSummary';
  import { settings } from '$lib/core/settings.svelte';

  interface Props {
    title: string;
    xLabel: string;
    yLabel: string;
    lines?: XYLine[];
    bands?: XYBand[];
    points?: XYPoint[];
    marks?: Record<string, XYMark>;
    rules?: XYRule[];
    marker?: XYMarker | null;
    xDigits?: number;
    digits?: number;
    height?: number;
    summary?: string;
    table?: boolean;
    testid?: string;
  }

  let {
    title,
    xLabel,
    yLabel,
    lines = [],
    bands = [],
    points = [],
    marks = {},
    rules = [],
    marker = null,
    xDigits = 0,
    digits = 1,
    height = 240,
    summary,
    table = true,
    testid = 'xychart',
  }: Props = $props();

  let showTable = $state(false);
  let measured = $state(0);
  let cursor = $state<number | null>(null);
  const lang = $derived(settings.language);
  const width = $derived(measured > 0 ? measured : 320);

  const LEFT = 54;
  const RIGHT = 12;
  const TOP = 14;
  const BOTTOM = 38;
  const R = 3.8;

  const flat = (items: [number, number][][]): Point[][] =>
    items.map((item) => item.map(([x, y]): Point => [x, y]));
  const lineLists = $derived(lines.flatMap((l) => flat(l.segments.map((s) => s.points))));
  const bandLists = $derived(bands.flatMap((b) => flat([b.upper, b.lower])));
  const pointList = $derived<Point[]>(points.map((p) => [p.x, p.y]));
  const allLists = $derived([...lineLists, ...bandLists, pointList]);
  const xAxis = $derived(
    axisFor(
      allLists.map((list) => list.map(([x]): Point => [0, x])),
      { pad: 0.02, snap: 1 },
    ) ?? { min: 0, max: 1 },
  );
  const yAxis = $derived(
    axisFor([...allLists, ...(marker ? [[[0, marker.y] as Point]] : [])], { pad: 0.08 }) ?? {
      min: 0,
      max: 1,
    },
  );
  const sx = $derived(linearScale(xAxis.min, xAxis.max, LEFT, Math.max(width - RIGHT, LEFT + 1)));
  const sy = $derived(linearScale(yAxis.min, yAxis.max, height - BOTTOM, TOP));
  const xTicks = $derived(niceTicks(xAxis.min, xAxis.max, Math.max(Math.floor(width / 64), 3), 1));
  const yTicks = $derived(niceTicks(yAxis.min, yAxis.max, 5, 0.5));
  const fmtX = (v: number) => formatNum(v, xDigits, lang);
  const fmt = (v: number) => formatNum(v, digits, lang);

  const path = (list: [number, number][]) =>
    list
      .map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${sx(x).toFixed(1)} ${sy(y).toFixed(1)}`)
      .join('');
  const bandPath = (band: XYBand) =>
    band.upper.length === 0
      ? ''
      : `${path(band.upper)}${[...band.lower]
          .reverse()
          .map(([x, y]) => `L${sx(x).toFixed(1)} ${sy(y).toFixed(1)}`)
          .join('')}Z`;

  function interpolate(list: [number, number][], x: number): number | null {
    if (list.length === 0) return null;
    const first = list[0] as [number, number];
    const last = list.at(-1) as [number, number];
    if (x < first[0] || x > last[0]) return null;
    const upper = list.findIndex(([px]) => px >= x);
    if (upper <= 0) return first[1];
    const a = list[upper - 1] as [number, number];
    const b = list[upper] as [number, number];
    return b[0] === a[0] ? b[1] : a[1] + ((b[1] - a[1]) * (x - a[0])) / (b[0] - a[0]);
  }
  const lineAt = (line: XYLine, x: number): number | null => {
    for (const segment of line.segments) {
      const v = interpolate(segment.points, x);
      if (v !== null) return v;
    }
    return null;
  };

  const readout = $derived(
    cursor === null
      ? null
      : {
          x: cursor,
          values: lines
            .map((line) => ({ label: line.label, value: lineAt(line, cursor as number) }))
            .filter((entry): entry is { label: string; value: number } => entry.value !== null),
        },
  );

  function move(event: PointerEvent): void {
    const box = (event.currentTarget as SVGElement).getBoundingClientRect();
    const x = sx.invert(event.clientX - box.left);
    cursor = Math.min(Math.max(x, xAxis.min), xAxis.max);
  }

  const present = $derived(Object.keys(marks).filter((id) => points.some((p) => p.mark === id)));
  const text = $derived(
    summary ??
      [
        title,
        ...lines.map((l) => l.label),
        ...present.map(
          (id) => `${points.filter((p) => p.mark === id).length} ${marks[id]?.label ?? id}`,
        ),
      ].join(', '),
  );
  const tableXs = $derived.by(() => {
    const xs = [
      ...new Set(lines.flatMap((l) => l.segments.flatMap((s) => s.points.map(([x]) => x)))),
    ].sort((a, b) => a - b);
    const step = Math.max(1, Math.ceil(xs.length / 12));
    return xs.filter((_, i) => i % step === 0);
  });
</script>

<div class="xy" bind:clientWidth={measured} data-testid={testid}>
  <svg
    viewBox="0 0 {width} {height}"
    {width}
    {height}
    role="img"
    aria-label={text}
    onpointermove={move}
    onpointerleave={() => (cursor = null)}
  >
    {#each yTicks as tick (tick)}
      <line x1={LEFT} x2={width - RIGHT} y1={sy(tick)} y2={sy(tick)} class="grid" />
      <text x={LEFT - 5} y={sy(tick) + 3} text-anchor="end" class="tick">{fmt(tick)}</text>
    {/each}
    {#each xTicks as tick (tick)}
      <text x={sx(tick)} y={height - BOTTOM + 14} text-anchor="middle" class="tick"
        >{fmtX(tick)}</text
      >
    {/each}
    <line x1={LEFT} x2={width - RIGHT} y1={height - BOTTOM} y2={height - BOTTOM} class="axis" />
    <text x={(LEFT + width - RIGHT) / 2} y={height - 4} text-anchor="middle" class="title"
      >{xLabel}</text
    >
    <text x={LEFT} y={TOP - 4} text-anchor="start" class="title">{yLabel}</text>
    {#each rules as rule (rule.x)}
      {#if rule.x >= xAxis.min && rule.x <= xAxis.max}
        <line
          x1={sx(rule.x)}
          x2={sx(rule.x)}
          y1={TOP}
          y2={height - BOTTOM}
          class="rule"
          data-testid="xy-rule"
        />
        <text x={sx(rule.x) + 3} y={height - BOTTOM - 4} class="rule-label">{rule.label}</text>
      {/if}
    {/each}
    {#each bands as band (band.id)}
      <path d={bandPath(band)} fill={band.color} fill-opacity="0.16" data-testid="xy-band" />
    {/each}
    {#each lines as line (line.id)}
      {#each line.segments as segment, i (i)}
        <path
          d={path(segment.points)}
          stroke={line.color}
          stroke-width={line.width ?? 2}
          stroke-dasharray={segment.dashed ? '5 4' : undefined}
          class="line"
          data-testid="xy-line"
          data-line={line.id}
          data-dashed={segment.dashed ? 'true' : 'false'}
        />
      {/each}
    {/each}
    {#each points as p, i (i)}
      {@const mark = marks[p.mark]}
      {#if mark}
        {@const cx = sx(p.x)}
        {@const cy = sy(p.y)}
        <g data-mark={p.mark} data-testid="xy-point" opacity={mark.faded ? 0.55 : 1}>
          <title>{p.label}</title>
          {#if mark.shape === 'cross'}
            <path
              d="M{cx - R} {cy - R}L{cx + R} {cy + R}M{cx - R} {cy + R}L{cx + R} {cy - R}"
              stroke={mark.color}
              class="cross"
            />
          {:else if mark.shape === 'ring'}
            <circle {cx} {cy} r={R} stroke={mark.color} class="ring" />
          {:else}
            <circle {cx} {cy} r={R} fill={mark.color} class="dot" />
          {/if}
        </g>
      {/if}
    {/each}
    {#if marker}
      <g data-testid="xy-marker">
        <title>{marker.label}</title>
        <circle cx={sx(marker.x)} cy={sy(marker.y)} r="6" class="marker" />
        <text
          x={Math.min(sx(marker.x) + 10, width - RIGHT)}
          y={sy(marker.y) - 9}
          text-anchor={sx(marker.x) + 60 > width ? 'end' : 'start'}
          class="marker-label">{marker.label}</text
        >
      </g>
    {/if}
    {#if cursor !== null}
      <line x1={sx(cursor)} x2={sx(cursor)} y1={TOP} y2={height - BOTTOM} class="cursor" />
    {/if}
  </svg>
  <p class="readout muted" aria-hidden="true" data-testid="xy-readout">
    {#if readout}
      {fmtX(readout.x)}
      {xLabel.includes('°C') ? '°C' : ''}:
      {readout.values.map((v) => `${v.label} ${fmt(v.value)}`).join(' · ')}
    {:else}
      &nbsp;
    {/if}
  </p>
  <ul class="legend" aria-hidden="true">
    {#each lines as line (line.id)}
      <li>
        <svg width="18" height="10" viewBox="0 0 18 10"
          ><path d="M0 5H18" stroke={line.color} stroke-width="2" /></svg
        >{line.label}
      </li>
    {/each}
    {#each bands as band (band.id)}
      <li>
        <svg width="14" height="10" viewBox="0 0 14 10"
          ><rect width="14" height="10" fill={band.color} fill-opacity="0.3" /></svg
        >{band.label}
      </li>
    {/each}
    {#each present as id (id)}
      {@const mark = marks[id]}
      {#if mark}
        <li>
          <svg width="14" height="14" viewBox="-7 -7 14 14" opacity={mark.faded ? 0.55 : 1}>
            {#if mark.shape === 'cross'}
              <path d="M-4 -4L4 4M-4 4L4 -4" stroke={mark.color} class="cross" />
            {:else if mark.shape === 'ring'}
              <circle r="4" stroke={mark.color} class="ring" />
            {:else}
              <circle r="4" fill={mark.color} />
            {/if}
          </svg>
          {mark.label}
        </li>
      {/if}
    {/each}
  </ul>
  {#if table && (points.length > 0 || lines.length > 0)}
    <Button
      variant="link"
      aria-expanded={showTable}
      data-testid="xy-table-toggle"
      onclick={() => (showTable = !showTable)}
      >{chartText(lang, showTable ? 'hideTable' : 'showTable')}</Button
    >
    {#if showTable}
      <div class="table-wrap" data-testid="xy-table">
        <table>
          <caption class="visually-hidden">{title}</caption>
          <thead>
            <tr>
              <th scope="col">{xLabel}</th>
              {#each lines as line (line.id)}<th scope="col" class="num">{line.label}</th>{/each}
            </tr>
          </thead>
          <tbody>
            {#each tableXs as x (x)}
              <tr>
                <th scope="row">{fmtX(x)}</th>
                {#each lines as line (line.id)}
                  {@const v = lineAt(line, x)}
                  <td class="num">{v === null ? '–' : fmt(v)}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
        {#if points.length > 0}
          <table class="points">
            <caption>{yLabel}</caption>
            <thead>
              <tr>
                <th scope="col"></th>
                <th scope="col" class="num">{xLabel}</th>
                <th scope="col" class="num">{yLabel}</th>
              </tr>
            </thead>
            <tbody>
              {#each points as p, i (i)}
                <tr>
                  <th scope="row">{p.label}</th>
                  <td class="num">{fmtX(p.x)}</td>
                  <td class="num">{fmt(p.y)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        {/if}
      </div>
    {/if}
  {/if}
</div>

<style>
  .xy {
    min-width: 0;
  }
  svg[role='img'] {
    display: block;
    width: 100%;
    touch-action: pan-y;
  }
  .grid {
    stroke: var(--chart-grid);
  }
  .axis {
    stroke: var(--chart-axis);
    stroke-opacity: 0.6;
  }
  .tick,
  .title,
  .rule-label {
    fill: var(--chart-axis);
    font-size: var(--fs-caption);
  }
  .tick {
    font-variant-numeric: tabular-nums;
  }
  .rule {
    stroke: var(--chart-axis);
    stroke-opacity: 0.7;
    stroke-dasharray: 3 4;
  }
  .line {
    fill: none;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .dot {
    stroke: var(--surface);
    stroke-width: 0.75;
  }
  .ring {
    fill: none;
    stroke-width: 1.8;
  }
  .cross {
    fill: none;
    stroke-width: 2;
    stroke-linecap: round;
  }
  .marker {
    fill: var(--surface);
    stroke: var(--text);
    stroke-width: 2.5;
  }
  .marker-label {
    fill: var(--text);
    font-size: var(--fs-caption);
    font-weight: var(--fw-semibold);
  }
  .cursor {
    stroke: var(--chart-axis);
    stroke-opacity: 0.8;
  }
  .readout {
    margin: var(--chart-space-2) 0 0;
    min-height: 1.4em;
    font-size: var(--fs-sm);
    font-variant-numeric: tabular-nums;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--chart-space-1) var(--space-3);
    margin: var(--chart-space-3) 0 0;
    padding: 0;
    list-style: none;
    font-size: var(--fs-sm);
    color: var(--muted);
  }
  .legend li {
    display: inline-flex;
    align-items: center;
    gap: var(--chart-space-4);
  }
  .table-wrap {
    max-height: 18rem;
    overflow: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--fs-sm);
  }
  th,
  td {
    padding: var(--chart-space-2) var(--space-2);
    text-align: left;
    font-weight: var(--fw-regular);
  }
  .num {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  caption {
    text-align: left;
    color: var(--muted);
    padding: var(--space-2);
  }
</style>
