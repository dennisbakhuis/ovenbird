import {
  ApiError,
  applyConfig,
  failureKind,
  fetchConfig,
  fetchSignals,
  validateConfig,
} from '$lib/core/api';
import { STORAGE_PREFIX } from '$lib/core/brand';
import { cfg } from '$lib/core/cfg.svelte';
import type { ControlStore } from '$lib/core/control.svelte';
import { DRAFT_STORAGE_KEY, draft, type DraftEvent } from '$lib/core/draft.svelte';
import { reviewRequest } from '$lib/core/reviewRequest.svelte';
import { t } from '$lib/core/settings.svelte';
import type { ConfigDoc } from '$lib/core/types';
import { dismissToast, hasToast, toast, updateToast, type ToastAction } from '$ui/Toast.svelte';
import type { MessageKey } from '$lib/i18n';
import {
  QUICK_FIELDS,
  appliedFields,
  dailyActive,
  marked,
  queueBlock,
  rateOutcome,
  resumable,
  secondsLeft,
  serverCheck,
  undoChanges,
  type QuickBlock,
  type QuickPlace,
} from './quicksave';

/** Pause after the last change of a quick field (a stepper that settles) before it applies. */
export const QUICK_SETTLE_MS = 800;
/** How long a failed admin check (not a refusal) is trusted before it is asked again. */
const PROBE_RETRY_MS = 30_000;
/** Added to the service's `retry_after`, which it rounds to a tenth and may round down. */
const RETRY_MARGIN_MS = 500;
const TICK_MS = 250;
const ATTEMPTS = 4;
const STORAGE_KEY = `${STORAGE_PREFIX}quick`;
const LOCK_NAME = `${STORAGE_PREFIX}quick-apply`;

export type QuickPhase = 'idle' | 'waiting' | 'saving';

interface SavedChange {
  fields: string[];
  before: ConfigDoc;
}

interface QuickState {
  queued: [string, unknown][];
  undo: [string, unknown][];
  queuedAt: number | null;
  place: QuickPlace;
  dailyAt: number | null;
}

function storage(): Storage | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage;
  } catch {
    return null;
  }
}

function sameChanges(a: Record<string, unknown>, b: Record<string, unknown>): boolean {
  const keys = Object.keys(a);
  return (
    keys.length === Object.keys(b).length &&
    marked(new Map(Object.entries(a)), b).size === keys.length
  );
}

function entries(list: unknown): [string, unknown][] {
  return Array.isArray(list)
    ? list.filter(
        (entry): entry is [string, unknown] =>
          Array.isArray(entry) && entry.length === 2 && QUICK_FIELDS.has(entry[0]),
      )
    : [];
}

async function exclusive(run: () => Promise<void>): Promise<void> {
  const locks = typeof navigator === 'undefined' ? undefined : navigator.locks;
  if (locks?.request) await locks.request(LOCK_NAME, run);
  else await run();
}

/**
 * Quick save as a coalescing apply queue. A quick-field edit goes into the settings draft like
 * any other, so it survives a reload, and is marked as queued with its value. The saver applies
 * the draft with one `PUT config` only when every drafted field carries such a mark (a restored
 * version, an import or a change left for the review never goes along), the user is an
 * administrator and the values pass the soft range and the server's check. While the service
 * asks to wait (one apply a minute), a single toast counts down and later quick edits join the
 * same apply. Undo puts the earlier values into the draft and goes through the same queue,
 * acknowledging the server's warnings. A queued apply resumes after a reload when it is recent
 * and the configuration has not moved on; otherwise it waits for the review. Opening the review,
 * applying or discarding the draft takes over and cancels a pending quick apply. Each outcome
 * resolves the status toast; from Home a refusal comes with a Review button. Tabs share the
 * draft and the queue through storage, and one tab at a time applies (Web Locks, when present).
 */
class QuickSaver {
  notes = $state<Record<string, QuickBlock>>({});
  phase = $state<QuickPhase>('idle');
  waitUntil = $state<number | null>(null);
  now = $state(Date.now());
  reviewOpen = $state(false);
  #ctl: ControlStore | null = null;
  #queued = new Map<string, unknown>();
  #undo = new Map<string, unknown>();
  #queuedAt: number | null = null;
  #place: QuickPlace = 'settings';
  #dailyAt: number | null = null;
  #probeFailedAt = -Infinity;
  #probing: Promise<boolean | null> | null = null;
  #settle: ReturnType<typeof setTimeout> | null = null;
  #wake: ReturnType<typeof setTimeout> | null = null;
  #ticker: ReturnType<typeof setInterval> | null = null;
  #toastId: number | null = null;
  #pending: 'save' | 'undo' | null = null;
  #pendingToast = false;
  #running = false;
  #again = false;
  #epoch = 0;
  #pruning = false;
  #stop: (() => void)[] = [];

