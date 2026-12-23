import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import type { Scenario } from './scenario.ts';

const HOUR = 3_600_000;
const DAY = 24 * HOUR;
const MAX_ACTIVE = 32;
const OPENAPI_FILE = new URL('../../docs/openapi.json', import.meta.url);

export interface MockKey {
  id: string;
  name: string;
  role: 'read' | 'operate';
  purpose: 'api' | 'mcp';
  prefix: string;
  state: 'active' | 'expired' | 'revoked';
  created_at: string;
  created_by: string;
  expires_at: string | null;
  last_used_at: string | null;
  last_used_from: string | null;
  revoked_at: string | null;
  revoked_by: string | null;
}

export interface MockResult {
  status: number;
  body: unknown;
}

const RESERVED_IN_NAME = ' from ';

const nameKey = (name: string) => name.normalize('NFKC').toLocaleLowerCase();

const iso = (ms: number) => new Date(ms).toISOString();

function key(
  now: number,
  id: string,
  name: string,
  over: Partial<MockKey>,
  ageDays: number,
): MockKey {
  return {
    id,
    name,
    role: 'read',
    purpose: 'api',
    prefix: `ovb_${id.slice(0, 4)}`,
    state: 'active',
    created_at: iso(now - ageDays * DAY),
    created_by: 'admin from 192.168.1.20',
    expires_at: null,
    last_used_at: null,
    last_used_from: null,
    revoked_at: null,
    revoked_by: null,
    ...over,
  };
}

/**
 * The keys a scenario starts with: `several` (the default), `none`, `expired` or `revoked`.
 */
export function initialKeys(scenario: Scenario, now: number): MockKey[] {
  if (scenario.keys === 'none') return [];
  const active = [
    key(
      now,
      'Xb3kq0Jm',
      'Grafana',
      { last_used_at: iso(now - 5 * 60_000), last_used_from: '192.168.1.31' },
      12,
    ),
    key(
      now,
      'Q2xaT9mV',
      'Laptop assistant',
      {
        role: 'operate',
        purpose: 'mcp',
        expires_at: iso(now + 60 * DAY),
        last_used_at: iso(now - 2 * HOUR),
        last_used_from: '192.168.1.40',
      },
      3,
    ),
  ];
  if (scenario.keys === 'expired')
    return [
      key(now, 'Zr7pL1wE', 'Old script', { state: 'expired', expires_at: iso(now - 2 * DAY) }, 40),
      ...active,
    ];
  if (scenario.keys === 'revoked')
    return [
      key(
        now,
        'Kd4nB8sA',
        'Retired dashboard',
        { state: 'revoked', revoked_at: iso(now - DAY), revoked_by: 'admin from 192.168.1.20' },
        30,
      ),
      ...active,
    ];
  return active;
}

function refuse(status: number, code: string, message: string): MockResult {
  return { status, body: { detail: { code, message } } };
}

/**
 * `POST auth/keys` as the service validates it; the secret is in this answer only.
 */
export function createKey(keys: MockKey[], body: Record<string, unknown>, now: number): MockResult {
  const known = ['name', 'role', 'purpose', 'expires_in_days'];
  if (Object.keys(body).some((field) => !known.includes(field)))
    return refuse(422, 'unknown_field', 'unknown field');
  const name = body['name'];
  if (
    typeof name !== 'string' ||
    name.length < 1 ||
    name.length > 64 ||
    name !== name.trim() ||
    name.toLowerCase().includes(RESERVED_IN_NAME)
  )
    return refuse(422, 'name_invalid', 'name must be 1 to 64 characters without " from "');
  if (body['role'] !== 'read' && body['role'] !== 'operate')
    return refuse(422, 'role_invalid', 'role must be read or operate');
  if (body['purpose'] !== 'api' && body['purpose'] !== 'mcp')
    return refuse(422, 'purpose_invalid', 'purpose must be api or mcp');
  const days = body['expires_in_days'] ?? null;
  if (days !== null && (!Number.isInteger(days) || (days as number) < 1 || (days as number) > 3650))
    return refuse(422, 'expiry_invalid', 'expires_in_days must be 1 to 3650');
  const live = keys.filter((entry) => entry.state !== 'revoked');
  if (live.some((entry) => nameKey(entry.name) === nameKey(name)))
    return refuse(409, 'name_taken', 'a key with this name exists');
  if (live.length >= MAX_ACTIVE) return refuse(409, 'key_limit', 'too many keys');
  const secret = `ovb_${randomBytes(32).toString('base64url')}`;
  const entry: MockKey = {
    id: randomBytes(12).toString('base64url'),
    name,
    role: body['role'],
    purpose: body['purpose'],
    prefix: secret.slice(0, 8),
    state: 'active',
    created_at: iso(now),
    created_by: 'admin from 127.0.0.1',
    expires_at: days === null ? null : iso(now + (days as number) * DAY),
    last_used_at: null,
    last_used_from: null,
    revoked_at: null,
    revoked_by: null,
  };
  keys.unshift(entry);
  return { status: 201, body: { key: entry, secret } };
}

