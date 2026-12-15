import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import configJson from '$mock/fixtures/config.json';
import { ApiError, applyConfig, fetchConfig, fetchSignals, validateConfig } from '$lib/core/api';
import type { ControlStore } from '$lib/core/control.svelte';
import { draft } from '$lib/core/draft.svelte';
import { reviewRequest } from '$lib/core/reviewRequest.svelte';
import { t } from '$lib/core/settings.svelte';
import type { ApplyResult, ConfigDoc, ValidateResult } from '$lib/core/types';
import { quickSaver, QUICK_SETTLE_MS } from './quickSaver.svelte';

const toasts = vi.hoisted(() => ({
  items: new Map<number, { text: string; action: { run: () => void } | null }>(),
  next: 1,
}));

vi.mock('$ui/Toast.svelte', () => ({
  toast: (text: string, options: { action?: { run: () => void } } = {}) => {
    const id = toasts.next++;
    toasts.items.set(id, { text, action: options.action ?? null });
    return id;
  },
  updateToast: (
    id: number,
    patch: { text?: string; action?: { run: () => void } | null },
  ): void => {
    const item = toasts.items.get(id);
    if (item) Object.assign(item, patch);
  },
  dismissToast: (id: number) => toasts.items.delete(id),
  hasToast: (id: number) => toasts.items.has(id),
}));

vi.mock('$lib/core/cfg.svelte', async () => {
  const schema = (await import('$mock/fixtures/schema.json')).default;
  return { cfg: { schema, loadSchema: async () => undefined } };
});

vi.mock('$lib/core/api', async (original) => ({
  ...(await original<typeof import('$lib/core/api')>()),
  applyConfig: vi.fn(),
  validateConfig: vi.fn(),
  fetchSignals: vi.fn(),
  fetchConfig: vi.fn(),
}));

const COMFORT = 'control_comfort_c';
const STOVE = 'control_stove_enabled';
const base = configJson as unknown as ConfigDoc;
const apply = vi.mocked(applyConfig);
const check = vi.mocked(validateConfig);
const signals = vi.mocked(fetchSignals);
const latest = vi.mocked(fetchConfig);
const KP = 'control_feedback_kp';

const clean = (): ValidateResult => ({ valid: true, errors: [], warnings: [], effective: {} });

function control(): ControlStore {
  const ctl = {
    config: base,
    admin: true as boolean | null,
    refresh: vi.fn(async () => undefined),
  };
  return ctl as unknown as ControlStore;
}

function applied(config: ConfigDoc, changes: Record<string, unknown>): ApplyResult {
  const fields = { ...config.fields };
  for (const [id, value] of Object.entries(changes)) {
    const field = fields[id]!;
    fields[id] = { ...field, stored: value, value: value === null ? field.default : value };
  }
  return { config: { ...config, version: config.version + 1, fields } } as ApplyResult;
}

function serve(ctl: ControlStore): void {
  apply.mockImplementation(async (body) => applied(ctl.config!, body.changes));
}

function refuse(body: unknown): void {
  apply.mockRejectedValueOnce(new ApiError('api/v1/config', 429, body));
}

const last = () => [...toasts.items.values()].at(-1);

let ctl: ControlStore;

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-12-16T10:00:00Z'));
  apply.mockReset();
  check.mockReset();
  check.mockResolvedValue(clean());
  signals.mockReset();
  latest.mockReset();
  reviewRequest.pending = false;
  toasts.items.clear();
  draft.clear();
  quickSaver.reset();
  quickSaver.reviewOpen = false;
  ctl = control();
  quickSaver.attach(ctl);
  serve(ctl);
});

afterEach(() => {
  quickSaver.reset();
  vi.useRealTimers();
});

function edit(id: string, value: unknown): void {
  draft.set(id, value, ctl.config!);
  quickSaver.commit(id);
}

