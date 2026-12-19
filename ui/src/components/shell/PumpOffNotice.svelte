<!--
  PumpOffNotice: says that the pump is off while ovenbird is paused, off or only watching, so
  the "paused" state never hides it. Variant "line" states where the pump stands and how it
  comes back; variant "warn" is the warning next to an action (pause, Off, Release control) that
  leaves a pump ovenbird switched off, off. Renders nothing while the pump is on.

  Props: control (ControlStatus | null), decision (Decision | null), variant ("line" | "warn").
-->
<script lang="ts">
  import InlineMessage from '$ui/InlineMessage.svelte';
  import { pumpOffBy } from '$lib/core/mode';
  import { t } from '$lib/core/settings.svelte';
  import type { ControlStatus, Decision } from '$lib/core/types';

  let {
    control,
    decision = null,
    variant = 'line',
  }: {
    control: ControlStatus | null;
    decision?: Decision | null;
    variant?: 'line' | 'warn';
  } = $props();

  const by = $derived(pumpOffBy(control, decision));
  const cause = $derived(t(`powerCause_${control?.power?.owner ?? 'unknown'}`));
  const text = $derived(
    variant === 'warn'
      ? by === 'ovenbird'
        ? t('pumpOffWarn')
        : null
      : by === 'ovenbird'
        ? t('pumpOffStays_ovenbird', { cause })
        : by === 'panel'
          ? t('pumpOffStays_panel')
          : null,
  );
</script>

{#if text !== null}
  <InlineMessage tone="warn" icon role="status" testid="pump-off-{variant}">{text}</InlineMessage>
{/if}
