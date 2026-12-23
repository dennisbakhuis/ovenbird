import { untrack } from 'svelte';
import { fetchHealth, fetchLiveTicket, fetchSnapshot } from './api';
import { backoffDelay, wsUrl } from './backoff';
import { TicketSocket } from './ticketSocket';
import type { Health, ServerMessage, Snapshot } from './types';
import { signalWake } from './wake';

/** Silence after which an open stream counts as dead: the service sends every few seconds. */
export const STALE_MS = 60_000;

/** Close code with which the service ends a connection that reached its maximum lifetime. */
export const RECONNECT_CLOSE = 4000;

/** Longest pause before reconnecting after a planned close. */
const RECONNECT_JITTER_MS = 1000;

export interface SocketLike {
  onopen: ((event: unknown) => void) | null;
  onmessage: ((event: { data: unknown }) => void) | null;
  onclose: ((event: unknown) => void) | null;
  close(): void;
}

export interface LiveDeps {
  createSocket: () => SocketLike;
  loadHealth: () => Promise<Health>;
  loadSnapshot: () => Promise<Snapshot>;
  setTimer: (fn: () => void, ms: number) => number;
  clearTimer: (id: number) => void;
  random: () => number;
  now: () => number;
  /** Whether the page is visible; a hidden tab is left alone. */
  visible: () => boolean;
  /** Call `onShow` when the page is shown again or the network returns; returns the unsubscribe. */
  watchPage: (onShow: () => void) => () => void;
}

/**
 * Parse a WebSocket payload into a server message, or null when it is not understood.
 */
export function parseMessage(raw: unknown): ServerMessage | null {
  if (typeof raw !== 'string') return null;
  try {
    const parsed = JSON.parse(raw) as { type?: unknown; data?: unknown };
    const known = ['snapshot', 'health', 'decision', 'config'];
    if (typeof parsed.type === 'string' && known.includes(parsed.type) && parsed.data) {
      return parsed as ServerMessage;
    }
  } catch {
    return null;
  }
  return null;
}

/**
 * Reactive live state: latest snapshot and health, WebSocket connectivity and a 1 s clock.
 * `connected` is false until the first open; `lost` is true only once a connection attempt has
 * ended without a stream, so a page still opening its first socket shows no outage.
 *
 * A visible page that has heard nothing for `STALE_MS` (the device slept, the tab was frozen, or
 * the connection died without a close) drops its socket, connects again at once and wakes every
 * poller, so the page shows the present instead of the moment it went to sleep.
 */
export class LiveStore {
  snapshot = $state<Snapshot | null>(null);
  health = $state<Health | null>(null);
  connected = $state(false);
  lost = $state(false);
  receivedAt = $state(0);
  decisionSeq = $state(0);
  configVersion = $state<number | null>(null);
  now = $state(0);
  /** Whether the service runs a simulation, whose clock may run faster than real time. */
  simulation = $state(false);
  attempt = 0;

  #deps: LiveDeps;
  #socket: SocketLike | null = null;
  #retryTimer: number | null = null;
  #clockTimer: number | null = null;
  #running = false;
  #heardAt = 0;
  #unwatch: (() => void) | null = null;
  #anchorAt = 0;
  #anchorReceived = 0;
  #rate = 1;
  #candidate: number | null = null;

  constructor(deps: LiveDeps) {
    this.#deps = deps;
    this.now = deps.now();
  }

