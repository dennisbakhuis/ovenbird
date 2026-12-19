import { untrack } from 'svelte';
import { poll } from '$lib/core/poll.svelte';
import { fetchPeriods, type InsightPeriods, type PeriodBy } from '$lib/house/periods';

export type PeriodsPhase = 'loading' | 'ok' | 'missing' | 'failed';

export interface PeriodsState {
  phase: PeriodsPhase;
  data: InsightPeriods | null;
}

const REFRESH_MS = 1_800_000;

/**
 * Reactive periods of one view, refreshed every half hour (the figures change once a day). Call
 * `start(by)` inside an `$effect` and return its stop function; a new view starts a new load. A 404
 * gives phase `missing` and stops retrying.
 */
export function createPeriods() {
  const state = $state<PeriodsState>({ phase: 'loading', data: null });

  function start(by: PeriodBy): () => void {
    untrack(() => {
      if (state.data?.by !== by) state.phase = 'loading';
    });
    return poll(
      async (signal) => {
        try {
          const result = await fetchPeriods(by, signal);
          if (result.kind === 'missing') {
            state.phase = 'missing';
            state.data = null;
            return 'stop';
          }
          state.data = result.data;
          state.phase = 'ok';
        } catch {
          if (signal.aborted) return;
          state.phase = state.data?.by === by ? 'ok' : 'failed';
        }
      },
      { intervalMs: REFRESH_MS },
    );
  }

  return { state, start };
}
