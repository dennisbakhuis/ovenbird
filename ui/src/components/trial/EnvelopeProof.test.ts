// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { TrialCheck, TrialFormat } from '$lib/trial/trial';
import Checklist from './Checklist.svelte';
import EnvelopeProof from './EnvelopeProof.svelte';

const fmt: TrialFormat = {
  num: (value, digits = 1) => value.toFixed(digits),
  date: (iso) => `@${iso.slice(0, 16)}`,
  duration: (seconds) => `${Math.round(seconds)}s`,
  percent: (share) => `${Math.round(share * 100)}%`,
};

const entry = (at: string, from: number) => ({
  at,
  from_c: from,
  to_c: 33,
  outside_c: 3.1,
  low_c: 30.5,
  high_c: 38,
});

function proof(state: 'recorded' | 'proven' | 'declared', count = 2): TrialCheck {
  return {
    id: 'envelope_proof',
    phase: 'trial',
    status: state === 'proven' ? 'ok' : 'warn',
    message: 'service text',
    evidence: {
      state,
      count,
      first: count > 0 ? entry('2026-11-14T02:00:00Z', 46) : null,
      last: count > 0 ? entry('2026-11-15T03:00:00Z', 45) : null,
      confirmed: state === 'proven' ? { by: 'admin', at: '2026-11-16T10:00:00Z', count: 2 } : null,
    },
  };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('EnvelopeProof', () => {
  it('shows the recorded corrections with their values and asks an admin to confirm', () => {
    render(EnvelopeProof, {
      check: proof('recorded'),
      fmt,
      admin: null,
      onadmin: () => undefined,
      onchanged: () => undefined,
    });
    expect(screen.getByTestId('envelope-proof').dataset['state']).toBe('recorded');
    expect(screen.getByTestId('envelope-proof-lead').textContent).toContain('MQTT');
    expect(screen.getByTestId('envelope-proof-count').textContent).toContain('2');
    expect(screen.getByTestId('envelope-proof-first').textContent).toContain(
      '@2026-11-14T02:00: 46.0 °C to 33.0 °C at 3.1 °C outside',
    );
    expect(screen.getByTestId('envelope-proof-last').textContent).toContain('45.0 °C');
    expect(screen.queryByTestId('envelope-proof-confirmed')).toBeNull();
    expect(screen.getByTestId('envelope-proof-confirm')).not.toHaveProperty('disabled', true);
  });

  it('confirms through the API with the request header and reloads', async () => {
    const fetch = vi.fn(async () => json({ envelope_rule: { state: 'proven' } }));
    vi.stubGlobal('fetch', fetch);
    const onadmin = vi.fn();
    const onchanged = vi.fn();
    render(EnvelopeProof, { check: proof('recorded'), fmt, admin: null, onadmin, onchanged });
    await fireEvent.click(screen.getByTestId('envelope-proof-confirm'));
    await waitFor(() => expect(onchanged).toHaveBeenCalled());
    expect(onadmin).toHaveBeenCalledWith(true);
    const [path, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(path).toBe('api/v1/trial/envelope-proof');
    expect(init.method).toBe('POST');
    expect(new Headers(init.headers).get('X-Ovenbird-Request')).toBe('1');
    expect(JSON.parse(String(init.body))).toEqual({ action: 'confirm' });
  });

  it('clears only after asking, and learns a refused role', async () => {
    const fetch = vi.fn(async () => json({ detail: 'this action needs the admin role' }, 403));
    vi.stubGlobal('fetch', fetch);
    const onadmin = vi.fn();
    render(EnvelopeProof, {
      check: proof('proven'),
      fmt,
      admin: null,
      onadmin,
      onchanged: () => undefined,
    });
    expect(screen.queryByTestId('envelope-proof-confirm')).toBeNull();
    expect(screen.getByTestId('envelope-proof-confirmed').textContent).toContain(
      'Confirmed by admin, @2026-11-16T10:00',
    );
    await fireEvent.click(screen.getByTestId('envelope-proof-clear'));
    expect(fetch).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByTestId('envelope-proof-clear-yes'));
    await waitFor(() => expect(screen.getByTestId('envelope-proof-error')).toBeTruthy());
    expect(onadmin).toHaveBeenCalledWith(false);
    const [, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ action: 'clear' });
  });

  it('disables the actions for a known non-admin', () => {
    render(EnvelopeProof, {
      check: proof('recorded'),
      fmt,
      admin: false,
      onadmin: () => undefined,
      onchanged: () => undefined,
    });
    expect(screen.getByTestId('envelope-proof-admin-only')).toBeTruthy();
    expect((screen.getByTestId('envelope-proof-confirm') as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByTestId('envelope-proof-clear') as HTMLButtonElement).disabled).toBe(true);
  });
});

describe('Checklist with the envelope proof', () => {
  const status = (check: TrialCheck) => ({
    at: '2026-11-18T19:00:00Z',
    mode: 'auto' as const,
    configured_mode: 'auto' as const,
    ready: true,
    ready_for_cutover: false,
    not_ready: [],
    counts: { ok: 0, warn: 1, fail: 0 },
    groups: {
      go_live: { ready: true, counts: { ok: 0, warn: 0, fail: 0 }, ids: [] },
      trial: { ready: false, counts: { ok: 0, warn: 1, fail: 0 }, ids: ['envelope_proof'] },
    },
    checklist: [check],
    summary: null,
  });

  it('renders a recorded proof as to check, with the review panel', () => {
    render(Checklist, { status: status(proof('recorded')), fmt });
    const row = document.querySelector('[data-check="envelope_proof"]') as HTMLElement;
    expect(row.dataset['status']).toBe('warn');
    expect(row.textContent).toContain('2 corrections recorded: an admin must review and confirm');
    expect(row.querySelector('[data-testid="envelope-proof"]')).not.toBeNull();
  });

  it('renders a confirmed proof as done, with who confirmed it', () => {
    render(Checklist, { status: status(proof('proven')), fmt });
    const row = document.querySelector('[data-check="envelope_proof"]') as HTMLElement;
    expect(row.dataset['status']).toBe('ok');
    expect(row.textContent).toContain('confirmed by an admin');
    expect(row.textContent).toContain('confirmed by admin, @2026-11-16T10:00');
  });

  it('shows no review panel before anything was recorded', () => {
    render(Checklist, { status: status(proof('declared', 0)), fmt });
    expect(screen.queryByTestId('envelope-proof')).toBeNull();
  });
});
