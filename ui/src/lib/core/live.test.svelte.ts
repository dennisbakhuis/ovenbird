import { describe, expect, it, vi } from 'vitest';
import { health, makeSnapshot } from '$mock/fixtures';
import {
  LiveStore,
  RECONNECT_CLOSE,
  STALE_MS,
  type LiveDeps,
  type SocketLike,
} from './live.svelte';
import { onWake } from './wake';

class FakeSocket implements SocketLike {
  onopen: ((event: unknown) => void) | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onclose: ((event: unknown) => void) | null = null;
  closed = false;
  close(): void {
    this.closed = true;
  }
}

function setup() {
  const sockets: FakeSocket[] = [];
  const timers: { fn: () => void; ms: number; id: number }[] = [];
  const page = { real: 1000, visible: true, show: () => {}, watching: false };
  let nextId = 1;
  const deps: LiveDeps = {
    createSocket: () => {
      const socket = new FakeSocket();
      sockets.push(socket);
      return socket;
    },
    loadHealth: () => Promise.resolve(health),
    loadSnapshot: () => Promise.resolve(makeSnapshot(0)),
    setTimer: (fn, ms) => {
      const id = nextId++;
      timers.push({ fn, ms, id });
      return id;
    },
    clearTimer: (id) => {
      const index = timers.findIndex((t) => t.id === id);
      if (index >= 0) timers.splice(index, 1);
    },
    random: () => 0.5,
    now: () => page.real,
    visible: () => page.visible,
    watchPage: (onShow) => {
      page.show = onShow;
      page.watching = true;
      return () => {
        page.watching = false;
      };
    },
  };
  const tick = () => {
    const clock = timers.find((t) => t.ms === 1000)!;
    timers.splice(timers.indexOf(clock), 1);
    clock.fn();
  };
  return { store: new LiveStore(deps), sockets, timers, page, tick };
}

const BASE = '2026-11-07T12:00:00Z';

const message = (offsetMs = 0) => ({
  data: JSON.stringify({
    type: 'snapshot',
    data: { ...makeSnapshot(0), at: new Date(Date.parse(BASE) + offsetMs).toISOString() },
  }),
});