describe('quick saver', () => {
  it('applies quick edits made together as one change, with an undo', async () => {
    edit(COMFORT, 22);
    edit(STOVE, true);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(apply.mock.calls[0]![0]).toMatchObject({
      base_version: 1,
      changes: { [COMFORT]: 22, [STOVE]: true },
      comment: t('quickCommentSettings'),
      acknowledge: [],
    });
    expect(draft.count).toBe(0);
    expect(ctl.config?.version).toBe(2);
    expect(last()?.text).toBe(t('quickSaved'));
    expect(last()?.action).not.toBeNull();
  });

  it('waits out the spacing with a countdown, and edits made meanwhile join the same apply', async () => {
    refuse({ detail: 'at most one apply per 60 s', retry_after: 5 });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(quickSaver.phase).toBe('waiting');
    expect(quickSaver.seconds).toBe(6);
    expect(last()?.text).toBe(t('quickSavingIn', { s: 6 }));
    edit(STOVE, true);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(1000);
    expect(last()?.text).toBe(t('quickSavingIn', { s: 4 }));
    await vi.advanceTimersByTimeAsync(4000);
    expect(apply).toHaveBeenCalledTimes(2);
    expect(apply.mock.calls[1]![0].changes).toEqual({ [COMFORT]: 22, [STOVE]: true });
    expect(quickSaver.phase).toBe('idle');
    expect(draft.count).toBe(0);
    expect(toasts.items.size).toBe(1);
    expect(last()?.text).toBe(t('quickSaved'));
  });

  it('stops for the day without a retry time and keeps the change in the draft', async () => {
    refuse({ detail: 'at most 30 applies per day' });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(draft.changes).toEqual({ [COMFORT]: 22 });
    expect(quickSaver.notes[COMFORT]).toBe('daily_limit');
    expect(last()?.text).toBe(t('quickBlock_daily_limit'));
    edit(COMFORT, 22.5);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS * 2);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(quickSaver.precheck({}, [COMFORT])).toBe('daily_limit');
  });

  it('undoes through the draft, acknowledging the warning of a value outside the usual range', async () => {
    ctl.config = applied(base, { [COMFORT]: 25 }).config;
    edit(COMFORT, 21);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    refuse({ detail: 'at most one apply per 60 s', retry_after: 3 });
    check.mockResolvedValue({
      valid: true,
      errors: [],
      warnings: [{ field: COMFORT, code: 'outside_soft_range', message: '' }],
    } as unknown as ValidateResult);
    last()?.action?.run();
    expect(draft.changes).toEqual({ [COMFORT]: 25 });
    await vi.advanceTimersByTimeAsync(0);
    expect(quickSaver.undoing).toBe(true);
    expect(last()?.text).toBe(t('quickUndoingIn', { s: 4 }));
    toasts.items.clear();
    await vi.advanceTimersByTimeAsync(4000);
    expect(apply).toHaveBeenCalledTimes(3);
    expect(apply.mock.calls[2]![0]).toMatchObject({
      changes: { [COMFORT]: 25 },
      comment: t('quickUndoComment'),
      acknowledge: ['outside_soft_range'],
    });
    expect(draft.count).toBe(0);
    expect(last()?.text).toBe(t('quickUndone'));
  });

  it('resumes only a queued apply, not a draft left for the review', async () => {
    draft.set(COMFORT, 22, ctl.config!);
    quickSaver.resume();
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).not.toHaveBeenCalled();
    refuse({ detail: 'wait', retry_after: 2 });
    quickSaver.commit(COMFORT);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(quickSaver.phase).toBe('waiting');
    quickSaver.resume();
    await vi.advanceTimersByTimeAsync(3000);
    expect(apply).toHaveBeenCalledTimes(2);
    expect(draft.count).toBe(0);
  });

  it('leaves a value outside the usual range to the review', async () => {
    edit(COMFORT, 25);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).not.toHaveBeenCalled();
    expect(quickSaver.notes[COMFORT]).toBe('outside_soft_range');
  });

  it('lets the review take over: nothing is applied while it is open or after a cancel', async () => {
    quickSaver.reviewOpen = true;
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).not.toHaveBeenCalled();
    quickSaver.reviewOpen = false;
    refuse({ detail: 'wait', retry_after: 2 });
    edit(COMFORT, 22.5);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(quickSaver.phase).toBe('waiting');
    quickSaver.cancel();
    await vi.advanceTimersByTimeAsync(5000);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(quickSaver.phase).toBe('idle');
    expect(draft.changes).toEqual({ [COMFORT]: 22.5 });
  });

  it('retries on a conflict against the configuration it fetches itself', async () => {
    apply.mockRejectedValueOnce(new ApiError('api/v1/config', 409, { detail: 'version' }));
    latest.mockResolvedValue(applied(base, { [STOVE]: true }).config);
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(latest).toHaveBeenCalledTimes(1);
    expect(apply).toHaveBeenCalledTimes(2);
    expect(apply.mock.calls[1]![0].base_version).toBe(2);
    expect(draft.count).toBe(0);
  });

  it('drops the countdown when the draft empties meanwhile (stepped back to the stored value)', async () => {
    refuse({ detail: 'wait', retry_after: 5 });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(last()?.text).toBe(t('quickSavingIn', { s: 6 }));
    edit(COMFORT, base.fields[COMFORT]!.value);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(draft.count).toBe(0);
    expect(quickSaver.phase).toBe('idle');
    expect(toasts.items.size).toBe(0);
    await vi.advanceTimersByTimeAsync(6000);
    expect(apply).toHaveBeenCalledTimes(1);
  });

  it('drops the countdown and the left-over entry when the change is active already', async () => {
    refuse({ detail: 'wait', retry_after: 2 });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    ctl.config = applied(base, { [COMFORT]: 22 }).config;
    await vi.advanceTimersByTimeAsync(3000);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(draft.count).toBe(0);
    expect(toasts.items.size).toBe(0);
    expect(quickSaver.phase).toBe('idle');
  });

  it('stops at a field edited outside quick save during the countdown', async () => {
    refuse({ detail: 'wait', retry_after: 2 });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    draft.set(KP, 1.5, ctl.config!);
    await vi.advanceTimersByTimeAsync(3000);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(quickSaver.phase).toBe('idle');
    expect(quickSaver.notes[COMFORT]).toBe('other_changes');
    expect(last()?.text).toBe(t('quickBlock_other_changes'));
    expect(draft.changes).toEqual({ [COMFORT]: 22, [KP]: 1.5 });
  });

  it('sends the values the draft holds after a change made while the server checked', async () => {
    check.mockImplementationOnce(async () => {
      edit(COMFORT, 22.5);
      return clean();
    });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS * 2);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(apply.mock.calls[0]![0].changes).toEqual({ [COMFORT]: 22.5 });
    expect(draft.count).toBe(0);
  });

  it('never applies a restored, imported or earlier draft along with a quick edit', async () => {
    draft.loadChanges({ [STOVE]: true }, { label: 'x', comment: 'x' }, ctl.config);
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).not.toHaveBeenCalled();
    expect(quickSaver.notes[COMFORT]).toBe('other_changes');
    draft.clear();
    draft.set(STOVE, true, ctl.config!);
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).not.toHaveBeenCalled();
    draft.clear();
    edit(COMFORT, 22);
    draft.loadDocument({ [COMFORT]: 22 }, ctl.config!, null);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).not.toHaveBeenCalled();
  });

  it('puts an undo with other changes in the draft plainly in the review’s hands', async () => {
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    const undo = last()!.action!;
    draft.set(KP, 1.5, ctl.config!);
    undo.run();
    await vi.advanceTimersByTimeAsync(0);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(last()?.text).toBe(t('quickUndoWaits'));
    expect(toasts.items.size).toBe(1);
    last()?.action?.run();
    expect(reviewRequest.pending).toBe(true);
  });

  it('says so when an undo has nothing left to put back', async () => {
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    const undo = last()!.action!;
    ctl.config = applied(ctl.config!, { [COMFORT]: base.fields[COMFORT]!.stored }).config;
    undo.run();
    await vi.advanceTimersByTimeAsync(0);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(draft.count).toBe(0);
    expect(last()?.text).toBe(t('quickUndone'));
  });

  it('hands an undo to the review that opens while the server checks it', async () => {
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    const undo = last()!.action!;
    check.mockImplementationOnce(async () => {
      quickSaver.reviewOpen = true;
      quickSaver.cancel();
      return clean();
    });
    undo.run();
    await vi.advanceTimersByTimeAsync(0);
    expect(apply).toHaveBeenCalledTimes(1);
    expect(last()?.text).toBe(t('quickUndoReview'));
    expect(draft.changes).toEqual({ [COMFORT]: base.fields[COMFORT]!.stored });
  });

  it('says why a change from Home did not save, with a way to the review', async () => {
    check.mockRejectedValueOnce(new TypeError('network'));
    draft.set(COMFORT, 22, ctl.config!);
    expect(quickSaver.offer(COMFORT, 'home')).toBeNull();
    await vi.advanceTimersByTimeAsync(0);
    expect(last()?.text).toBe(t('quickBlock_failed'));
    last()?.action?.run();
    expect(reviewRequest.pending).toBe(true);
    reviewRequest.pending = false;
    apply.mockRejectedValueOnce(new ApiError('api/v1/config', 403, { detail: 'admin' }));
    expect(quickSaver.offer(COMFORT, 'home')).toBeNull();
    await vi.advanceTimersByTimeAsync(0);
    expect(last()?.text).toBe(t('quickBlock_not_admin'));
    expect(last()?.action).not.toBeNull();
  });

  it('reports an apply that landed after the review took over, and leaves the draft alone', async () => {
    apply.mockImplementationOnce(async (body) => {
      const done = applied(ctl.config!, body.changes);
      quickSaver.reset();
      draft.clear();
      draft.set(STOVE, true, ctl.config!);
      return done;
    });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(last()?.text).toBe(t('quickSavedLate'));
    expect(last()?.action).not.toBeNull();
    expect(draft.changes).toEqual({ [STOVE]: true });
  });

  it('tries again an hour after the daily limit', async () => {
    refuse({ detail: 'at most 30 applies per day' });
    edit(COMFORT, 22);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    edit(COMFORT, 22.5);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).toHaveBeenCalledTimes(1);
    vi.setSystemTime(Date.now() + 61 * 60_000);
    edit(COMFORT, 22.4);
    await vi.advanceTimersByTimeAsync(QUICK_SETTLE_MS);
    expect(apply).toHaveBeenCalledTimes(2);
    expect(draft.count).toBe(0);
  });

  it('after a reload leaves an old queue or one against another version to the review', async () => {
    draft.set(COMFORT, 22, ctl.config!);
    quickSaver.commit(COMFORT, 'settings', 60_000);
    vi.setSystemTime(Date.now() + 11 * 60_000);
    quickSaver.resume();
    expect(last()?.text).toBe(t('quickResumeStale'));
    await vi.advanceTimersByTimeAsync(60_000);
    expect(apply).not.toHaveBeenCalled();
    expect(draft.changes).toEqual({ [COMFORT]: 22 });

    toasts.items.clear();
    draft.clear();
    draft.set(COMFORT, 22, ctl.config!);
    quickSaver.commit(COMFORT, 'settings', 60_000);
    ctl.config = applied(base, { [STOVE]: true }).config;
    quickSaver.resume();
    expect(last()?.text).toBe(t('quickResumeStale'));
    await vi.advanceTimersByTimeAsync(60_000);
    expect(apply).not.toHaveBeenCalled();
  });
});

describe('quick saver admin check', () => {
  it('learns from a refusal that the user is no admin', async () => {
    ctl.admin = null;
    signals.mockRejectedValue(new ApiError('api/v1/config/signals', 403));
    expect(await quickSaver.probeAdmin()).toBe(false);
    expect(ctl.admin).toBe(false);
  });

  it('does not ask again for a while after a failure that is not a refusal', async () => {
    ctl.admin = null;
    vi.setSystemTime(new Date('2026-12-16T11:00:00Z'));
    signals.mockRejectedValue(new ApiError('api/v1/config/signals', 503));
    expect(await quickSaver.probeAdmin()).toBeNull();
    expect(await quickSaver.probeAdmin()).toBeNull();
    expect(signals).toHaveBeenCalledTimes(1);
    vi.setSystemTime(new Date('2026-12-16T11:01:00Z'));
    signals.mockResolvedValue({} as Awaited<ReturnType<typeof fetchSignals>>);
    expect(await quickSaver.probeAdmin()).toBe(true);
    expect(signals).toHaveBeenCalledTimes(2);
  });
});
