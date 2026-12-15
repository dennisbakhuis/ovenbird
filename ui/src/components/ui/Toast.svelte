<!--
  Toast: short messages at the bottom of the window, such as "Saved · Undo" after a quick change.
  One live region (role="status") announces them; each may carry one action button, which is
  focusable like any other button. A toast goes away by itself after about 8 s; the countdown
  pauses while the pointer is over the toasts or focus is inside them, and resumes when a focused
  action goes away (as Undo does once pressed); focus then moves to the toast's close button
  instead of falling back to the page (an action that opens a dialog keeps its focus). A toast whose text ticks (a countdown) can give a
  `spoken` text: the region announces that once and the ticking text is hidden from screen
  readers. Mount the host once in the app shell; show toasts with `toast()` from anywhere.
-->
<script lang="ts" module>
  export type ToastTone = 'ok' | 'info' | 'warn' | 'bad';

  export interface ToastAction {
    label: string;
    run: () => void;
    testid?: string;
  }

  export interface ToastItem {
    id: number;
    text: string;
    tone: ToastTone;
    action: ToastAction | null;
    testid: string;
    /** What screen readers hear instead of `text`, for a text that changes every second. */
    spoken: string | null;
  }

  export const TOAST_TIMEOUT_MS = 8000;

  const items = $state<ToastItem[]>([]);
  const remaining: Record<number, number> = {};
  const timers: Record<number, ReturnType<typeof setTimeout>> = {};
  const started: Record<number, number> = {};
  let paused = false;
  let nextId = 1;

  function arm(id: number): void {
    const left = remaining[id];
    if (left === undefined || paused) return;
    started[id] = Date.now();
    timers[id] = setTimeout(() => dismissToast(id), left);
  }

  function disarm(id: number): void {
    const timer = timers[id];
    if (timer === undefined) return;
    clearTimeout(timer);
    delete timers[id];
    const left = remaining[id];
    const since = started[id];
    if (left !== undefined && since !== undefined)
      remaining[id] = Math.max(1000, left - (Date.now() - since));
  }

  /**
   * Remove a toast by id.
   */
  export function dismissToast(id: number): void {
    disarm(id);
    delete remaining[id];
    delete started[id];
    const index = items.findIndex((item) => item.id === id);
    if (index >= 0) items.splice(index, 1);
  }

  /**
   * Show a toast; it goes away after `timeoutMs` (8 s by default, null keeps it). Returns its id.
   */
  export function toast(
    text: string,
    options: {
      tone?: ToastTone;
      action?: ToastAction;
      testid?: string;
      timeoutMs?: number | null;
      spoken?: string | null;
    } = {},
  ): number {
    const id = nextId;
    nextId += 1;
    items.push({
      id,
      text,
      tone: options.tone ?? 'ok',
      action: options.action ?? null,
      testid: options.testid ?? 'toast',
      spoken: options.spoken ?? null,
    });
    const timeout = options.timeoutMs === undefined ? TOAST_TIMEOUT_MS : options.timeoutMs;
    if (timeout !== null) {
      remaining[id] = timeout;
      arm(id);
    }
    return id;
  }

  /**
   * Change the text or action of a toast that is still shown, and restart its countdown.
   */
  export function updateToast(
    id: number,
    patch: { text?: string; tone?: ToastTone; action?: ToastAction | null; spoken?: string | null },
    timeoutMs: number | null = TOAST_TIMEOUT_MS,
  ): void {
    const item = items.find((entry) => entry.id === id);
    if (!item) return;
    Object.assign(item, patch);
    disarm(id);
    if (timeoutMs === null) delete remaining[id];
    else {
      remaining[id] = timeoutMs;
      arm(id);
    }
  }

  /**
   * Whether a toast is still shown.
   */
  export function hasToast(id: number): boolean {
    return items.some((item) => item.id === id);
  }

  function pause(on: boolean): void {
    if (paused === on) return;
    paused = on;
    for (const item of items) {
      if (on) disarm(item.id);
      else arm(item.id);
    }
  }
