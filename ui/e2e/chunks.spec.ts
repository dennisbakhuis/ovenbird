import { expect, test } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'blocks lazy files of the mock server');

/** A lazy file of the app: the dev server's module or the production bundle's chunk. */
const lazy = (dev: string, chunk: string) =>
  new RegExp(
    `/(${dev.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')}|assets/${chunk}-[\\w-]+\\.js)(\\?.*)?$`,
  );

test.use({ viewport: { width: 1400, height: 1000 } });

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
});

test('a page that failed to load says so and loads on the next visit', async ({ page }) => {
  let blocked = true;
  await page.route(lazy('src/pages/Settings.svelte', 'Settings'), (route) =>
    blocked ? route.abort() : route.continue(),
  );
  await page.goto('./#/settings');
  await expect(page.getByTestId('page-load-failed')).toContainText('could not be loaded');
  await expect(page.getByTestId('page-load-failed').getByRole('button')).toHaveText('Reload');
  blocked = false;
  await page.getByTestId('top-nav').getByRole('link', { name: 'Home' }).click();
  await page.getByTestId('nav-settings').click();
  await expect(page.getByTestId('page-load-failed')).toHaveCount(0);
  await expect(
    page.getByTestId('settings-picker').or(page.locator('main h1')).first(),
  ).toBeVisible();
});

test('help opens on the next click after its first load failed', async ({ page }) => {
  let blocked = true;
  await page.route(lazy('src/components/help/HelpDrawer.svelte', 'HelpDrawer'), (route) =>
    blocked ? route.abort() : route.continue(),
  );
  await page.goto('./#/');
  const failed = page.waitForEvent('requestfailed', (request) =>
    /HelpDrawer[.-]/.test(request.url()),
  );
  await page.getByTestId('help-button').click();
  await failed;
  await expect(page.getByTestId('help-drawer')).toHaveCount(0);
  blocked = false;
  await page.getByTestId('help-button').click();
  await expect(page.getByTestId('help-drawer')).toBeVisible();
});

test('a tab still running an older build reloads itself once', async ({ page, baseURL }) => {
  let loads = 0;
  page.on('load', () => (loads += 1));
  await page.goto('./#/');
  await expect(page.getByTestId('help-button')).toBeVisible();
  await page.route(lazy('src/pages/Weather.svelte', 'Weather'), (route) => route.abort());
  await page.route(`${baseURL}/`, async (route) => {
    if (route.request().resourceType() !== 'fetch') return route.continue();
    try {
      const response = await route.fetch();
      const html = (await response.text()).replace(
        /\/src\/main\.ts|\.\/assets\/index-[\w-]+\.js/,
        './assets/index-newer.js',
      );
      await route.fulfill({ response, body: html });
    } catch {
      /* the page reloaded itself while this request was in flight, which is what the test expects */
    }
  });
  await page.getByTestId('nav-insights').click();
  await page
    .getByRole('navigation', { name: 'Insights sections' })
    .getByRole('link', { name: 'Weather' })
    .click();
  await expect.poll(() => loads).toBe(2);
  await page.waitForTimeout(1500);
  expect(loads).toBe(2);
});
