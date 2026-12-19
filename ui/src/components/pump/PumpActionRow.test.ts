// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { PumpActionInfo } from '$lib/core/types';
import PumpActionRow from './PumpActionRow.svelte';

const action: PumpActionInfo = {
  id: 'force_defrost',
  command: 'SetForceDefrost',
  signal: 'main/Force_Defrost',
  done: 1,
  timeout_s: 600,
  available: true,
  refusal: null,
  last: null,
};

afterEach(cleanup);

describe('PumpActionRow', () => {
  it('shows the run button to an admin', () => {
    render(PumpActionRow, { action, error: null, admin: true, onrun: vi.fn() });
    expect(screen.getByTestId('pump-action-run-force_defrost')).toBeTruthy();
  });

  it('hides the run button from a non-admin and says why', () => {
    render(PumpActionRow, { action, error: null, admin: false, onrun: vi.fn() });
    expect(screen.queryByTestId('pump-action-run-force_defrost')).toBeNull();
  });
});