  constructor() {
    this.#load();
    this.#stop.push(draft.listen((event) => this.#onDraft(event)));
  }

  /**
   * Connect the control store whose configuration quick applies update, and follow the draft and
   * the queue that other tabs store.
   */
  attach(ctl: ControlStore): void {
    if (this.#ctl === ctl) return;
    this.#ctl = ctl;
    if (typeof window === 'undefined') return;
    const onStorage = (event: StorageEvent) => {
      if (event.key === null || event.key === DRAFT_STORAGE_KEY) draft.reload();
      if (event.key === null || event.key === STORAGE_KEY) this.#load();
    };
    window.addEventListener('storage', onStorage);
    this.#stop.push(() => window.removeEventListener('storage', onStorage));
  }

  /**
   * Stop every timer and listener (hot module reload).
   */
  dispose(): void {
    this.#halt();
    for (const stop of this.#stop.splice(0)) stop();
  }

  /**
   * Seconds left before the queued apply is sent, 0 when it is not waiting.
   */
  get seconds(): number {
    return this.waitUntil === null ? 0 : secondsLeft(this.waitUntil, this.now);
  }

  /**
   * Whether the queued apply is an undo (every drafted field holds an undone value).
   */
  get undoing(): boolean {
    const fields = Object.keys(draft.changes);
    return fields.length > 0 && marked(this.#undo, draft.changes).size === fields.length;
  }

  /**
   * Pick up a quick apply that was queued when the page went away (after a reload): only when
   * the draft holds nothing but the queued values, the queue is less than ten minutes old and
   * the configuration is still the one the draft is based on. Otherwise the change waits for
   * the review, and a short toast says so.
   */
  resume(): void {
    const config = this.#ctl?.config ?? null;
    const fields = Object.keys(draft.changes);
    const queued = marked(this.#queued, draft.changes);
    if (fields.length === 0 || queued.size !== fields.length) {
      if (this.#queued.size > 0) this.#forget();
      return;
    }
    if (resumable(this.#queuedAt, Date.now(), draft.base, config?.version ?? null)) {
      this.commit(undefined, this.#place, 0);
      return;
    }
    this.#forget();
    toast(t('quickResumeStale'), {
      tone: 'info',
      testid: 'quick-stale',
      action: this.#reviewAction(),
    });
  }

  /**
   * A quick field was committed (changed, left, or a stepper settled): mark its drafted value as
   * queued and apply the draft after `delayMs` when the rules allow it. Edits that come in
   * meanwhile join the same apply.
   */
  commit(id?: string, place: QuickPlace = 'settings', delayMs = QUICK_SETTLE_MS): void {
    if (id !== undefined) {
      if (!QUICK_FIELDS.has(id)) return;
      this.#undo.delete(id);
      if (draft.has(id)) this.#queued.set(id, draft.changes[id]);
      else this.#queued.delete(id);
      delete this.notes[id];
    }
    this.#place = place;
    this.#queuedAt = Date.now();
    this.#save();
    this.#clear('settle');
    this.#settle = setTimeout(() => {
      this.#settle = null;
      void this.#run();
    }, delayMs);
  }

  /**
   * Hand a value already put in the draft (the comfort sheet on Home) to the queue: applied at
   * once when the rules allow it. Returns why it waits for the review instead, or null.
   */
  offer(id: string, place: QuickPlace = 'home'): QuickBlock | null {
    this.#undo.delete(id);
    const block = this.precheck({}, [id]);
    if (block === null) this.commit(id, place, 0);
    else this.#save();
    return block;
  }

  /**
   * Why the draft, with `extra` on top, would not be applied straight away (null when it would),
   * from what is known without asking the server. The fields of `extra` and `fresh` count as
   * quick-committed now.
   */
  precheck(extra: Record<string, unknown> = {}, fresh: readonly string[] = []): QuickBlock | null {
    const changes = { ...draft.changes, ...extra };
    const now = new Set([...Object.keys(extra), ...fresh]);
    const undo = marked(this.#undo, changes);
    for (const id of now) undo.delete(id);
    return queueBlock({
      changes,
      admin: this.#ctl?.admin ?? null,
      schema: cfg.schema,
      config: this.#ctl?.config ?? null,
      undo,
      queued: new Set([...marked(this.#queued, changes), ...now]),
      daily: dailyActive(this.#dailyAt, Date.now()),
    });
  }

  /**
   * Learn whether the user is an administrator when no admin action has told yet: listing the
   * signal candidates needs the admin role. Leaves the signal pickers' own state alone. A 403
   * means no admin; any other failure (a 401 too: not signed in) is not asked again for half a
   * minute.
   */
  async probeAdmin(): Promise<boolean | null> {
    const ctl = this.#ctl;
    if (!ctl) return null;
    if (ctl.admin !== null) return ctl.admin;
    if (Date.now() - this.#probeFailedAt < PROBE_RETRY_MS) return null;
    this.#probing ??= fetchSignals()
      .then(() => {
        ctl.admin = true;
        return true;
      })
      .catch((error: unknown) => {
        if (failureKind(error) === 'forbidden') ctl.admin = false;
        else this.#probeFailedAt = Date.now();
        return ctl.admin;
      })
      .finally(() => {
        this.#probing = null;
      });
    return this.#probing;
  }

  /**
   * Undo a quick save: put each field's earlier stored value back into the draft and apply it
   * through the queue. Living in the draft, an undo survives a closed toast and a reload.
   */
  undo(saved: SavedChange): void {
    const ctl = this.#ctl;
    if (!ctl?.config) return;
    let locked = false;
    let any = false;
    for (const [id, value] of Object.entries(undoChanges(saved.fields, saved.before))) {
      if (ctl.config.fields[id]?.locked) {
        locked = true;
        continue;
      }
      if (value === null) draft.reset(id, ctl.config);
      else draft.set(id, value, ctl.config);
      if (draft.has(id)) {
        this.#undo.set(id, draft.changes[id]);
        this.#queued.set(id, draft.changes[id]);
        any = true;
      } else {
        this.#undo.delete(id);
        this.#queued.delete(id);
      }
    }
    if (!any) {
      this.#save();
      this.#status(locked ? t('quickBlock_locked') : t('quickUndone'), null, undefined, 'ok');
      return;
    }
    this.#pending = 'undo';
    this.#status(t('quickUndoing'), null, null);
    this.commit(undefined, this.#place, 0);
  }

  /**
   * Stop a pending quick apply because the review takes over; the draft keeps the changes. An
   * apply already on its way still lands, but no longer touches the draft.
   */
  cancel(): void {
    const undo = this.#pending === 'undo';
    this.#epoch += 1;
    this.#halt();
    if (undo) {
      this.#pending = null;
      this.#status(t('quickUndoReview'), null, undefined, 'info');
    } else this.#dismissPending();
    this.#forget();
  }

  /**
   * Forget a pending quick apply, its notes and marks (the draft was applied or discarded).
   */
  reset(): void {
    this.#epoch += 1;
    this.#halt();
    this.#dismissPending();
    this.#forget();
    this.notes = {};
    this.#undo.clear();
    this.#dailyAt = null;
    this.#place = 'settings';
    this.waitUntil = null;
    this.#save();
  }

  /**
   * Show why a Home change went to the review instead of applying straight away.
   */
  explain(block: QuickBlock): void {
    if (block === 'no_change') return;
    toast(t(`quickBlock_${block}` as MessageKey), { tone: 'info', testid: 'quick-fallback' });
  }

  async #run(): Promise<void> {
    if (this.#running) {
      this.#again = true;
      return;
    }
    this.#running = true;
    try {
      await exclusive(() => this.#loop());
    } finally {
      this.#running = false;
      if (this.#again) {
        this.#again = false;
        void this.#run();
      }
    }
  }

  async #loop(): Promise<void> {
    for (let attempt = 0; attempt < ATTEMPTS; attempt += 1) {
      const ctl = this.#ctl;
      draft.reload();
      this.#load();
      for (const id of Object.keys(this.notes)) if (!draft.has(id)) delete this.notes[id];
      if (!ctl?.config || draft.count === 0) return this.#idle();
      if (this.reviewOpen) return this.cancel();
      const epoch = this.#epoch;
      await cfg.loadSchema();
      const admin = await this.probeAdmin();
      if (epoch !== this.#epoch) return;
      const changes = { ...draft.changes };
      const undo = marked(this.#undo, changes);
      const block = queueBlock({
        changes,
        admin,
        schema: cfg.schema,
        config: ctl.config,
        undo,
        queued: marked(this.#queued, changes),
        daily: dailyActive(this.#dailyAt, Date.now()),
      });
      if (block) return this.#blocked(block, changes);
      if (this.waitUntil !== null && this.waitUntil > Date.now())
        return this.#waitFor(this.waitUntil);
      this.#stopTicker();
      this.phase = 'saving';
      let acknowledge: string[];
      try {
        const checked = serverCheck(await validateConfig(changes), undo);
        if (epoch !== this.#epoch) return;
        if ('block' in checked) return this.#blocked(checked.block, changes);
        acknowledge = checked.acknowledge;
      } catch {
        if (epoch !== this.#epoch) return;
        return this.#blocked('failed', changes);
      }
      if (this.reviewOpen) return this.cancel();
      if (!sameChanges(changes, draft.changes)) continue;
      const before = ctl.config;
      const undoing = undo.size === Object.keys(changes).length;
      try {
        const done = await applyConfig({
          base_version: before.version,
          changes,
          comment: undoing
            ? t('quickUndoComment')
            : t(this.#place === 'home' ? 'quickCommentHome' : 'quickCommentSettings'),
          acknowledge,
        });
        ctl.admin = true;
        this.waitUntil = null;
        if (!ctl.config || done.config.version >= ctl.config.version) ctl.config = done.config;
        void ctl.refresh();
        if (epoch !== this.#epoch) return this.#done(Object.keys(changes), before, undoing, true);
        for (const id of appliedFields(changes, draft.changes)) {
          this.#undo.delete(id);
          this.#queued.delete(id);
        }
        this.#prune(done.config);
        this.#done(Object.keys(changes), before, undoing, false);
        if (draft.count === 0) {
          this.#forget();
          return this.#idle();
        }
      } catch (error) {
        if (epoch !== this.#epoch) return;
        const kind = failureKind(error);
        if (kind === 'rate_limited') {
          const outcome = rateOutcome(error instanceof ApiError ? error.body : null);
          if (outcome === 'daily') {
            this.#dailyAt = Date.now();
            this.#save();
            return this.#blocked('daily_limit', changes);
          }
          this.waitUntil = Date.now() + outcome.wait * 1000 + RETRY_MARGIN_MS;
          continue;
        }
        if (kind === 'conflict') {
          await this.#latest(ctl);
          continue;
        }
        if (kind === 'forbidden') {
          ctl.admin = false;
          return this.#blocked('not_admin', changes);
        }
        return this.#blocked(kind === 'invalid' ? 'invalid' : 'failed', changes);
      }
    }
    this.#blocked('failed', { ...draft.changes });
  }

  async #latest(ctl: ControlStore): Promise<void> {
    try {
      const config = await fetchConfig();
      if (!ctl.config || config.version >= ctl.config.version) ctl.config = config;
    } catch {
      return;
    }
  }

  #waitFor(until: number): void {
    const kind = this.undoing ? 'undo' : 'save';
    const fresh = this.phase !== 'waiting' || this.#pending !== kind || !this.#toastOpen();
    this.phase = 'waiting';
    this.now = Date.now();
    this.#pending = kind;
    if (fresh) this.#status(this.#waitText(), null, null, 'ok', this.#waitText(true));
    this.#clear('wake');
    this.#wake = setTimeout(
      () => {
        this.#wake = null;
        void this.#run();
      },
      Math.max(0, until - Date.now()),
    );
    if (this.#ticker === null)
      this.#ticker = setInterval(() => {
        this.now = Date.now();
        if (this.phase === 'waiting' && this.#toastOpen())
          updateToast(this.#toastId!, { text: this.#waitText() }, null);
      }, TICK_MS);
  }

  #waitText(spoken = false): string {
    const s = this.seconds;
    if (spoken) return t(this.undoing ? 'quickUndoingAbout' : 'quickSavingAbout', { s });
    return t(this.undoing ? 'quickUndoingIn' : 'quickSavingIn', { s });
  }

  #done(fields: string[], before: ConfigDoc, undoing: boolean, late: boolean): void {
    this.#pending = null;
    if (undoing) return this.#status(t('quickUndone'), null);
    const action: ToastAction = {
      label: t('quickUndo'),
      testid: 'quick-undo',
      run: () => this.undo({ fields, before }),
    };
    this.#status(late ? t('quickSavedLate') : t('quickSaved'), action);
  }

  #blocked(block: QuickBlock, changes: Record<string, unknown>): void {
    const shown = this.#pending !== null || (this.#pendingToast && this.#toastOpen());
    const undo = this.#pending === 'undo' || marked(this.#undo, changes).size > 0;
    const home = this.#place === 'home';
    this.#halt();
    this.#forget();
    const config = this.#ctl?.config;
    if (block === 'no_change') {
      if (config) this.#prune(config);
      this.#dismissPending();
      return;
    }
    for (const id of Object.keys(changes)) if (QUICK_FIELDS.has(id)) this.notes[id] = block;
    const text =
      undo && block === 'other_changes'
        ? t('quickUndoWaits')
        : t(`quickBlock_${block}` as MessageKey);
    this.#pending = null;
    if (shown || undo || home || block === 'daily_limit')
      this.#status(text, home || undo ? this.#reviewAction() : null, undefined, 'warn');
    else this.#dismissPending();
  }

  #reviewAction(): ToastAction {
    return {
      label: t('quickReview'),
      testid: 'quick-review',
      run: () => {
        reviewRequest.pending = true;
      },
    };
  }

  #idle(): void {
    this.#halt(false);
    this.#dismissPending();
  }

  #halt(settle = true): void {
    if (settle) this.#clear('settle');
    this.#clear('wake');
    this.#stopTicker();
    this.phase = 'idle';
  }

  #dismissPending(): void {
    if (this.#pendingToast && this.#toastOpen()) dismissToast(this.#toastId!);
    this.#pendingToast = false;
    this.#pending = null;
  }

  #toastOpen(): boolean {
    return this.#toastId !== null && hasToast(this.#toastId);
  }

  #status(
    text: string,
    action: ToastAction | null,
    timeoutMs: number | null | undefined = undefined,
    tone: 'ok' | 'info' | 'warn' = 'ok',
    spoken: string | null = null,
  ): void {
    this.#pendingToast = timeoutMs === null;
    if (this.#toastOpen()) updateToast(this.#toastId!, { text, action, tone, spoken }, timeoutMs);
    else
      this.#toastId = toast(text, {
        tone,
        action: action ?? undefined,
        testid: 'quick-toast',
        timeoutMs,
        spoken,
      });
  }

  #onDraft(event: DraftEvent): void {
    if (this.#pruning) return;
    if (event.kind === 'revert') {
      this.#queued.delete(event.field);
      this.#undo.delete(event.field);
      delete this.notes[event.field];
    } else {
      this.#queued.clear();
      this.#undo.clear();
      this.#queuedAt = null;
    }
    this.#save();
    if (this.phase === 'waiting') void this.#run();
  }

  #prune(config: ConfigDoc): void {
    this.#pruning = true;
    try {
      draft.prune(config);
    } finally {
      this.#pruning = false;
    }
  }

  #forget(): void {
    this.#queued.clear();
    this.#undo.clear();
    this.#queuedAt = null;
    this.#save();
  }

  #stopTicker(): void {
    if (this.#ticker !== null) clearInterval(this.#ticker);
    this.#ticker = null;
  }

  #clear(which: 'settle' | 'wake'): void {
    const timer = which === 'settle' ? this.#settle : this.#wake;
    if (timer !== null) clearTimeout(timer);
    if (which === 'settle') this.#settle = null;
    else this.#wake = null;
  }

  #save(): void {
    const state: QuickState = {
      queued: [...this.#queued],
      undo: [...this.#undo],
      queuedAt: this.#queuedAt,
      place: this.#place,
      dailyAt: this.#dailyAt,
    };
    try {
      const store = storage();
      if (state.queued.length === 0 && state.undo.length === 0 && state.dailyAt === null)
        store?.removeItem(STORAGE_KEY);
      else store?.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      return;
    }
  }

  #load(): void {
    const store = storage();
    if (!store) return;
    let stored: Partial<QuickState>;
    try {
      stored = JSON.parse(store.getItem(STORAGE_KEY) ?? '{}') as Partial<QuickState>;
    } catch {
      stored = {};
    }
    this.#queued = new Map(entries(stored.queued));
    this.#undo = new Map(entries(stored.undo));
    this.#queuedAt = typeof stored.queuedAt === 'number' ? stored.queuedAt : null;
    this.#place = stored.place === 'home' ? 'home' : 'settings';
    this.#dailyAt = typeof stored.dailyAt === 'number' ? stored.dailyAt : null;
  }
}

export const quickSaver = new QuickSaver();

if (import.meta.hot) import.meta.hot.dispose(() => quickSaver.dispose());
