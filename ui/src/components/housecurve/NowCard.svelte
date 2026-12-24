<!--
  NowCard: how the setpoint is built right now, part by part, in the words of the owner: the
  room target, the outside temperature the curve uses (and where it comes from), the heat the
  house loses, the water temperature that heat needs, the extra for a pump that cycles, the
  house curve, a limit that held it back, the room correction and the setpoint.

  Props: data (HouseCurveInsight).
-->
<script lang="ts">
  import { formatNum } from '$lib/core/chartSummary';
  import { settings, t, tc } from '$lib/core/settings.svelte';
  import { shownParams, wattsPerDegree } from '$lib/housecurve/housecurve';
  import type { HouseCurveInsight } from '$lib/housecurve/types';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';

  let { data, biasK = null }: { data: HouseCurveInsight; biasK?: number | null } = $props();

  const lang = $derived(settings.language);
  const now = $derived(data.now);
  const params = $derived(shownParams(data));
  const num = (v: number | null, digits = 1) => (v === null ? '–' : formatNum(v, digits, lang));
  const signed = (v: number | null) =>
    v === null ? '–' : `${v < 0 ? '−' : '+'}${num(Math.abs(v))} K`;
  const rows = $derived([
    { id: 'target', label: t('hcNowTarget'), value: `${num(now.target_c)} °C`, text: '' },
    {
      id: 'outside',
      label: t('hcNowOutside'),
      value: `${num(now.outside_effective_c)} °C`,
      text: t('hcNowOutsideText', {
        measured: num(now.outside_measured_c),
        source: tc('hcOutsideSource_', now.outside_source),
        bias: biasK === null ? '–' : num(biasK),
      }),
    },
    {
      id: 'loss',
      label: t('hcNowLoss'),
      value: `${num(now.q_w, 0)} W`,
      text: t('hcNowLossText'),
    },
    {
      id: 'floor',
      label: t('hcNowFloor'),
      value: signed(now.floor_k),
      text: t('hcNowFloorText'),
    },
    {
      id: 'cycling',
      label: t('hcNowCycling'),
      value: signed(now.cycling_k),
      text: t('hcNowCyclingText'),
    },
    {
      id: 'house-curve',
      label: t('hcNowHouseCurve'),
      value: `${num(now.house_curve_c)} °C`,
      text: t('hcNowHouseCurveText', { configured: num(now.configured_curve_c) }),
    },
    {
      id: 'clamp',
      label: t('hcNowClamp'),
      value: now.clamp ? tc('hcClamp_', now.clamp) : t('hcNowNoClamp'),
      text: '',
    },
    {
      id: 'room-pi',
      label: t('hcNowRoomPi'),
      value: signed(now.room_pi_k),
      text: t('hcNowRoomPiText'),
    },
    {
      id: 'setpoint',
      label: t('hcNowSetpoint'),
      value: `${num(now.setpoint_c)} °C`,
      text: t('hcNowSetpointText', { mode: tc('hcMode_', data.mode) }),
    },
  ]);
  const perDegree = $derived(wattsPerDegree(params));
</script>

<Card
  title={t('hcNowTitle')}
  subtitle={t('hcNowLead')}
  icon="target"
  testid="hc-now"
  help="insights/house-curve.now"
  span={12}
>
  {#snippet actions()}
    <Why title={t('hcNowTitle')}><p>{t('hcNowWhy')}</p></Why>
  {/snippet}
  {#if perDegree !== null && now.q_w !== null}
    <p class="sentence" data-testid="hc-now-sentence">
      {t('hcNowSentence', {
        h: formatNum(perDegree, 0, lang),
        outside: num(now.outside_effective_c),
        target: num(now.target_c),
        q: num(now.q_w, 0),
        water: num(now.house_curve_c),
      })}
    </p>
  {/if}
  {#if data.mode === 'advise'}
    <p class="advise" data-testid="hc-now-advise">
      {t('hcNowAdvise', { c: num(now.house_curve_c), actual: num(now.setpoint_c) })}
    </p>
  {/if}
  <table data-testid="hc-now-table">
    <caption class="visually-hidden">{t('hcNowTitle')}</caption>
    <tbody>
      {#each rows as row (row.id)}
        <tr data-row={row.id}>
          <th scope="row">{row.label}</th>
          <td class="value">{row.value}</td>
          <td class="text muted">{row.text}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</Card>

<style>
  .sentence {
    margin: 0 0 var(--space-2);
    max-width: 48rem;
  }
  .advise {
    margin: 0 0 var(--space-3);
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius-sm);
    background: var(--surface-2);
    max-width: 48rem;
  }
  table {
    width: 100%;
    border-collapse: collapse;
  }
  th,
  td {
    padding: var(--space-2);
    text-align: left;
    vertical-align: top;
    border-top: 1px solid var(--border);
    font-weight: var(--fw-regular);
  }
  tr:first-child th,
  tr:first-child td {
    border-top: 0;
  }
  .value {
    font-weight: var(--fw-semibold);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  tr[data-row='setpoint'] th,
  tr[data-row='setpoint'] .value {
    font-weight: var(--fw-semibold);
  }
  @media (--narrow) {
    .text {
      display: none;
    }
  }
</style>
