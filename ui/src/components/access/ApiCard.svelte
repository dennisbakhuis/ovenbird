<!--
  ApiCard: how to call the API: the base address, the authentication header, the extra rules for
  requests that change something, the WebSocket and the download of openapi.json.
-->
<script lang="ts">
  import Button from '$ui/Button.svelte';
  import Card from '$ui/Card.svelte';
  import Why from '$ui/Why.svelte';
  import type { SystemAccess } from '$lib/core/api';
  import { t } from '$lib/core/settings.svelte';
  import { absolute } from '$lib/access/mcp';
  import CopyButton from './CopyButton.svelte';

  let { access }: { access: SystemAccess } = $props();

  const page = typeof window === 'undefined' ? 'http://localhost/' : window.location.href;
  const base = $derived(absolute(access.api.base_path, page).replace(/\/$/, ''));
  const openapi = $derived(absolute(access.api.openapi_path, page));
  const socket = $derived(absolute(access.api.websocket_path, page).replace(/^http/, 'ws'));
  const ticket = $derived(absolute(access.api.ticket_path, page));
  const curl = $derived(`curl -H "Authorization: Bearer <your key>" \\\n  ${base}/health`);
  const curlPost = $derived(
    `curl -X POST ${base}/control/pause \\\n  -H "Authorization: Bearer <your key>" \\\n  -H "Content-Type: application/json" \\\n  -H "X-Ovenbird-Request: 1" \\\n  -d '{}'`,
  );
</script>

<Card title={t('accApiTitle')} icon="link" testid="api-card" help="system/access.api">
  <div class="intro muted">
    <span>{t('accApiIntro')}</span>
    <Why title={t('accApiWhyTitle')} testid="api-why">
      <p>{t('accApiWhy1')}</p>
      <p>{t('accApiWhy2')}</p>
    </Why>
  </div>

  <section>
    <h3>{t('accApiBase')}</h3>
    <p><code data-testid="api-base">{base}</code></p>
    <CopyButton text={base} testid="api-base-copy" />
  </section>

  <section>
    <h3>{t('accApiAuthTitle')}</h3>
    <p class="muted">{t('accApiAuthText')}</p>
    <pre data-testid="api-curl">{curl}</pre>
    <CopyButton text={curl} testid="api-curl-copy" />
    <p class="muted">{t('accApiPostText')}</p>
    <pre data-testid="api-curl-post">{curlPost}</pre>
    <CopyButton text={curlPost} testid="api-curl-post-copy" />
  </section>

  <section>
    <h3>{t('accApiWsTitle')}</h3>
    <p class="muted">{t('accApiWsText')}</p>
    <dl>
      <dt>{t('accApiTicketAddress')}</dt>
      <dd><code data-testid="api-ticket">{ticket}</code></dd>
      <dt>{t('accApiWsAddress')}</dt>
      <dd><code data-testid="api-ws">{socket}</code></dd>
    </dl>
  </section>

  <section>
    <h3>{t('accApiOpenapi')}</h3>
    <p class="muted">{t('accApiOpenapiText')}</p>
    <div>
      <Button href={openapi} download="openapi.json" icon="download" data-testid="api-openapi">
        {t('accApiDownload')}
      </Button>
    </div>
  </section>
</Card>

<style>
  .intro {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
  }
  section {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    align-items: flex-start;
  }
  h3,
  p {
    margin: 0;
  }
  pre {
    margin: 0;
    padding: var(--space-2) var(--space-3);
    background: var(--surface-2, var(--surface));
    border: 1px solid var(--border);
    border-radius: var(--radius-sm, 6px);
    overflow-x: auto;
    max-width: 100%;
    font-size: var(--fs-caption);
  }
  code {
    overflow-wrap: anywhere;
  }
  dl {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: var(--space-1) var(--space-3);
    margin: 0;
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    min-width: 0;
  }
</style>