describe('LiveStore', () => {
  it('tracks connection state and applies messages', () => {
    const { store, sockets } = setup();
    store.start();
    expect(store.connected).toBe(false);
    sockets[0]!.onopen?.({});
    expect(store.connected).toBe(true);
    sockets[0]!.onmessage?.({ data: JSON.stringify({ type: 'snapshot', data: makeSnapshot(0) }) });
    expect(store.snapshot?.heishamon.alive).toBe(true);
    sockets[0]!.onmessage?.({
      data: JSON.stringify({ type: 'health', data: { ...health, ready: false } }),
    });
    expect(store.health?.ready).toBe(false);
    store.stop();
  });

  it('reconnects with growing backoff and resets after open', () => {
    const { store, sockets, timers } = setup();
    store.start();
    sockets[0]!.onclose?.({});
    const retry1 = timers.find((t) => t.ms !== 1000)!;
    expect(retry1.ms).toBe(750);
    timers.splice(timers.indexOf(retry1), 1);
    retry1.fn();
    expect(sockets).toHaveLength(2);
    sockets[1]!.onclose?.({});
    expect(timers.find((t) => t.ms !== 1000)!.ms).toBe(1500);
    store.stop();
  });

  it('reconnects at once after the lifetime close without showing an outage', () => {
    const { store, sockets, timers } = setup();
    store.start();
    sockets[0]!.onopen?.({});
    store.attempt = 3;
    sockets[0]!.onclose?.({ code: RECONNECT_CLOSE });
    expect(store.lost).toBe(false);
    expect(store.connected).toBe(false);
    expect(store.attempt).toBe(0);
    const retry = timers.find((t) => t.ms !== 1000)!;
    expect(retry.ms).toBeLessThanOrEqual(1000);
    retry.fn();
    expect(sockets).toHaveLength(2);
    sockets[1]!.onopen?.({});
    expect(store.connected).toBe(true);
    store.stop();
  });

  it('still reports an outage for another close code or none', () => {
    const { store, sockets } = setup();
    store.start();
    sockets[0]!.onclose?.({ code: 1006 });
    expect(store.lost).toBe(true);
    store.stop();
    const again = setup();
    again.store.start();
    again.sockets[0]!.onclose?.(undefined);
    expect(again.store.lost).toBe(true);
    again.store.stop();
  });

  it('reports a lost stream only after a connection ended, not while the first one opens', () => {
    const { store, sockets, timers } = setup();
    store.start();
    expect(store.connected).toBe(false);
    expect(store.lost).toBe(false);
    sockets[0]!.onopen?.({});
    expect(store.lost).toBe(false);
    sockets[0]!.onclose?.({});
    expect(store.lost).toBe(true);
    timers.find((t) => t.ms !== 1000)!.fn();
    expect(store.lost).toBe(true);
    sockets[1]!.onopen?.({});
    expect(store.lost).toBe(false);
    store.stop();
  });

  it('does not reconnect after stop', () => {
    const { store, sockets } = setup();
    const spy = vi.fn();
    store.start();
    const first = sockets[0]!;
    first.onclose = spy;
    store.stop();
    expect(first.closed).toBe(true);
    expect(sockets).toHaveLength(1);
  });

  it('derives the service clock of a simulation from the snapshot time and the observed rate', () => {
    let real = 10_000;
    const store = new LiveStore({
      createSocket: () => new FakeSocket(),
      loadHealth: () => Promise.resolve(health),
      loadSnapshot: () => Promise.resolve(makeSnapshot(0)),
      setTimer: () => 1,
      clearTimer: () => {},
      random: () => 0.5,
      now: () => real,
      visible: () => true,
      watchPage: () => () => {},
    });
    store.simulation = true;
    expect(store.serviceNow()).toBe(10_000);
    const base = Date.parse('2026-11-07T12:00:00Z');
    const at = (offsetMs: number) => ({
      ...makeSnapshot(0),
      at: new Date(base + offsetMs).toISOString(),
    });
    store.applySnapshot(at(0));
    real += 10_000;
    store.applySnapshot(at(600_000));
    real += 10_000;
    store.applySnapshot(at(1_200_000));
    real += 1_000;
    expect(store.serviceNow()).toBe(base + 1_200_000 + 60_000);
  });

  it('keeps real time when the snapshot time jumps once, as after a tab slept', () => {
    let real = 10_000;
    const store = new LiveStore({
      createSocket: () => new FakeSocket(),
      loadHealth: () => Promise.resolve(health),
      loadSnapshot: () => Promise.resolve(makeSnapshot(0)),
      setTimer: () => 1,
      clearTimer: () => {},
      random: () => 0.5,
      now: () => real,
      visible: () => true,
      watchPage: () => () => {},
    });
    const base = Date.parse('2026-11-07T12:00:00Z');
    const day = 24 * 3_600_000;
    const at = (offsetMs: number) => ({
      ...makeSnapshot(0),
      at: new Date(base + offsetMs).toISOString(),
    });
    store.applySnapshot(at(0));
    real += 5_000;
    store.applySnapshot(at(day));
    real += 1_000;
    expect(store.serviceNow()).toBe(base + day + 1_000);
    real += 4_000;
    store.applySnapshot(at(day + 5_000));
    real += 60_000;
    expect(store.serviceNow()).toBe(base + day + 65_000);
  });

  it('keeps a real installation in real time when a throttled tab receives its messages late', () => {
    const { store, page } = setup();
    const base = Date.parse(BASE);
    const at = (offsetMs: number) => ({
      ...makeSnapshot(0),
      at: new Date(base + offsetMs).toISOString(),
    });
    store.applySnapshot(at(0));
    page.real += 20_000;
    store.applySnapshot(at(10_000));
    page.real += 40_000;
    store.applySnapshot(at(30_000));
    page.real += 80_000;
    store.applySnapshot(at(70_000));
    page.real += 2 * 24 * 3_600_000;
    expect(store.serviceNow()).toBe(base + 70_000 + 2 * 24 * 3_600_000);
  });

  it('keeps an open stream that still hears the service', () => {
    const { store, sockets, page, tick } = setup();
    store.start();
    sockets[0]!.onopen?.({});
    for (let i = 0; i < 30; i += 1) {
      page.real += 5_000;
      sockets[0]!.onmessage?.(message(i * 5_000));
      tick();
    }
    expect(sockets).toHaveLength(1);
    expect(sockets[0]!.closed).toBe(false);
    store.stop();
  });

  it('reconnects at once and wakes the pollers when a visible stream went quiet', () => {
    const { store, sockets, page, tick } = setup();
    const woken = vi.fn();
    const unwake = onWake(woken);
    store.start();
    sockets[0]!.onopen?.({});
    sockets[0]!.onmessage?.(message());
    page.real += STALE_MS - 1;
    tick();
    expect(sockets).toHaveLength(1);
    page.real += 2 * 24 * 3_600_000;
    tick();
    expect(sockets[0]!.closed).toBe(true);
    expect(sockets[0]!.onclose).toBeNull();
    expect(sockets).toHaveLength(2);
    expect(woken).toHaveBeenCalledTimes(1);
    expect(store.lost).toBe(false);
    unwake();
    store.stop();
  });

  it('leaves a hidden tab alone and catches up as soon as it is shown', () => {
    const { store, sockets, page, tick } = setup();
    store.start();
    sockets[0]!.onopen?.({});
    page.visible = false;
    page.real += 3 * 24 * 3_600_000;
    tick();
    expect(sockets).toHaveLength(1);
    page.visible = true;
    page.show();
    expect(sockets).toHaveLength(2);
    expect(store.now).toBe(page.real);
    store.stop();
    expect(page.watching).toBe(false);
  });

  it('retries a waiting reconnect at once when the page is shown', () => {
    const { store, sockets, timers, page } = setup();
    const woken = vi.fn();
    const unwake = onWake(woken);
    store.start();
    sockets[0]!.onclose?.({});
    expect(timers.some((t) => t.ms !== 1000)).toBe(true);
    page.show();
    expect(sockets).toHaveLength(2);
    expect(timers.some((t) => t.ms !== 1000)).toBe(false);
    expect(woken).toHaveBeenCalledTimes(1);
    page.show();
    expect(sockets).toHaveLength(2);
    unwake();
    store.stop();
  });
});
