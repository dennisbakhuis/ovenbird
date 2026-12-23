// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createKey,
  initialKeys,
  listKeys,
  makeAccess,
  revokeKey,
  type MockKey,
} from '$mock/access';
import CopyButton from './CopyButton.svelte';
import { role } from '$lib/core/role.svelte';
import KeysCard from './KeysCard.svelte';
import McpTab from './McpTab.svelte';

const NOW = Date.parse('2026-12-23T10:00:00Z');

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

let keys: MockKey[] = [];
const copied: string[] = [];
const secretsSeen: string[] = [];

beforeEach(() => {
  keys = initialKeys({}, NOW);
  copied.length = 0;
  secretsSeen.length = 0;
  role.role = null;
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: {
      writeText: async (text: string) => {
        copied.push(text);
      },
    },
  });
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      if (path.endsWith('auth/keys') && method === 'GET') return json(listKeys(keys, {}));
      if (path.endsWith('auth/keys') && method === 'POST') {
        const result = createKey(keys, body, NOW);
        const secret = (result.body as { secret?: string }).secret;
        if (secret) secretsSeen.push(secret);
        return json(result.body, result.status);
      }
      if (method === 'DELETE') {
        const result = revokeKey(keys, path.split('/').pop() ?? '', NOW);
        return json(result.body, result.status);
      }
      return json({ detail: 'not found' }, 404);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('KeysCard', () => {
  it('lists the keys, the revoked ones dimmed, and the environment tokens', async () => {
    keys = initialKeys({ keys: 'revoked' }, NOW);
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-table');
    const rows = screen.getAllByRole('row').slice(1);
    expect(rows).toHaveLength(3);
    const revoked = rows.find((row) => row.getAttribute('data-state') === 'revoked');
    expect(revoked?.classList.contains('dim')).toBe(true);
    expect(revoked?.querySelector('[data-testid="key-revoke"]')).toBeNull();
    expect(screen.getByTestId('keys-env').textContent).toContain('OVENBIRD_OPERATE_TOKEN');
  });

  it('shows the secret once after creating, then forgets it', async () => {
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-table');
    await fireEvent.click(screen.getByTestId('key-new'));
    await fireEvent.input(screen.getByTestId('key-name'), { target: { value: 'Home script' } });
    await fireEvent.click(screen.getByTestId('key-submit'));
    const field = (await screen.findByTestId('secret-value')) as HTMLInputElement;
    expect(field.value).toBe(secretsSeen[0]);
    expect(field.value.startsWith('ovb_')).toBe(true);
    expect(screen.getByTestId('secret-warning')).toBeTruthy();
    await fireEvent.click(screen.getByTestId('secret-copy'));
    await waitFor(() => expect(copied).toEqual([secretsSeen[0]]));
    await fireEvent.click(screen.getByTestId('secret-stored'));
    expect(screen.queryByTestId('secret-value')).toBeNull();
    expect(document.body.textContent).not.toContain(secretsSeen[0]);
    expect(JSON.stringify({ ...localStorage })).not.toContain(secretsSeen[0]);
    await waitFor(() => expect(screen.getAllByRole('row')).toHaveLength(4));
  });

  it('sends a custom expiry typed into the days field', async () => {
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-table');
    await fireEvent.click(screen.getByTestId('key-new'));
    await fireEvent.input(screen.getByTestId('key-name'), { target: { value: 'Timed' } });
    await fireEvent.change(screen.getByTestId('key-expiry'), { target: { value: 'custom' } });
    await fireEvent.input(await screen.findByTestId('key-days'), { target: { value: '45' } });
    await fireEvent.click(screen.getByTestId('key-submit'));
    await screen.findByTestId('secret-value');
    const post = vi.mocked(globalThis.fetch).mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body)).expires_in_days).toBe(45);
  });

  it('explains a refusal in words', async () => {
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-table');
    await fireEvent.click(screen.getByTestId('key-new'));
    await fireEvent.input(screen.getByTestId('key-name'), { target: { value: 'grafana' } });
    await fireEvent.click(screen.getByTestId('key-submit'));
    const error = await screen.findByTestId('key-error');
    expect(error.textContent).toContain('exists already');
    expect(screen.queryByTestId('secret-value')).toBeNull();
  });

  it('revokes only after a confirmation', async () => {
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-table');
    await fireEvent.click(screen.getAllByTestId('key-revoke')[0]!);
    expect(screen.getByTestId('revoke-dialog').textContent).toContain('Grafana');
    await fireEvent.click(screen.getByTestId('revoke-cancel'));
    expect(keys.every((key) => key.state === 'active')).toBe(true);
    await fireEvent.click(screen.getAllByTestId('key-revoke')[0]!);
    await fireEvent.click(screen.getByTestId('revoke-confirm'));
    await waitFor(() => expect(keys.find((key) => key.name === 'Grafana')?.state).toBe('revoked'));
    await screen.findByTestId('keys-notice');
  });

  it('explains instead of listing for a role below admin', async () => {
    role.role = 'operate';
    const fetch = vi.mocked(globalThis.fetch);
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-forbidden');
    expect(screen.queryByTestId('key-new')).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it('handles a 403 from the service', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => json({ detail: 'this action needs the admin role' }, 403)),
    );
    render(KeysCard, { access: null });
    await screen.findByTestId('keys-forbidden');
  });
});

