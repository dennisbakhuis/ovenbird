import { readFileSync } from 'node:fs';
import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'these scenarios run on the mock');

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function english(page: Page): Promise<void> {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
}

const tag = () => `tag:g${Math.random().toString(36).slice(2, 10)}`;

test.describe('UI gaps: exports and diagnostics', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('the capture export downloads JSONL and follows its carry option', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/advanced/data');
    const card = page.getByTestId('export-card');
    const capture = card.getByTestId('export-capture');
    await expect(capture).toHaveAttribute('href', /export\/capture\?.*carry=false/);
    await card.getByTestId('export-capture-carry').locator('xpath=..').click();
    await expect(capture).toHaveAttribute('href', /carry=true/);
    const download = page.waitForEvent('download');
    await capture.click();
    const file = await download;
    expect(file.suggestedFilename()).toMatch(/^ovenbird-capture-.*\.jsonl$/);
    const lines = readFileSync(await file.path(), 'utf8')
      .trim()
      .split('\n');
    expect(JSON.parse(lines[0] as string)).toMatchObject({ v: 1, name: 'ovenbird' });
    expect(JSON.parse(lines[1] as string)).toHaveProperty('k');
  });

  test('the series export carries the carry option', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/advanced/data');
    const card = page.getByTestId('export-card');
    const series = card.getByTestId('export-series');
    await expect(series).toHaveAttribute('href', /carry=true/);
    await card.getByTestId('export-carry').locator('xpath=..').click();
    await expect(series).toHaveAttribute('href', /carry=false/);
  });

  test('diagnostics download as a zip with an item count; a viewer is refused', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/advanced/health');
    const about = page.getByTestId('about-card');
    await about.getByTestId('diagnostics-items').selectOption('250');
    const download = page.waitForEvent('download');
    await about.getByTestId('diagnostics-zip').click();
    expect((await download).suggestedFilename()).toMatch(/^ovenbird-diagnostics-.*\.zip$/);

    await scenario(context, `role:viewer.${tag()}`, baseURL);
    await page.reload();
    await page.getByTestId('diagnostics-zip').click();
    await expect(page.getByTestId('diagnostics-error')).toContainText('admin');
  });
});

test.describe('UI gaps: CSV buttons', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('the decision table and a signal row download CSV', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/insights/why');
    let download = page.waitForEvent('download');
    await page.getByTestId('csv-decisions').click();
    const decisions = await download;
    expect(decisions.suggestedFilename()).toMatch(/\.csv$/);
    expect(readFileSync(await decisions.path(), 'utf8').split('\n')[0]).toContain('at,controller');

    await page.goto('./#/advanced/signals');
    await page.getByTestId('signal-row').first().locator('button').first().click();
    const csv = page.getByTestId('csv-signal').first();
    await expect(csv).toBeVisible();
    download = page.waitForEvent('download');
    await csv.click();
    const history = await download;
    expect(readFileSync(await history.path(), 'utf8').split('\n')[0]).toBe('signal,unit,at,value');
  });
});

test.describe('UI gaps: requests and installation fields', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('a running boost says who asked and when', async ({ page, context, baseURL }) => {
    await scenario(context, `${tag()}.boost:active`, baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('home-boost-by')).toContainText('Asked by admin');
    await expect(page.getByTestId('home-boost-by')).toContainText('until');
  });

  test('installation fields show read-only without expert view, tuning internals do not', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await english(page);
    await page.goto('./#/settings/connections');
    const fixed = page.getByTestId('fixed-connections');
    await expect(fixed.getByTestId('fixed-http_port')).toBeVisible();
    await expect(fixed.getByTestId('fixed-trusted_proxies')).toBeVisible();
    await expect(fixed.getByTestId('fixed-auth')).toBeVisible();
    await expect(fixed.getByTestId('fixed-env-http_port')).toContainText('OVENBIRD_HTTP_PORT');
    await expect(fixed.getByTestId('fixed-admin_password')).toContainText('set');
    await expect(fixed.getByTestId('fixed-operate_token')).toContainText('not set');
    await page.goto('./#/settings/protection');
    const protection = page.getByTestId('fixed-protection');
    await expect(protection.getByTestId('fixed-allow_commands')).toBeVisible();
    await expect(protection.getByTestId('fixed-command_daily_budget')).toHaveCount(0);
  });
});