</script>

<script lang="ts">
  import { tick } from 'svelte';
  import type { IconName } from '$lib/core/icons';
  import { t } from '$lib/core/settings.svelte';
  import Button from './Button.svelte';
  import Icon from './Icon.svelte';

  const ICON: Record<ToastTone, IconName> = {
    ok: 'check',
    info: 'info',
    warn: 'warning',
    bad: 'critical',
  };

  let host = $state<HTMLElement | null>(null);
  let hovered = false;

  function recheck(): void {
    pause(hovered || (host?.contains(document.activeElement) ?? false));
  }

  function focusout(event: FocusEvent): void {
    const next = event.relatedTarget as Node | null;
    if (!next || !host?.contains(next)) pause(hovered);
  }

  $effect(() => {
    for (const item of items) void item.action;
    recheck();
  });

  $effect(() => () => pause(false));

  async function act(id: number, action: ToastAction): Promise<void> {
    action.run();
    await tick();
    const shown = host?.querySelector<HTMLElement>(`[data-toast-id="${id}"]`);
    const lost = !document.activeElement || document.activeElement === document.body;
    if (shown && lost) shown.querySelector<HTMLElement>('.toast-close')?.focus();
  }
</script>

<div
  class="toasts"
  role="status"
  aria-live="polite"
  bind:this={host}
  onmouseenter={() => {
    hovered = true;
    pause(true);
  }}
  onmouseleave={() => {
    hovered = false;
    recheck();
  }}
  onfocusin={() => pause(true)}
  onfocusout={focusout}
  data-testid="toasts"
>
  {#each items as item (item.id)}
    <div class="toast {item.tone}" data-testid={item.testid} data-toast-id={item.id}>
      <Icon name={ICON[item.tone]} size={18} />
      {#if item.spoken}
        <span class="text" data-testid="toast-text" aria-hidden="true">{item.text}</span>
        <span class="visually-hidden">{item.spoken}</span>
      {:else}
        <span class="text" data-testid="toast-text">{item.text}</span>
      {/if}
      {#if item.action}
        {@const action = item.action}
        <Button
          variant="ghost"
          size="sm"
          class="toast-action"
          onclick={() => act(item.id, action)}
          data-testid={action.testid ?? 'toast-action'}>{action.label}</Button
        >
      {/if}
      <Button
        variant="icon"
        size="sm"
        class="toast-close"
        onclick={() => dismissToast(item.id)}
        aria-label={t('close')}
      >
        <Icon name="close" size={16} />
      </Button>
    </div>
  {/each}
</div>

<style>
  .toasts {
    position: fixed;
    left: 50%;
    bottom: calc(var(--space-4) + 4.5rem);
    transform: translateX(-50%);
    z-index: var(--z-toast);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--space-2);
    width: min(32rem, calc(100vw - 2 * var(--space-3)));
    pointer-events: none;
  }
  .toast {
    pointer-events: auto;
    display: flex;
    align-items: center;
    gap: var(--space-2);
    width: 100%;
    padding: var(--space-2) var(--space-2) var(--space-2) var(--space-3);
    border-radius: var(--radius);
    background: var(--text);
    color: var(--surface);
    box-shadow: var(--shadow-pop);
    font-weight: var(--fw-semibold);
    animation: rise var(--dur-fast, 150ms) ease-out;
  }
  .toast.warn :global(.icon) {
    color: var(--cat-limited);
  }
  .toast.bad :global(.icon) {
    color: var(--cat-stopped);
  }
  .text {
    flex: 1;
    min-width: 0;
  }
  .toast :global(.toast-action) {
    color: inherit;
    border-color: currentColor;
    font-weight: var(--fw-bold);
    text-decoration: underline;
  }
  .toast :global(.toast-close) {
    color: inherit;
  }
  @media (--narrow) {
    .toasts {
      bottom: calc(5.5rem + env(safe-area-inset-bottom));
    }
  }
  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(0.5rem);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .toast {
      animation: none;
    }
  }
</style>
