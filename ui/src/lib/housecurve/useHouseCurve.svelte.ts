import { Poller } from '$lib/core/poll.svelte';
import { fetchHouseCurve, fetchHouseCurveForecast } from './housecurve';
import type { HouseCurveForecast, HouseCurveInsight } from './types';

export type HouseCurvePhase = 'loading' | 'ok' | 'missing' | 'failed';

export const HOUSE_CURVE_REFRESH_MS = 60_000;

/**
 * Reactive house curve, refreshed every minute; the 48 h forecast is fetched with it when
 * `withForecast` is set (the Insights page, not the Settings card). A 404 gives phase `missing`
 * and stops retrying; a failure keeps the last data.
 */
export function createHouseCurve(withForecast = false) {
  const state = $state<{
    phase: HouseCurvePhase;
    data: HouseCurveInsight | null;
    forecast: HouseCurveForecast | null;
  }>({ phase: 'loading', data: null, forecast: null });
  const poller = new Poller(
    async (signal) => {
      try {
        const result = await fetchHouseCurve(signal);
        if (result.kind === 'missing') {
          state.phase = 'missing';
          state.data = null;
          return 'stop';
        }
        state.data = result.data;
        state.phase = 'ok';
        if (withForecast) {
          try {
            state.forecast = await fetchHouseCurveForecast(48, signal);
          } catch {
            if (signal.aborted) return;
          }
        }
      } catch {
        if (signal.aborted) return;
        state.phase = state.data ? 'ok' : 'failed';
      }
    },
    { intervalMs: HOUSE_CURVE_REFRESH_MS },
  );

  return {
    state,
    start: () => poller.start(),
    refresh: () => poller.refresh(),
  };
}
