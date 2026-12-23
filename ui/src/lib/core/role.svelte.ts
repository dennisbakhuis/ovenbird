import { fetchAuthMe, type AuthMe } from './api';
import { onWake } from './wake';

export type RoleName = AuthMe['role'];
export type RoleVia = AuthMe['via'];

const RANK: Record<RoleName, number> = { read: 0, operate: 1, admin: 2 };

/**
 * The caller's role as the service reports it (`GET auth/me`), loaded at start, again after a
 * refusal and when the page wakes. `null` until it is known, and for an older service without the
 * endpoint: callers then fall back to learning the role from a 401 or 403.
 */
export class RoleStore {
  role = $state<RoleName | null>(null);
  via = $state<RoleVia | null>(null);
  adminConfigured = $state<boolean | null>(null);
  /** True only when the service says authentication is switched off. */
  authOff = $state<boolean>(false);
  loaded = $state(false);

  #inFlight: Promise<void> | null = null;
  #stopWake: (() => void) | null = null;

  /** Whether the caller is an admin; `null` while the role is unknown. */
  get admin(): boolean | null {
    return this.role === null ? null : this.role === 'admin';
  }

  /** Whether the caller may operate (operate or admin); `null` while the role is unknown. */
  get operate(): boolean | null {
    return this.role === null ? null : RANK[this.role] >= RANK.operate;
  }

  /**
   * Load the role and keep it fresh when the page wakes.
   */
  start(): Promise<void> {
    this.#stopWake ??= onWake(() => void this.refresh());
    return this.refresh();
  }

  stop(): void {
    this.#stopWake?.();
    this.#stopWake = null;
  }

  /**
   * Ask the service again; concurrent calls share one request. A failure keeps what is known
   * (nothing for an older service without the endpoint).
   */
  refresh(): Promise<void> {
    this.#inFlight ??= this.#load().finally(() => {
      this.#inFlight = null;
    });
    return this.#inFlight;
  }

  async #load(): Promise<void> {
    try {
      const me = await fetchAuthMe();
      this.role = me.role;
      this.via = me.via;
      this.adminConfigured = me.admin_configured;
      this.authOff = me.auth === 'off';
    } catch {
      // Unknown stays unknown; a transient failure keeps the last answer.
    } finally {
      this.loaded = true;
    }
  }
}

export const role = new RoleStore();
