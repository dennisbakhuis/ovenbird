// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { makeInsightDaily } from '$mock/insight';
import { makePeriods } from '$mock/periods';
import PeriodsPanel from './PeriodsPanel.svelte';
import InsightCharts from './InsightCharts.svelte';
import EnergyTab from './EnergyTab.svelte';

beforeAll(() => {
  globalThis.ResizeObserver ??= class {
    observe(): void {}
    unobserve(): void {}
    disconnect(): void {}
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const NOW = Date.parse('2026-11-15T14:00:00');

function serve(status = 200) {
  const fetchMock = vi.fn(async (input: unknown) => {
    if (String(input).includes('insight/periods')) {
      const by = new URL(String(input), 'http://x/').searchParams.get('by') ?? 'month';
      return status === 200
        ? new Response(JSON.stringify(makePeriods(by as 'month', NOW, true)))
        : new Response('{}', { status });
    }
    const days = Number(new URL(String(input), 'http://x/').searchParams.get('days') ?? 7);
    return status === 200
      ? new Response(JSON.stringify(makeInsightDaily(days, NOW)))
      : new Response('{}', { status });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('InsightCharts', () => {
  it('shows 7 days, switches to 30, marks today and the gaps', async () => {
    serve();
    render(InsightCharts);
    const blocks = await screen.findByTestId('insight-blocks');
    expect(blocks.getAttribute('data-days')).toBe('7');
    expect(screen.getByTestId('insight-electric').querySelectorAll('[data-bar]')).toHaveLength(7);
    await fireEvent.click(screen.getByTestId('insight-span-30'));
    expect(screen.getByTestId('insight-blocks').getAttribute('data-days')).toBe('30');
    const electric = screen.getByTestId('insight-electric');
    expect(electric.querySelectorAll('[data-bar]').length).toBe(29);
    expect(electric.querySelectorAll('line.missing')).toHaveLength(1);
    expect(electric.querySelector('svg')?.getAttribute('aria-label')).toContain('Electricity');
    expect(screen.getByTestId('insight-note').textContent).toContain('coverage: 1');
  });

  it('renders nothing on a 404', async () => {
    const fetchMock = serve(404);
    const { container } = render(InsightCharts);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId('insight-card')).toBeNull();
    expect(container.textContent?.trim()).toBe('');
  });

  it('says so when the load fails', async () => {
    serve(500);
    render(InsightCharts);
    expect(await screen.findByTestId('insight-failed')).toBeTruthy();
  });
});

describe('EnergyTab', () => {
  it('shows the week figures, the hot-water split and the charts, and switches the range', async () => {
    serve();
    render(EnergyTab);
    const figures = await screen.findByTestId('energy-figures');
    expect(figures.getAttribute('data-range')).toBe('week');
    expect(figures.getAttribute('data-days')).toBe('7');
    expect(screen.getByTestId('energy-electric').textContent).toMatch(/\d/);
    expect(screen.getByTestId('week-house-link').getAttribute('href')).toBe('#/insights/house');
    await fireEvent.click(screen.getByTestId('energy-range-today'));
    expect(screen.getByTestId('energy-figures').getAttribute('data-days')).toBe('1');
    await fireEvent.click(screen.getByTestId('energy-range-month'));
    expect(screen.getByTestId('energy-figures').getAttribute('data-days')).toBe('30');
    expect(screen.getByTestId('insight-blocks').getAttribute('data-days')).toBe('30');
  });

  it('keeps starts, run time and defrosts in a folded card', async () => {
    serve();
    render(EnergyTab);
    await screen.findByTestId('energy-figures');
    expect(screen.queryByTestId('wear-starts')).toBeNull();
    await fireEvent.click(screen.getByTestId('energy-wear').querySelector('summary') as Element);
    expect(await screen.findByTestId('wear-starts')).toBeTruthy();
    expect(screen.getByTestId('insight-wear-blocks')).toBeTruthy();
  });

  it('says nothing on a 404 and reports it as missing', async () => {
    const fetchMock = serve(404);
    render(EnergyTab);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId('energy-summary')).toBeNull();
  });
});

describe('PeriodsPanel', () => {
  it('shows the month charts, the table and switches to the season view with curves', async () => {
    serve();
    render(PeriodsPanel);
    const blocks = await screen.findByTestId('periods-blocks');
    expect(blocks.getAttribute('data-view')).toBe('month');
    expect(screen.getByTestId('periods-cop').querySelectorAll('[data-bar]')).toHaveLength(13);
    expect(screen.getByTestId('periods-hdd').querySelectorAll('[data-bar]')).toHaveLength(26);
    expect(screen.getByTestId('periods-scatter').getAttribute('data-points')).not.toBe('0');
    expect(screen.queryByTestId('periods-curves')).toBeNull();
    expect(screen.getByTestId('periods-grid')).toBeTruthy();
    const details = screen.getByTestId('periods-table') as HTMLDetailsElement;
    details.open = true;
    await fireEvent(details, new Event('toggle'));
    const table = await screen.findByTestId('periods-table-body');
    expect(table.querySelectorAll('tbody tr').length).toBeGreaterThan(20);
    await fireEvent.click(screen.getByTestId('periods-view-season'));
    await waitFor(() =>
      expect(screen.getByTestId('periods-blocks').getAttribute('data-view')).toBe('season'),
    );
    expect(screen.getByTestId('periods-curves')).toBeTruthy();
    expect(screen.getByTestId('periods-cop').textContent).toContain('Seasonal COP');
  });

  it('renders nothing on a 404 and says so when it failed', async () => {
    serve(404);
    const { container } = render(PeriodsPanel);
    await waitFor(() => expect(container.querySelector('[data-testid="periods"]')).toBeNull());
    cleanup();
    serve(500);
    render(PeriodsPanel);
    expect(await screen.findByTestId('periods-failed')).toBeTruthy();
  });
});