  start(): void {
    if (this.#running) return;
    this.#running = true;
    this.#unwatch = this.#deps.watchPage(() => this.#onShow());
    this.#tickClock();
    this.#connect();
  }

  stop(): void {
    this.#running = false;
    this.#unwatch?.();
    this.#unwatch = null;
    if (this.#retryTimer !== null) this.#deps.clearTimer(this.#retryTimer);
    if (this.#clockTimer !== null) this.#deps.clearTimer(this.#clockTimer);
    this.#retryTimer = null;
    this.#clockTimer = null;
    this.#dropSocket();
    this.connected = false;
    this.lost = false;
  }

  applySnapshot(snapshot: Snapshot): void {
    this.snapshot = snapshot;
    this.receivedAt = this.#deps.now();
    this.now = this.receivedAt;
    this.#observeRate(Date.parse(snapshot.at), this.receivedAt);
  }

  /**
   * Estimate how fast the service clock runs (a simulation runs faster than real time).
   * A rate other than 1 is only adopted when two measurements in a row agree: a single
   * jump in snapshot time, as after a tab slept for hours, is not a faster clock. Only a
   * simulation uses the estimate: a real installation runs in real time, and a throttled
   * background tab that receives its messages late must not slow its clock down.
   */
  #observeRate(at: number, received: number): void {
    if (Number.isNaN(at)) return;
    const elapsed = received - this.#anchorReceived;
    if (this.#anchorReceived === 0 || elapsed > 120_000 || at < this.#anchorAt) {
      this.#anchorAt = at;
      this.#anchorReceived = received;
      this.#candidate = null;
      return;
    }
    if (elapsed < 3_000) return;
    const ratio = (at - this.#anchorAt) / elapsed;
    this.#anchorAt = at;
    this.#anchorReceived = received;
    if (ratio > 0.8 && ratio < 1.25) {
      this.#rate = 1;
      this.#candidate = null;
      return;
    }
    const measured = Math.min(Math.max(ratio, 0.1), 3_600);
    const previous = this.#candidate;
    this.#candidate = measured;
    if (previous !== null && Math.abs(measured - previous) <= 0.25 * previous) {
      this.#rate = measured;
    }
  }

  /**
   * The service's current time in epoch ms: the latest snapshot time plus the real time elapsed
   * since it arrived, scaled by the observed clock rate in a simulation. Falls back to the
   * browser clock.
   * Not reactive; read `now` alongside it where the value must refresh.
   */
  serviceNow(): number {
    return untrack(() => {
      const at = this.snapshot ? Date.parse(this.snapshot.at) : NaN;
      const real = this.#deps.now();
      if (Number.isNaN(at)) return real;
      const elapsed = Math.max(0, real - this.receivedAt);
      return at + elapsed * (this.simulation ? this.#rate : 1);
    });
  }

  /**
   * The service clock as a reactive read: `serviceNow()`, refreshed by the 1 s tick.
   */
  get clock(): number {
    void this.now;
    return this.serviceNow();
  }

  #tickClock(): void {
    this.now = this.#deps.now();
    this.#checkStale();
    this.#clockTimer = this.#deps.setTimer(() => this.#tickClock(), 1000);
  }

  /**
   * The page was shown again or the network returned: retry a waiting reconnect at once, or
   * check whether the open stream went quiet while the page was away.
   */
  #onShow(): void {
    if (!this.#running || !this.#deps.visible()) return;
    this.now = this.#deps.now();
    if (this.#retryTimer !== null) {
      this.#deps.clearTimer(this.#retryTimer);
      this.#retryTimer = null;
      this.#connect();
      signalWake();
      return;
    }
    this.#checkStale();
  }

  #checkStale(): void {
    if (!this.#running || this.#socket === null || !this.#deps.visible()) return;
    if (this.#deps.now() - this.#heardAt < STALE_MS) return;
    this.#dropSocket();
    this.attempt = 0;
    this.#anchorReceived = 0;
    this.#candidate = null;
    this.#rate = 1;
    this.#connect();
    signalWake();
  }

  #dropSocket(): void {
    const socket = this.#socket;
    this.#socket = null;
    if (!socket) return;
    socket.onopen = null;
    socket.onmessage = null;
    socket.onclose = null;
    socket.close();
  }

  async #refresh(): Promise<void> {
    const [health, snapshot] = await Promise.allSettled([
      this.#deps.loadHealth(),
      this.#deps.loadSnapshot(),
    ]);
    if (health.status === 'fulfilled') this.health = health.value;
    if (snapshot.status === 'fulfilled' && this.snapshot === null)
      this.applySnapshot(snapshot.value);
  }

  #connect(): void {
    this.#retryTimer = null;
    if (!this.#running) return;
    void this.#refresh();
    const socket = this.#deps.createSocket();
    this.#socket = socket;
    this.#heardAt = this.#deps.now();
    socket.onopen = () => {
      this.#heardAt = this.#deps.now();
      this.attempt = 0;
      this.connected = true;
      this.lost = false;
      void this.#refresh();
    };
    socket.onmessage = (event) => {
      this.#heardAt = this.#deps.now();
      const message = parseMessage(event.data);
      if (!message) return;
      if (message.type === 'snapshot') this.applySnapshot(message.data);
      else if (message.type === 'health') this.health = message.data;
      else if (message.type === 'decision') this.decisionSeq += 1;
      else this.configVersion = message.data.version;
    };
    socket.onclose = (event) => {
      this.connected = false;
      this.#socket = null;
      if (!this.#running) return;
      const code = (event as { code?: unknown } | null | undefined)?.code;
      if (code === RECONNECT_CLOSE) {
        this.attempt = 0;
        const pause = Math.round(this.#deps.random() * RECONNECT_JITTER_MS);
        this.#retryTimer = this.#deps.setTimer(() => this.#connect(), pause);
        return;
      }
      this.lost = true;
      const delay = backoffDelay(this.attempt, this.#deps.random);
      this.attempt += 1;
      this.#retryTimer = this.#deps.setTimer(() => this.#connect(), delay);
    };
  }
}

/**
 * Build the browser dependencies: the WebSocket opened with a live pass (or the mock stream in
 * mock mode) and fetch.
 */
export async function browserDeps(): Promise<LiveDeps> {
  let createSocket: () => SocketLike;
  if (import.meta.env.MODE === 'mock') {
    const { MockSocket } = await import('$mock/socket');
    createSocket = () => new MockSocket();
  } else {
    createSocket = () =>
      new TicketSocket(
        wsUrl(location),
        fetchLiveTicket,
        (url) => new WebSocket(url) as unknown as SocketLike,
      );
  }
  return {
    createSocket,
    loadHealth: () => fetchHealth(),
    loadSnapshot: () => fetchSnapshot(),
    setTimer: (fn, ms) => window.setTimeout(fn, ms),
    clearTimer: (id) => window.clearTimeout(id),
    random: Math.random,
    now: () => Date.now(),
    visible: () => document.visibilityState === 'visible',
    watchPage: (onShow) => {
      const onVisibility = () => {
        if (document.visibilityState === 'visible') onShow();
      };
      document.addEventListener('visibilitychange', onVisibility);
      window.addEventListener('pageshow', onShow);
      window.addEventListener('online', onShow);
      return () => {
        document.removeEventListener('visibilitychange', onVisibility);
        window.removeEventListener('pageshow', onShow);
        window.removeEventListener('online', onShow);
      };
    },
  };
}
