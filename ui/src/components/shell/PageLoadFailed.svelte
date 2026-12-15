<!--
  PageLoadFailed: the calm notice for a page or tab whose lazy file could not be loaded, with a
  Reload button. Used by the app shell and the tab hosts (Insights, Advanced).
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import { t } from '$lib/core/settings.svelte';
</script>

<div class="load-failed" role="alert" data-testid="page-load-failed">
  <p>{t('pageLoadFailed')}</p>
  <Button onclick={() => location.reload()}>{t('pageReload')}</Button>
</div>

<style>
  .load-failed {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-3);
    margin: var(--space-4) 0;
    padding: var(--space-4);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
  }
  .load-failed p {
    margin: 0;
    flex: 1 1 16rem;
  }
</style>
