import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { pinCycleMinute } from './clock';

test.skip(Boolean(process.env['BASE_URL']), 'Home scenarios run on the mock');

const HEADERS = { 'Content-Type': 'application/json', 'X-Ovenbird-Request': '1' };
/** A cycle minute where the mock decides normally: hold and refusal decisions carry no terms. */
const NORMAL_MINUTE = 130;
const tag = () => `tag:h${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function english(page: Page): Promise<void> {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
}

async function top(page: Page, testid: string): Promise<number> {
  const box = await page.getByTestId(testid).boundingBox();
  expect(box, testid).not.toBeNull();
  return box?.y ?? 0;
}

test.describe('Home on a wide screen', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('lists the hero, actions, forecast, chart, energy and pump line in that order', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('pump-card')).toBeVisible();
    await expect(page.getByTestId('forecast-ribbon')).toBeVisible();
    const order = ['room-hero', 'home-actions', 'forecast-ribbon', 'home-chart', 'home-energy'];
    const tops: number[] = [];
    for (const id of [...order, 'pump-card']) tops.push(await top(page, id));
    expect(tops).toEqual([...tops].sort((a, b) => a - b));
    await expect(page.getByTestId('home-verdict')).toBeVisible();
    await expect(page.getByTestId('pump-details').locator('summary')).toBeVisible();
    await expect(page.getByTestId('waterfall')).toHaveCount(0);
    await expect(page.getByTestId('day-strip')).toHaveCount(0);
  });

  test('a switched-off feature stays in the row with a Turn on link to its switch', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    const doc = (await (await page.request.get('api/v1/config')).json()) as { version: number };
    const put = await page.request.put('api/v1/config', {
      headers: HEADERS,
      data: {
        base_version: doc.version,
        changes: { control_boost_enabled: false },
        comment: 'e2e',
      },
    });
    expect(put.ok()).toBe(true);
    await page.goto('./#/home');
    const off = page.getByTestId('quick-boost-off');
    await expect(off).toBeVisible();
    await expect(off).toContainText('Turn on');
    await expect(page.getByTestId('home-boost-toggle')).toHaveCount(0);
    await off.click();
    await expect(page).toHaveURL(/#\/settings\/comfort\?field=control_boost_enabled$/);
    await expect(page.locator('[data-field="control_boost_enabled"]').first()).toBeVisible();
  });

  test('Pause asks first and then pauses', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    await page.getByTestId('quick-pause').click();
    await expect(page.getByTestId('quick-confirm')).toContainText('Pause ovenbird?');
    await page.getByTestId('quick-confirm-yes').click();
    await expect(page.getByTestId('hero-state-paused')).toBeVisible();
    await expect(page.getByTestId('quick-resume')).toBeVisible();
  });

  test('the comfort buttons open the comfort sheet one step away', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    const target = page.getByTestId('room-target');
    await expect(target).toBeEnabled();
    const before = Number(/Target (\d+\.\d)/.exec((await target.textContent()) ?? '')?.[1]);
    await page.getByTestId('quick-warmer').click();
    await expect(page.getByTestId('comfort-sheet')).toBeVisible();
    await expect(page.locator('#comfort-sheet-value')).toHaveValue(
      new RegExp(`^${String(before + 0.5).replace('.', '[.,]')}0?$`),
    );
    await expect(page.getByTestId('comfort-sheet-review')).toBeEnabled();
  });

  test('the forecast ribbon shows 24 hours with a table, and a hint when the weather is off', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    const ribbon = page.getByTestId('forecast-ribbon');
    await expect(ribbon.getByTestId('ribbon-hour').first()).toBeVisible();
    const hours = await ribbon.getByTestId('ribbon-hour').count();
    expect(hours).toBeGreaterThanOrEqual(23);
    expect(hours).toBeLessThanOrEqual(24);
    await expect(page.getByTestId('forecast-strip')).toHaveAttribute(
      'aria-label',
      /^Next \d+ hours, .+ to .+ °C$/,
    );
    await page.getByTestId('ribbon-table-toggle').click();
    await expect(page.getByTestId('ribbon-table').locator('tbody tr')).toHaveCount(hours);

    await scenario(context, `${tag()}.weather:off`, baseURL);
    await page.goto('./#/home');
    await page.reload();
    await expect(page.getByTestId('forecast-ribbon')).toHaveCount(0);
    const hint = page.getByTestId('forecast-off');
    await expect(hint).toBeVisible();
    await hint.getByRole('link').click();
    await expect(page).toHaveURL(/#\/settings\/house\?field=weather_enabled$/);
  });

  test('the chart shades quiet hours with a legend and lists them in the table', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    const chart = page.getByTestId('home-chart');
    await expect(chart.getByTestId('time-chart')).toBeVisible();
    await expect(chart.getByTestId('chart-span-legend')).toContainText('Quiet hours');
    expect(
      await chart.locator('[data-testid="chart-span"][data-pattern="dots"]').count(),
    ).toBeGreaterThan(0);
    await chart.getByTestId('chart-table-toggle').click();
    await expect(chart.getByTestId('chart-table-spans')).toContainText(/Quiet hours \d\d:\d\d–/);
    await page.getByTestId('range-7d').click();
    await expect(chart.getByTestId('chart-span-legend')).toHaveCount(0);
  });

  test('quiet hours are shaded in the service time zone, not the browser one', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('home-chart').getByTestId('time-chart')).toBeVisible();
    const doc = (await (await page.request.get('api/v1/config')).json()) as { version: number };
    const put = await page.request.put('api/v1/config', {
      headers: HEADERS,
      data: {
        base_version: doc.version,
        changes: { control_timezone: 'Asia/Tokyo' },
        comment: 'e2e',
      },
    });
    expect(put.ok()).toBe(true);
    await page.reload();
    const chart = page.getByTestId('home-chart');
    await chart.getByTestId('chart-table-toggle').click();
    await expect(chart.getByTestId('chart-table-spans')).toContainText(
      /Quiet hours (14:00–23:00|15:00–00:00)/,
    );
  });

  test('a running boost is a state of the hero and a shaded span on the chart', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `${tag()}.boost:active`, baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('hero-state-boost')).toContainText('+1 K');
    await expect(page.getByTestId('home-boost-toggle')).toContainText('+1 K');
    const legend = page.getByTestId('home-chart').getByTestId('chart-span-legend');
    await expect(legend).toContainText('Boost');
    await expect(
      page.getByTestId('home-chart').locator('[data-testid="chart-span"]:not([data-pattern])'),
    ).toHaveCount(1);
  });

  test('the Boost button collapses and reopens the panel while a boost runs', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `${tag()}.boost:active`, baseURL);
    await english(page);
    await page.goto('./#/home');
    const toggle = page.getByTestId('home-boost-toggle');
    await expect(page.getByTestId('home-boost-active')).toBeVisible();
    await expect(toggle).toHaveAttribute('aria-expanded', 'true');
    await toggle.click();
    await expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await expect(page.getByTestId('home-boost-active')).toHaveCount(0);
    await toggle.click();
    await expect(page.getByTestId('home-boost-stop')).toBeVisible();
  });

  test('away is a state of the hero and a shaded span on the chart', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `${tag()}.away:active`, baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('hero-state-away')).toContainText('Away until');
    await expect(page.getByTestId('home-chart').getByTestId('chart-span-legend')).toContainText(
      'Away',
    );
  });

  test('the energy card compares with yesterday, shows seven bars and links to Insights', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    const card = page.getByTestId('home-energy');
    await expect(card.getByTestId('tile-energy')).toContainText('kWh');
    await expect(card.getByTestId('home-energy-week').locator('[data-bar]')).toHaveCount(7);
    await card.getByRole('link', { name: /Insights/ }).click();
    await expect(page).toHaveURL(/#\/insights$/);
    await expect(page.getByTestId('energy-summary')).toBeVisible();
  });

  test('the pump line is folded and opens to the power flow and the day strip', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('pump-state')).toBeVisible();
    await expect(page.getByTestId('day-strip')).toHaveCount(0);
    await page.getByTestId('pump-details').locator('summary').click();
    await expect(page.getByTestId('day-strip')).toBeVisible();
    await page.getByTestId('pump-more').click();
    await expect(page).toHaveURL(/#\/insights\/pump$/);
  });
});

test.describe('Home on a phone', () => {
  test.use({ viewport: { width: 400, height: 860 } });

  test('stacks the same cards without overflowing sideways', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('pump-card')).toBeVisible();
    await expect(page.getByTestId('forecast-ribbon')).toBeVisible();
    const tops: number[] = [];
    for (const id of [
      'room-hero',
      'home-actions',
      'forecast-ribbon',
      'home-chart',
      'home-energy',
      'pump-card',
    ])
      tops.push(await top(page, id));
    expect(tops).toEqual([...tops].sort((a, b) => a - b));
    const metrics = await page.evaluate(() => ({
      scroll: document.documentElement.scrollWidth,
      inner: window.innerWidth,
    }));
    expect(metrics.scroll).toBeLessThanOrEqual(metrics.inner);
    await expect(page.getByTestId('quick-pause')).toBeVisible();
    const box = await page.getByTestId('quick-pause').boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(44);
  });
});

test.describe('Insights → Energy', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('switches between today, week and month and folds the pump wear', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/insights');
    const figures = page.getByTestId('energy-figures');
    await expect(figures).toHaveAttribute('data-range', 'week');
    await expect(figures).toHaveAttribute('data-days', '7');
    await expect(page.getByTestId('energy-electric')).toContainText('kWh');
    await expect(page.getByTestId('energy-heat')).toContainText('kWh');
    await expect(page.getByTestId('energy-cop')).toContainText(/\d/);
    await page.getByTestId('energy-range-today').click();
    await expect(figures).toHaveAttribute('data-days', '1');
    await page.getByTestId('energy-range-month').click();
    await expect(figures).toHaveAttribute('data-days', '30');
    await expect(page.getByTestId('insight-blocks')).toHaveAttribute('data-days', '30');
    await expect(page.getByTestId('wear-starts')).toHaveCount(0);
    await page.getByTestId('energy-wear').locator('summary').click();
    await expect(page.getByTestId('wear-starts')).toBeVisible();
    await expect(page.getByTestId('wear-defrosts')).toBeVisible();
  });
});

test.describe('Why and Replay links', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('a ⚙ link on a term lands on its setting', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await pinCycleMinute(context, baseURL, NORMAL_MINUTE);
    await english(page);
    await page.goto('./#/insights/why');
    const link = page.getByTestId('waterfall').first().locator('[data-setting="control_curve"]');
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('aria-label', /Open the setting: Heating curve/);
    await expect(link).toHaveAttribute('href', '#/settings/heating?field=control_curve');
    await link.click();
    await expect(page).toHaveURL(/#\/settings\/heating\?field=control_curve$/);
    await expect(page.locator('[data-field="control_curve"]').first()).toBeVisible();
  });

  test('a field link made before the schema loaded still reaches its section', async ({ page }) => {
    await english(page);
    await page.goto('./#/settings?field=control_curve');
    await expect(page).toHaveURL(/#\/settings\/heating\?field=control_curve$/);
    await expect(page.locator('[data-field="control_curve"]').first()).toBeVisible();
    await page.goBack();
    await expect(page).not.toHaveURL(/#\/settings\?field=/);
  });

  test('clicking a decision row opens that period, not Replay', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/insights/why');
    const row = page.locator('tr.decisions').first();
    await expect(row).toBeVisible();
    await row.locator('td.what').click({ force: true });
    await expect(page).toHaveURL(/#\/insights\/why\?at=/);
  });

  test('"Replay this period" opens Replay on that period', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/insights/why');
    const replay = page.getByTestId('episode-replay').first();
    await expect(replay).toBeVisible();
    const href = (await replay.getAttribute('href')) ?? '';
    const query = new URLSearchParams(href.split('?')[1]);
    await replay.click();
    await expect(page).toHaveURL(/#\/advanced\/replay\?from=/);
    const from = page.getByTestId('replay-from');
    await expect(from).toBeVisible();
    await expect(page.getByTestId('replay-preset-custom')).toHaveAttribute('aria-pressed', 'true');
    const shown = await from.evaluate((el) => new Date((el as HTMLInputElement).value).getTime());
    expect(shown).toBeLessThanOrEqual(Date.parse(query.get('from') ?? '') + 60_000);
    expect(shown).toBeGreaterThanOrEqual(Date.parse(query.get('from') ?? '') - 60_000);
    await expect(page.getByTestId('replay-run')).toBeEnabled();
  });

  test('the review dialog opens Replay with the draft selected', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.addInitScript(() =>
      localStorage.setItem(
        'ovenbird.draft',
        JSON.stringify({ base: 12, changes: { control_comfort_c: 22.5 }, origin: null }),
      ),
    );
    await page.goto('./#/home');
    await page.getByTestId('draft-review').click();
    const link = page.getByTestId('preview-open-replay');
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('href', /#\/advanced\/replay\?from=.+&to=.+&config=draft/);
    await link.click();
    await expect(page.getByTestId('preview-dialog')).toBeHidden();
    await expect(page.getByTestId('replay-config-draft')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('replay-preset-custom')).toHaveAttribute('aria-pressed', 'true');
  });

  test('Replay says so for a draft link with no draft and falls back to the active settings', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/advanced/replay?config=draft');
    await expect(page.getByTestId('replay-link-hint-draft')).toContainText('No unsaved changes');
    await expect(page.getByTestId('replay-config-active')).toHaveAttribute('aria-pressed', 'true');
  });

  test('Replay ignores a reversed period in the link, says so and shows the default period', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto(
      './#/advanced/replay?from=2026-11-15T12:00:00.000Z&to=2026-11-15T11:00:00.000Z',
    );
    await expect(page.getByTestId('replay-link-hint-period')).toContainText('not valid');
    await expect(page.getByTestId('replay-preset-7d')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('replay-run')).toBeEnabled();
  });
});