/**
 * `DELETE auth/keys/{id}`.
 */
export function revokeKey(keys: MockKey[], id: string, now: number): MockResult {
  const entry = keys.find((candidate) => candidate.id === id);
  if (!entry) return refuse(404, 'not_found', 'no such key');
  if (entry.state === 'revoked') return refuse(409, 'revoked', 'already revoked');
  entry.state = 'revoked';
  entry.revoked_at = iso(now);
  entry.revoked_by = 'admin from 127.0.0.1';
  return { status: 200, body: { key: entry } };
}

/**
 * `GET auth/keys`.
 */
export function listKeys(keys: MockKey[], scenario: Scenario) {
  return {
    keys,
    environment: envTokens(scenario),
    active: keys.filter((entry) => entry.state !== 'revoked').length,
    max_active: MAX_ACTIVE,
  };
}

function envTokens(scenario: Scenario) {
  const read = scenario.tokens === 'set';
  const operate = scenario.tokens !== 'unset';
  return [
    { source: 'environment', role: 'read', variable: 'OVENBIRD_READ_TOKEN', set: read },
    { source: 'environment', role: 'operate', variable: 'OVENBIRD_OPERATE_TOKEN', set: operate },
  ];
}

/**
 * `GET system/access`.
 */
export function makeAccess(scenario: Scenario) {
  const off = scenario.auth === 'off';
  const role = scenario.role === 'viewer' ? 'read' : (scenario.role ?? 'admin');
  const admin = role === 'admin';
  return {
    login: {
      auth: off ? 'off' : 'on',
      admin_configured: true,
      admin_password: off ? 'unset' : 'set',
      admin_username: admin ? 'admin' : null,
      ingress: false,
      trusted_proxies: off ? [] : ['192.168.1.2'],
      env: {
        auth: 'OVENBIRD_AUTH',
        admin_username: 'OVENBIRD_ADMIN_USERNAME',
        admin_password: 'OVENBIRD_ADMIN_PASSWORD',
        trusted_proxies: 'OVENBIRD_TRUSTED_PROXIES',
        ingress: 'OVENBIRD_INGRESS',
      },
    },
    env_tokens: {
      operate: scenario.tokens === 'unset' ? 'unset' : 'set',
      read: scenario.tokens === 'set' ? 'set' : 'unset',
      env: { operate: 'OVENBIRD_OPERATE_TOKEN', read: 'OVENBIRD_READ_TOKEN' },
    },
    gates: {
      control_mode: 'auto',
      effective_mode: scenario.mode === 'paused' || scenario.mode === 'shadow' ? 'shadow' : 'auto',
      allow_commands: true,
      command_brokers: ['mosquitto.lan'],
      broker_listed: true,
      simulation: scenario.simulation === 'on',
      publishing: scenario.mode === undefined,
      refusals: scenario.mode === undefined ? [] : ['control is paused'],
      env: {
        control_mode: 'OVENBIRD_CONTROL_MODE',
        allow_commands: 'OVENBIRD_ALLOW_COMMANDS',
        command_brokers: 'OVENBIRD_COMMAND_BROKERS',
        simulation: 'OVENBIRD_SIMULATION',
      },
    },
    api: {
      version: 1,
      base_path: 'api/v1/',
      openapi_path: 'api/v1/openapi.json',
      websocket_path: 'api/v1/ws',
      ticket_path: 'api/v1/live/ticket',
    },
    caller: { role, via: off ? 'open' : admin ? 'basic' : 'token' },
  };
}

/**
 * The committed OpenAPI document, as `GET openapi.json` serves it.
 */
export function openApiText(): string {
  return readFileSync(OPENAPI_FILE, 'utf8');
}
