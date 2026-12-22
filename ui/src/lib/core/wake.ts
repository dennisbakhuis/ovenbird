type WakeListener = () => void;

const listeners = new Set<WakeListener>();

/**
 * Call `listener` whenever the page wakes with stale data (after the device slept or the tab was
 * frozen); returns the function that removes it.
 */
export function onWake(listener: WakeListener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/**
 * Tell every listener that the page woke with stale data, so it reloads at once.
 */
export function signalWake(): void {
  for (const listener of [...listeners]) listener();
}
