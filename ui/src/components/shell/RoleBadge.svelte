<!--
  RoleBadge: the caller's role in the top bar (admin, operate, read), or "login off" while the
  service has no login. It links to Advanced → Access & API. Nothing shows while the role is
  unknown (an older service).
-->
<script lang="ts">
  import { role } from '$lib/core/role.svelte';
  import { t } from '$lib/core/settings.svelte';

  const label = $derived(
    role.authOff ? t('accBadgeOff') : role.role ? t(`accBadge_${role.role}`) : '',
  );
  const title = $derived(
    role.authOff
      ? t('accBadgeTitleOff')
      : role.role
        ? t('accBadgeTitle', { role: t(`accRole_${role.role}`) })
        : '',
  );
</script>

{#if label}
  <a
    class="role-badge"
    class:off={role.authOff}
    href="#/advanced/access"
    {title}
    aria-label={title}
    data-testid="role-badge"
    data-role={role.authOff ? 'off' : role.role}
  >
    {label}
  </a>
{/if}

<style>
  .role-badge {
    display: inline-flex;
    align-items: center;
    padding: var(--space-1) var(--space-2);
    border: 1px solid var(--border);
    border-radius: var(--radius-pill);
    font-size: var(--fs-caption);
    color: var(--muted);
    text-decoration: none;
    white-space: nowrap;
  }
  .role-badge:hover {
    color: var(--text);
    border-color: var(--text);
  }
  .role-badge.off {
    color: var(--status-limited);
    border-color: var(--status-limited);
  }
</style>
