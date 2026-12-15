import { fetchDayShift, fetchFeatures } from '$lib/core/api';
import { poll } from '$lib/core/poll.svelte';
import type { DayShift, FeatureEntry, FeatureId } from '$lib/core/types';

/**
 * What the service says about each feature (`GET control/features`) and the day shift
 * (`GET control/dayshift`), for the state pills in the settings section headers. Settings polls
 * them while it is open, and again at once after each new settings version; null while not
 * loaded or when the service has no answer.
 */
class FeatureStatus {
  entries = $state<FeatureEntry[] | null>(null);
  dayshift = $state<DayShift | null>(null);

  /**
   * Poll both while the caller's effect runs; returns the stop function.
   */
  watch(): () => void {
    const stopFeatures = poll(
      async (signal) => {
        try {
          this.entries = (await fetchFeatures(signal)).features;
        } catch {
          if (!signal.aborted) this.entries = null;
        }
      },
      { intervalMs: 15_000 },
    );
    const stopDayshift = poll(
      async (signal) => {
        try {
          this.dayshift = await fetchDayShift(signal);
        } catch {
          if (!signal.aborted) this.dayshift = null;
        }
      },
      { intervalMs: 60_000 },
    );
    return () => {
      stopFeatures();
      stopDayshift();
    };
  }

  /**
   * The service's entry for a feature, or undefined while the states are not loaded.
   */
  entry(id: FeatureId): FeatureEntry | undefined {
    return this.entries?.find((item) => item.id === id);
  }
}

export const featureStatus = new FeatureStatus();
