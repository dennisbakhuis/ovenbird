<!--
  SaveNowTag: a plug and "Saves straight away" in the header of a connection card, whose Save
  takes effect at once instead of going into the settings draft and its review.
-->
<script lang="ts">
  import Icon from '$ui/Icon.svelte';
  import { t } from '$lib/core/settings.svelte';
</script>

<span class="tag" data-testid="saves-now"
  ><Icon name="plug" size={16} />{t('savesStraightAway')}</span
>

<style>
  .tag {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    color: var(--muted);
    font-size: var(--fs-caption);
    font-weight: var(--fw-semibold);
    white-space: nowrap;
  }
</style>
