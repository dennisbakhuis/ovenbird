import { expect, test, type BrowserContext } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'Period scenarios run on the mock');

const tag = () => `tag:p${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

test.describe('Insights → Energy by period', () => {
  test.use({ viewport: { width: 1200, height: 1000 } });

  test('shows months, years and seasons with charts and a table', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    await page.goto('#/insights');
    await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', 'month');
    await expect(page.getByTestId('periods-scatter')).toBeVisible();
    await expect(page.getByTestId('periods-grid')).toHaveCount(0);
    await page.getByTestId('periods-view-season').click();
    await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', 'season');
    await expect(page.getByTestId('periods-curves')).toBeVisible();
    await expect(page.getByTestId('periods-cop')).toContainText('Seasonal COP');
    await page.getByTestId('periods-view-year').click();
    await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', 'year');
    await page.getByTestId('periods-table').locator('summary').click();
    await expect(page.getByTestId('periods-table-body')).toBeVisible();
  });

  test('shows grid and solar figures when the service has them', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `${tag()}.periods:grid`, baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    await page.goto('#/insights');
    await expect(page.getByTestId('periods-grid')).toBeVisible();
    await expect(page.getByTestId('periods-solar-share')).toBeVisible();
  });

  test('hides the panel on an older service', async ({ page, context, baseURL }) => {
    await scenario(context, `${tag()}.periods:missing`, baseURL);
    await page.goto('#/insights');
    await expect(page.getByTestId('energy-summary')).toBeVisible();
    await expect(page.getByTestId('periods')).toHaveCount(0);
  });
});
