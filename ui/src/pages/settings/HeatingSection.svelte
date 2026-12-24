<!--
  Heating: the heating type (emitter preset, with what switching would change), weather
  compensation (its switch in its header, the curve or the fixed water temperature, the outside
  sensor and its smoothing), the house curve (mode, candidate, approval), room correction (its switch, the gains in the "more" fold) and the
  experimental sun day shift.
-->
<script lang="ts">
  import FeatureCard from '$components/settings/FeatureCard.svelte';
  import FixedFields from '$components/settings/FixedFields.svelte';
  import type { ControlStore } from '$lib/core/control.svelte';
  import type { LiveStore } from '$lib/core/live.svelte';
  import type { ConfigDoc, ConfigSchema } from '$lib/core/types';
  import { featureSpec } from '$lib/settings/features';
  import CurvePanel from './CurvePanel.svelte';
  import HouseCurveCard from '$components/settings/HouseCurveCard.svelte';
  import EmitterPanel from './EmitterPanel.svelte';

  interface Props {
    live: LiveStore;
    ctl: ControlStore;
    schema: ConfigSchema;
    config: ConfigDoc;
  }

  let { live, ctl, schema, config }: Props = $props();
</script>

<EmitterPanel {schema} {config} />
<CurvePanel {live} {ctl} {schema} {config} />
<HouseCurveCard {ctl} {schema} {config} />
<FeatureCard
  spec={featureSpec('room_feedback')}
  {schema}
  {config}
  group="feedback"
  help="settings/room.correction"
/>
<FeatureCard
  spec={featureSpec('dayshift')}
  {schema}
  {config}
  group="dayshift"
  help="dayshift.switch"
/>
<FixedFields {schema} {config} section="heating" />
