<!--
  HouseCurveStates: the cards of the page that carry no figure: loading, request error (with a
  retry) and a service too old for the house curve.

  Props: kind ('loading' | 'missing' | 'failed'), onretry (failed).
-->
<script lang="ts">
  import { t } from '$lib/core/settings.svelte';
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';

  type Props = { kind: 'loading' | 'missing' } | { kind: 'failed'; onretry: () => void };

  let props: Props = $props();
</script>

{#if props.kind === 'loading'}
  <Card title={t('hcTitle')} icon="home" testid="hc-loading" span={12}>
    <p class="muted">{t('hcLoading')}</p>
  </Card>
{:else if props.kind === 'failed'}
  <Card title={t('hcErrorTitle')} icon="warning" testid="hc-error" span={12}>
    <p>{t('hcErrorText')}</p>
    <Button variant="default" onclick={props.onretry} data-testid="hc-retry">
      {t('houseRetry')}
    </Button>
  </Card>
{:else}
  <Card title={t('hcTitle')} icon="home" testid="hc-missing" span={12}>
    <p class="muted">{t('hcMissing')}</p>
  </Card>
{/if}
