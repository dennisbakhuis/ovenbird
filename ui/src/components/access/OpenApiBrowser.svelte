<!--
  OpenApiBrowser: a searchable reference of every endpoint, from `GET openapi.json`, grouped by
  the first part of the path: method, path, the lowest role, summary, parameters and body.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import Card from '$ui/Card.svelte';
  import InlineMessage from '$ui/InlineMessage.svelte';
  import Pill from '$ui/Pill.svelte';
  import TextInput from '$ui/TextInput.svelte';
  import Why from '$ui/Why.svelte';
  import { fetchOpenApi } from '$lib/core/api';
  import { t, tOpt } from '$lib/core/settings.svelte';
  import { filterOperations, groupsOf, parseOpenApi, type Operation } from '$lib/access/openapi';

  let operations = $state<Operation[]>([]);
  let phase = $state<'loading' | 'ok' | 'failed'>('loading');
  let query = $state('');
  let group = $state<string | null>(null);

  const groups = $derived(groupsOf(operations));
  const shown = $derived(filterOperations(operations, query, group));
  const shownGroups = $derived(groupsOf(shown));

  onMount(() => {
    const controller = new AbortController();
    fetchOpenApi(controller.signal)
      .then((doc) => {
        operations = parseOpenApi(doc);
        phase = operations.length > 0 ? 'ok' : 'failed';
      })
      .catch(() => {
        if (!controller.signal.aborted) phase = 'failed';
      });
    return () => controller.abort();
  });
</script>

<Card title={t('accRefTitle')} icon="search" testid="reference-card" help="system/access.reference">
  <div class="intro muted">
    <span>{t('accRefIntro')}</span>
    <Why title={t('accRefWhyTitle')} testid="reference-why">
      <p>{t('accRefWhy1')}</p>
      <p>{t('accRefWhy2')}</p>
    </Why>
  </div>

  {#if phase === 'loading'}
    <p class="muted">{t('accRefLoading')}</p>
  {:else if phase === 'failed'}
    <InlineMessage tone="error" icon testid="reference-failed">{t('accRefFailed')}</InlineMessage>
  {:else}
    <div class="controls">
      <label for="reference-search">{t('accRefSearch')}</label>
      <TextInput
        id="reference-search"
        type="search"
        bind:value={query}
        placeholder={t('accRefSearchHint')}
        autocomplete="off"
        data-testid="reference-search"
      />
      <div class="chips" role="group" aria-label={t('accRefTitle')}>
        <Pill
          interactive
          pressed={group === null}
          onclick={() => (group = null)}
          testid="reference-group-all"
        >
          {t('accRefAll')}
        </Pill>
        {#each groups as name (name)}
          <Pill
            interactive
            pressed={group === name}
            onclick={() => (group = group === name ? null : name)}
            testid="reference-group-{name}"
          >
            {name}
          </Pill>
        {/each}
      </div>
      <p class="muted" role="status" data-testid="reference-count">
        {t('accRefCount', { n: shown.length, total: operations.length })}
      </p>
    </div>

    {#if shown.length === 0}
      <p class="muted" data-testid="reference-empty">{t('accRefEmpty')}</p>
    {/if}

    {#each shownGroups as name (name)}
      <section data-group={name}>
        <h3>{name}</h3>
        <ul>
          {#each shown.filter((op) => op.group === name) as op (op.id)}
            <li data-testid="reference-op" data-op="{op.method} {op.path}">
              <details>
                <summary>
                  <span class="method m-{op.method.toLowerCase()}">{op.method}</span>
                  <code>{op.path}</code>
                  <Pill
                    tone={op.role === 'read' ? 'neutral' : op.role === 'operate' ? 'info' : 'warn'}
                  >
                    {t('accRefNeeds', { role: t(`accRole_${op.role}`) })}
                  </Pill>
                  <span class="summary">{op.summary}</span>
                </summary>
                <div class="detail">
                  {#if op.description}<p>{op.description}</p>{/if}
                  {#if op.parameters.length > 0}
                    <h4>{t('accRefParams')}</h4>
                    <ul class="params">
                      {#each op.parameters as param (`${param.in}-${param.name}`)}
                        <li>
                          <code>{param.name}</code>
                          <span class="caption">
                            {tOpt(`accRefIn_${param.in}`) ?? param.in}{param.type
                              ? `, ${param.type}`
                              : ''}{param.required ? `, ${t('accRefRequired')}` : ''}
                          </span>
                        </li>
                      {/each}
                    </ul>
                  {/if}
                  {#if op.body}
                    <h4>{t('accRefBody')}</h4>
                    <p><code>{op.body}</code></p>
                  {/if}
                  {#if op.response}
                    <h4>{t('accRefResponse')}</h4>
                    <p><code>{op.response}</code></p>
                  {/if}
                </div>
              </details>
            </li>
          {/each}
        </ul>
      </section>
    {/each}
  {/if}
</Card>

<style>
  .intro {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
  }
  .controls {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1);
  }
  h3 {
    margin: var(--space-3) 0 var(--space-1);
    text-transform: capitalize;
  }
  h4 {
    margin: var(--space-2) 0 var(--space-1);
    font-size: var(--fs-caption);
    color: var(--muted);
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li {
    border-bottom: 1px solid var(--border);
  }
  summary {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    align-items: center;
    padding: var(--space-2) 0;
    cursor: pointer;
  }
  .method {
    font-weight: var(--fw-semibold);
    font-size: var(--fs-caption);
    min-width: 3.5rem;
  }
  .summary {
    color: var(--muted);
  }
  code {
    overflow-wrap: anywhere;
  }
  .detail {
    padding: 0 0 var(--space-3) var(--space-3);
  }
  .detail p {
    margin: 0 0 var(--space-1);
  }
  .params li {
    border: 0;
    padding: 0;
  }
  p {
    margin: 0;
  }
</style>
