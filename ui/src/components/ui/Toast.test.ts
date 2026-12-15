// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { flushSync } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Toast, {
  dismissToast,
  hasToast,
  toast,
  TOAST_TIMEOUT_MS,
  updateToast,
} from './Toast.svelte';

const shown: number[] = [];
const show = (...args: Parameters<typeof toast>) => {
  const id = toast(...args);
  shown.push(id);
  flushSync();
  return id;
};

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  for (const id of shown.splice(0)) dismissToast(id);
  cleanup();
  vi.useRealTimers();
});

describe('Toast', () => {
  it('announces in one status region and offers a focusable action', async () => {
    render(Toast);
    const run = vi.fn();
    show('Saved', { action: { label: 'Undo', run, testid: 'undo' }, testid: 'saved' });
    const host = screen.getByTestId('toasts');
    expect(host.getAttribute('role')).toBe('status');
    expect(host.getAttribute('aria-live')).toBe('polite');
    expect(screen.getByTestId('saved').textContent).toContain('Saved');
    const undo = screen.getByTestId('undo');
    undo.focus();
    expect(document.activeElement).toBe(undo);
    await fireEvent.click(undo);
    expect(run).toHaveBeenCalledOnce();
  });

  it('goes away by itself after about 8 s', () => {
    render(Toast);
    const id = show('Saved');
    vi.advanceTimersByTime(TOAST_TIMEOUT_MS - 100);
    expect(hasToast(id)).toBe(true);
    vi.advanceTimersByTime(200);
    expect(hasToast(id)).toBe(false);
  });

  it('waits while the pointer is over it or focus is inside', async () => {
    render(Toast);
    const id = show('Saved', { action: { label: 'Undo', run: () => undefined, testid: 'undo' } });
    const host = screen.getByTestId('toasts');
    await fireEvent.mouseEnter(host);
    vi.advanceTimersByTime(TOAST_TIMEOUT_MS * 2);
    expect(hasToast(id)).toBe(true);
    await fireEvent.mouseLeave(host);
    await fireEvent.focusIn(screen.getByTestId('undo'));
    vi.advanceTimersByTime(TOAST_TIMEOUT_MS * 2);
    expect(hasToast(id)).toBe(true);
    await fireEvent.focusOut(screen.getByTestId('undo'));
    vi.advanceTimersByTime(TOAST_TIMEOUT_MS);
    expect(hasToast(id)).toBe(false);
  });

  it('changes its text, keeps it while busy and closes on request', async () => {
    render(Toast);
    const id = show('Saved', { testid: 'saved' });
    updateToast(id, { text: 'Undoing…', action: null }, null);
    flushSync();
    expect(screen.getByTestId('saved').textContent).toContain('Undoing…');
    vi.advanceTimersByTime(TOAST_TIMEOUT_MS * 3);
    expect(hasToast(id)).toBe(true);
    updateToast(id, { text: 'Change undone' });
    flushSync();
    expect(screen.getByTestId('saved').textContent).toContain('Change undone');
    await fireEvent.click(screen.getByRole('button', { name: /close/i }));
    expect(hasToast(id)).toBe(false);
  });

  it('counts down again once a focused action goes away', () => {
    render(Toast);
    const id = show('Saved', { action: { label: 'Undo', run: () => undefined, testid: 'undo' } });
    screen.getByTestId('undo').focus();
    updateToast(id, { text: 'Change undone', action: null });
    flushSync();
    (document.activeElement as HTMLElement | null)?.blur();
    flushSync();
    vi.advanceTimersByTime(TOAST_TIMEOUT_MS + 100);
    expect(hasToast(id)).toBe(false);
  });

  it('announces a ticking text once, through its spoken words', () => {
    render(Toast);
    const id = show('Saving in 6 s…', { testid: 'tick', spoken: 'Saving in about 6 seconds.' });
    const text = screen.getByTestId('tick').querySelector('[data-testid="toast-text"]')!;
    expect(text.getAttribute('aria-hidden')).toBe('true');
    expect(screen.getByTestId('tick').textContent).toContain('Saving in about 6 seconds.');
    updateToast(id, { text: 'Saving in 5 s…' }, null);
    flushSync();
    expect(text.textContent).toBe('Saving in 5 s…');
    expect(screen.getByTestId('tick').textContent).toContain('Saving in about 6 seconds.');
  });

  it('moves focus to its close button when the pressed action goes away', async () => {
    render(Toast);
    let id = 0;
    const run = () => updateToast(id, { text: 'Undoing…', action: null }, null);
    id = show('Saved', { action: { label: 'Undo', run, testid: 'undo' }, testid: 'saved' });
    const undo = screen.getByTestId('undo');
    undo.focus();
    await fireEvent.click(undo);
    await vi.advanceTimersByTimeAsync(0);
    expect(document.activeElement?.classList.contains('toast-close')).toBe(true);
    expect(screen.getByTestId('saved').contains(document.activeElement)).toBe(true);
  });

  it('leaves focus where an action put it, such as a dialog it opened', async () => {
    render(Toast);
    const outside = document.createElement('button');
    document.body.append(outside);
    show('Waiting', { action: { label: 'Review', run: () => outside.focus(), testid: 'review' } });
    await fireEvent.click(screen.getByTestId('review'));
    await vi.advanceTimersByTimeAsync(0);
    expect(document.activeElement).toBe(outside);
    outside.remove();
  });
});