describe('McpTab', () => {
  it('makes an mcp key and fills the address and the key into the setup', async () => {
    render(McpTab);
    await fireEvent.click(screen.getByTestId('mcp-create'));
    await screen.findByTestId('secret-value');
    const secret = secretsSeen[0]!;
    expect(keys[0]).toMatchObject({ name: 'AI assistant', role: 'read', purpose: 'mcp' });
    const command = screen.getByTestId('mcp-claude-code-command').textContent ?? '';
    expect(command).toContain(`OVENBIRD_TOKEN=${secret}`);
    expect(command).toContain(`OVENBIRD_URL=${window.location.origin}`);
    expect(command).not.toContain('OVENBIRD_MCP_ACTIONS');
    const desktop = JSON.parse(screen.getByTestId('mcp-desktop-config').textContent ?? '');
    expect(desktop.mcpServers.ovenbird.env.OVENBIRD_TOKEN).toBe(secret);
    await fireEvent.click(screen.getByTestId('secret-stored'));
    expect(document.body.textContent).not.toContain(secret);
  });

  it('sends the chosen expiry with the mcp key', async () => {
    render(McpTab);
    await fireEvent.change(screen.getByTestId('mcp-expiry'), { target: { value: '90' } });
    await fireEvent.click(screen.getByTestId('mcp-create'));
    await screen.findByTestId('secret-value');
    expect(keys[0]!.expires_at).not.toBeNull();
    const days = (Date.parse(keys[0]!.expires_at!) - NOW) / 86_400_000;
    expect(Math.round(days)).toBe(90);
  });

  it('adds the actions flag and an operate key when actions are wanted', async () => {
    render(McpTab);
    await fireEvent.click(screen.getByTestId('mcp-mode-operate'));
    await fireEvent.click(screen.getByTestId('mcp-create'));
    await screen.findByTestId('secret-value');
    expect(keys[0]).toMatchObject({ role: 'operate', purpose: 'mcp' });
    expect(screen.getByTestId('mcp-claude-code-command').textContent).toContain(
      'OVENBIRD_MCP_ACTIONS=on',
    );
    const desktop = JSON.parse(screen.getByTestId('mcp-desktop-config').textContent ?? '');
    expect(desktop.mcpServers.ovenbird.env.OVENBIRD_MCP_ACTIONS).toBe('on');
  });

  it('lists the read and the action tools from the catalogue', () => {
    render(McpTab);
    expect(
      screen.getByTestId('mcp-tools-read').querySelector('[data-tool="get_status"]'),
    ).toBeTruthy();
    expect(screen.getByTestId('mcp-tools-action').children.length).toBeGreaterThan(0);
  });
});

describe('CopyButton', () => {
  function withoutClipboard(): void {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });
  }

  it('falls back to selecting a text area where the clipboard API is missing', async () => {
    withoutClipboard();
    let selected = '';
    Object.defineProperty(document, 'execCommand', {
      configurable: true,
      value: vi.fn((command: string) => {
        selected = (document.querySelector('textarea') as HTMLTextAreaElement).value;
        return command === 'copy';
      }),
    });
    render(CopyButton, { text: 'ovb_secret' });
    await fireEvent.click(screen.getByTestId('copy'));
    await waitFor(() => expect(screen.getByTestId('copy-state').textContent).toContain('opied'));
    expect(selected).toBe('ovb_secret');
    expect(document.querySelector('textarea')).toBeNull();
  });

  it('keeps the failure message when both ways fail', async () => {
    withoutClipboard();
    Object.defineProperty(document, 'execCommand', {
      configurable: true,
      value: vi.fn(() => false),
    });
    render(CopyButton, { text: 'ovb_secret' });
    await fireEvent.click(screen.getByTestId('copy'));
    await waitFor(() => expect(screen.getByTestId('copy-state').textContent).not.toBe(''));
    expect(screen.getByTestId('copy-state').textContent).not.toContain('opied');
  });
});

describe('access mock', () => {
  it('counts every key that is not revoked', () => {
    const list = initialKeys({ keys: 'expired' }, NOW);
    expect(listKeys(list, {}).active).toBe(3);
  });

  it('refuses a name with the word from in it', () => {
    const result = createKey(keys, { name: 'Laptop FROM home', role: 'read', purpose: 'api' }, NOW);
    expect(result.status).toBe(422);
    expect((result.body as { detail: { code: string } }).detail.code).toBe('name_invalid');
  });

  it('treats names that normalise to the same text as the same', () => {
    const result = createKey(keys, { name: 'ＧＲＡＦＡＮＡ', role: 'read', purpose: 'api' }, NOW);
    expect(result.status).toBe(409);
  });

  it('gives an admin the user name also with the login off', () => {
    expect(makeAccess({ auth: 'off' }).login.admin_username).toBe('admin');
    expect(makeAccess({ auth: 'off', role: 'read' }).login.admin_username).toBeNull();
  });
});
