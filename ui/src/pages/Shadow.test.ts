// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { makeDivergence } from '$mock/shadow';
import type { LiveStore } from '$lib/core/live.svelte';
import type { ControlStore } from '$lib/core/control.svelte';

const NOW = Date.parse('2026-11-15T12:00:00Z');

const mocks = vi.hoisted(() => ({ fetchDivergence: vi.fn() }));

vi.mock('$lib/shadow/shadow', async (importActual) => ({
  ...(await importActual<typeof import('$lib/shadow/shadow')>()),
  fetchDivergence: mocks.fetchDivergence,
}));

import Shadow from './Shadow.svelte';

const live = { clock: NOW, decisionSeq: 0 } as unknown as LiveStore;
const ctl = {} as unknown as ControlStore;

vi.stubGlobal(
  'ResizeObserver',
  class {
    observe() {}
    unobserve() {}
    disconnect() {}
  },
);

afterEach(() => {
  cleanup();
  mocks.fetchDivergence.mockReset();
});

describe('Shadow fetching', () => {
  it('requests once per span change and not once per reply', async () => {
    mocks.fetchDivergence.mockImplementation(({ from, to }: { from: Date; to: Date }) =>
      Promise.resolve(makeDivergence(from.getTime(), to.getTime(), 60, 1, NOW, {})),
    );
    render(Shadow, { live, ctl });
    await waitFor(() => expect(mocks.fetchDivergence).toHaveBeenCalledTimes(1));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(mocks.fetchDivergence).toHaveBeenCalledTimes(1);

    await fireEvent.click(screen.getByTestId('shadow-range-7d'));
    await waitFor(() => expect(mocks.fetchDivergence).toHaveBeenCalledTimes(2));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(mocks.fetchDivergence).toHaveBeenCalledTimes(2);
  });
});
