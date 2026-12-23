// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Signal } from '$lib/core/types';

const mocks = vi.hoisted(() => ({ fetchHistory: vi.fn() }));

vi.mock('$lib/core/api', async (importActual) => ({
  ...(await importActual<typeof import('$lib/core/api')>()),
  fetchHistory: mocks.fetchHistory,
}));

import SignalRow from './SignalRow.svelte';

const signal = { value: 21.5, unit: '°C', age: 1 } as unknown as Signal;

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
  mocks.fetchHistory.mockReset();
});

describe('SignalRow history', () => {
  it('loads the last hour once when opened', async () => {
    mocks.fetchHistory.mockResolvedValue({
      series: {
        'main/x': {
          points: [
            ['2026-11-15T11:00:00Z', 20],
            ['2026-11-15T11:01:00Z', 21],
          ],
        },
      },
    });
    render(SignalRow, {
      id: 'main/x',
      signal,
      all: {},
      receivedAt: 0,
      now: 0,
      open: true,
    });
    await waitFor(() => expect(mocks.fetchHistory).toHaveBeenCalledTimes(1));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(mocks.fetchHistory).toHaveBeenCalledTimes(1);
  });
});
