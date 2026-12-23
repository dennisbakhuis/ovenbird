import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('./api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./api')>()),
  fetchAuthMe: vi.fn(),
  fetchDecisionsLatest: vi.fn(),
  fetchConfig: vi.fn(),
}));

import { ApiError, fetchAuthMe } from './api';
import { ControlStore } from './control.svelte';
import { RoleStore, role } from './role.svelte';
import { signalWake } from './wake';

const me = vi.mocked(fetchAuthMe);

function answer(roleName: 'read' | 'operate' | 'admin'): void {
  me.mockResolvedValue({ role: roleName, via: 'token', admin_configured: true, auth: 'on' });
}

beforeEach(() => {
  me.mockReset();
  role.role = null;
  role.via = null;
  role.loaded = false;
  role.authOff = false;
});

afterEach(() => role.stop());

describe('RoleStore', () => {
  it('is unknown until the service answered', () => {
    const store = new RoleStore();
    expect(store.admin).toBeNull();
    expect(store.operate).toBeNull();
    expect(store.loaded).toBe(false);
  });

  it.each([
    ['read', false, false],
    ['operate', false, true],
    ['admin', true, true],
  ] as const)('maps %s to admin %s and operate %s', async (name, admin, operate) => {
    answer(name);
    const store = new RoleStore();
    await store.refresh();
    expect(store.role).toBe(name);
    expect(store.admin).toBe(admin);
    expect(store.operate).toBe(operate);
    expect(store.via).toBe('token');
    expect(store.adminConfigured).toBe(true);
  });

  it('stays unknown for an older service and keeps the last answer on a failure', async () => {
    me.mockRejectedValueOnce(new ApiError('api/v1/auth/me', 404));
    const store = new RoleStore();
    await store.refresh();
    expect(store.admin).toBeNull();
    expect(store.loaded).toBe(true);
    answer('operate');
    await store.refresh();
    me.mockRejectedValueOnce(new Error('offline'));
    await store.refresh();
    expect(store.role).toBe('operate');
  });

  it('knows when authentication is off, and treats a missing field as on', async () => {
    me.mockResolvedValueOnce({ role: 'admin', via: 'open', admin_configured: false, auth: 'off' });
    const store = new RoleStore();
    expect(store.authOff).toBe(false);
    await store.refresh();
    expect(store.authOff).toBe(true);
    expect(store.via).toBe('open');
    answer('admin');
    await store.refresh();
    expect(store.authOff).toBe(false);
  });

  it('shares one request between concurrent refreshes', async () => {
    answer('admin');
    const store = new RoleStore();
    await Promise.all([store.refresh(), store.refresh()]);
    expect(me).toHaveBeenCalledTimes(1);
  });

  it('asks again when the page wakes', async () => {
    answer('read');
    const store = new RoleStore();
    await store.start();
    answer('admin');
    signalWake();
    await vi.waitFor(() => expect(store.role).toBe('admin'));
    store.stop();
  });
});

describe('ControlStore.admin', () => {
  it('follows the reported role over what a refusal taught', async () => {
    answer('read');
    const ctl = new ControlStore();
    expect(ctl.admin).toBeNull();
    await role.refresh();
    expect(ctl.admin).toBe(false);
    ctl.admin = true;
    expect(ctl.admin).toBe(false);
  });

  it('learns from a refusal while the role is unknown', () => {
    const ctl = new ControlStore();
    ctl.admin = false;
    expect(ctl.admin).toBe(false);
    ctl.admin = true;
    expect(ctl.admin).toBe(true);
  });

  it('asks the service again after a refusal', async () => {
    answer('admin');
    const ctl = new ControlStore();
    ctl.admin = false;
    await vi.waitFor(() => expect(me).toHaveBeenCalled());
    await vi.waitFor(() => expect(ctl.admin).toBe(true));
  });
});
