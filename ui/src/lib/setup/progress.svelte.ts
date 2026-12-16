import { STORAGE_PREFIX } from '$lib/core/brand';
import { fetchVersions } from '$lib/core/api';
import type { ControlStore } from '$lib/core/control.svelte';
import type { LiveStore } from '$lib/core/live.svelte';
import { poll } from '$lib/core/poll.svelte';
import type { ConfigVersion } from '$lib/core/types';
import { notifyHealth } from '$lib/notify/notifyHealth.svelte';
import { setupSteps, setupSummary, type SetupStepId } from './steps';

const SKIPPED_KEY = `${STORAGE_PREFIX}setup.skipped`;
const CURVE_KEY = `${STORAGE_PREFIX}setup.curve`;
const REQUIRED_KEY = `${STORAGE_PREFIX}setup.required`;
const VERSIONS_REFRESH_MS = 5 * 60_000;

function storage(): Storage | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage;
  } catch {
    return null;
  }
}

function loadSkipped(): string[] {
  try {
    const raw = JSON.parse(storage()?.getItem(SKIPPED_KEY) ?? '[]') as unknown;
    return Array.isArray(raw) ? raw.filter((id): id is string => typeof id === 'string') : [];
  } catch {
    return [];
  }
}

function save(key: string, value: string): void {
  try {
    storage()?.setItem(key, value);
  } catch {
    return;
  }
}

/**
 * Progress of the setup guide as the whole app sees it: the Setup page lists the steps, Status
 * says "Setup n of 8" while ovenbird is not in control. Facts come from the control store, the
 * live health and the notification health; the version history (was the curve ever changed) is
 * polled while `watch` runs. "Skipped" optional steps and "my curve is fine" are remembered on
 * this device.
 */
class SetupProgress {
  ctl = $state<ControlStore | null>(null);
  live = $state<LiveStore | null>(null);
  versions = $state<ConfigVersion[] | null>(null);
  skipped = $state<string[]>(loadSkipped());
  curveReviewed = $state(storage()?.getItem(CURVE_KEY) === '1');
  requiredEver = $state(storage()?.getItem(REQUIRED_KEY) === '1');

  steps = $derived(
    setupSteps({
      health: this.live?.health ?? null,
      config: this.ctl?.config ?? null,
      room: this.ctl?.control?.room ?? null,
      versions: this.versions,
      notify: notifyHealth.verdict,
      skipped: this.skipped,
      curveReviewed: this.curveReviewed,
    }),
  );
  summary = $derived(this.steps === null ? null : setupSummary(this.steps));
  /**
   * The summary for the Status card: once every required step has been done, a blip of
   * HeishaMon or a stale room sensor does not bring the card back (that shows as its own
   * problem).
   */
  problemSummary = $derived(
    this.summary === null
      ? null
      : this.requiredEver
        ? { ...this.summary, requiredLeft: 0 }
        : this.summary,
  );

  /**
   * Start following the stores; returns the function that stops it.
   */
  watch(ctl: ControlStore, live: LiveStore): () => void {
    this.ctl = ctl;
    this.live = live;
    return poll((signal) => this.refreshVersions(signal), { intervalMs: VERSIONS_REFRESH_MS });
  }

  /**
   * Load the version history again, for example after a configuration change took effect.
   */
  async refreshVersions(signal?: AbortSignal): Promise<void> {
    try {
      const response = await fetchVersions(50, signal);
      if (!signal?.aborted) this.versions = response.versions;
    } catch {
      if (!signal?.aborted) this.versions = null;
    }
  }

  /**
   * Remember on this device that every required step has been done once.
   */
  settle(): void {
    if (this.requiredEver || this.summary === null || this.summary.requiredLeft > 0) return;
    this.requiredEver = true;
    save(REQUIRED_KEY, '1');
  }

  skip(id: SetupStepId, skip: boolean): void {
    const rest = this.skipped.filter((item) => item !== id);
    this.skipped = skip ? [...rest, id] : rest;
    save(SKIPPED_KEY, JSON.stringify(this.skipped));
  }

  setCurveReviewed(reviewed: boolean): void {
    this.curveReviewed = reviewed;
    save(CURVE_KEY, reviewed ? '1' : '0');
  }
}

export const setupProgress = new SetupProgress();
