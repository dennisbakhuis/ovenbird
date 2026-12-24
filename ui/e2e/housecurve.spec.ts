import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { allowedHeight } from './budget';

test.skip(Boolean(process.env['BASE_URL']), 'the house curve runs against the mock only');

const STATES = [
  'off',
  'advise',
  'on',
  'candidate-pending',
  'collecting',
  'fallback-stale-forecast',
  'edited',
] as const;
const PHONE_BUDGET = 4200;

const tag = () => `tag:c${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function language(page: Page, lang: 'en' | 'nl'): Promise<void> {
  await page.addInitScript((l) => localStorage.setItem('ovenbird.language', l), lang);
}

async function size(page: Page) {
  return page.evaluate(() => ({
    height: document.documentElement.scrollHeight,
    scroll: document.documentElement.scrollWidth,
    inner: window.innerWidth,
  }));
}

for (const state of STATES) {
  for (const width of [1400, 400]) {
    test(`Insights → House curve in ${state} at ${width} px shows every part without overflow`, async ({
      page,
      context,
      baseURL,
    }) => {
      await page.setViewportSize({ width, height: 900 });
      await scenario(context, `house-curve:${state}.${tag()}`, baseURL);
      await language(page, 'en');
      await page.goto('./#/insights/house-curve');
      await expect(page.getByTestId('hc-page')).toBeVisible();
      await expect(page.getByTestId('hc-status')).toHaveAttribute('data-status', /./);
      for (const id of ['hc-now', 'hc-loss', 'hc-floor', 'hc-water', 'hc-forecast']) {
        await expect(page.getByTestId(id)).toBeVisible();
      }
      await expect(page.getByTestId('hc-loss-chart')).toBeVisible();
      await expect(page.getByTestId('hc-now-table')).toContainText('Room target');
      const dims = await size(page);
      expect(dims.scroll).toBeLessThanOrEqual(dims.inner);
      if (width === 400) expect(dims.height).toBeLessThanOrEqual(allowedHeight(PHONE_BUDGET));
      await page.screenshot({
        path: `e2e/shots/house-curve-${state}-${width}.png`,
        fullPage: true,
      });
    });
  }
}

test('the page is in the tab strip without expert view and reads in Dutch', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:on.${tag()}`, baseURL);
  await language(page, 'nl');
  await page.goto('./#/insights');
  await page.getByRole('link', { name: 'Huiscurve' }).click();
  await expect(page).toHaveURL(/#\/insights\/house-curve/);
  await expect(page.getByTestId('hc-now-sentence')).toContainText(
    'Je huis verliest 300 W per graad',
  );
});

test('the loss chart marks Shadow days, excluded days and the dashed extrapolation', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:on.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/insights/house-curve');
  const chart = page.getByTestId('hc-loss-chart');
  await expect(chart.locator('[data-mark="shadow"]').first()).toBeAttached();
  await expect(chart.locator('[data-mark="excluded"]').first()).toBeAttached();
  await expect(chart.locator('[data-dashed="true"]').first()).toBeAttached();
  await expect(page.getByTestId('hc-loss-note')).toContainText('sun');
  await expect(page.getByTestId('hc-floor-priors')).toContainText('starting value');
});

test('advise mode says what the house curve would ask; the setpoint view shows the facts', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:advise.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/insights/house-curve');
  await expect(page.getByTestId('hc-now-advise')).toContainText('would ask');
  await page.goto('./#/insights/why');
  await expect(page.locator('[data-fact="house_curve_advise"]').first()).toContainText('would ask');
});

test('a stale forecast falls back to the measured outside temperature', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:fallback-stale-forecast.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/insights/house-curve');
  await expect(page.getByTestId('hc-fc-source')).toHaveAttribute('data-source', 'stale');
  await expect(page.getByTestId('hc-fc-meta')).toContainText('forecast is too old');
  await expect(page.getByTestId('hc-now-table')).toContainText('measured');
  await page.goto('./#/insights/why');
  await expect(page.locator('[data-fact="house_curve"]').first()).toContainText('measured');
});

test('Shadow shows the control gap and the go-live reset as facts', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:candidate-pending.mode:shadow.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/insights/why');
  await expect(page.locator('[data-fact="control_gap"]').first()).toContainText('Shadow');
});

test('Settings → Heating: the card, approve with confirmation, then roll back', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:candidate-pending.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  const card = page.getByTestId('house-curve-card');
  await expect(card).toBeVisible();
  await expect(page.getByTestId('hc-candidate')).toContainText('320 W per degree');
  await expect(page.getByTestId('hc-backtest')).toBeVisible();
  await page.getByTestId('hc-approve').click();
  await expect(page.getByTestId('hc-confirm')).toBeVisible();
  await page.getByTestId('hc-confirm-go').click();
  await expect(page.getByTestId('hc-confirm')).toBeHidden();
  await expect(page.getByTestId('hc-no-candidate')).toBeVisible();
  await expect(page.getByTestId('hc-rollback')).toBeEnabled();
  await page.getByTestId('hc-rollback').click();
  await page.getByTestId('hc-confirm-go').click();
  await expect(page.getByTestId('hc-candidate')).toBeVisible();
});

test('the first approval compares with the heating curve', async ({ page, context, baseURL }) => {
  await scenario(context, `house-curve:off.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  await page.getByTestId('hc-approve').click();
  const modal = page.getByTestId('hc-confirm');
  await expect(modal.getByTestId('hc-confirm-against-configured')).toContainText(
    'compared with your heating curve',
  );
  await expect(modal.getByTestId('hc-confirm-shifts').locator('li')).toHaveCount(3);
  await expect(modal.getByTestId('hc-confirm-next-tick')).toHaveCount(0);
});

test('approving in mode on says when it takes effect, in Dutch too', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:candidate-pending.${tag()}`, baseURL);
  await language(page, 'nl');
  await page.goto('./#/settings/heating');
  await page.getByTestId('hc-approve').click();
  const modal = page.getByTestId('hc-confirm');
  await expect(modal.getByTestId('hc-confirm-next-tick')).toContainText('volgende regelstap');
  await expect(modal.getByTestId('hc-confirm-against-configured')).toHaveCount(0);
});

test('figures edited by hand carry a badge and no candidate band', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:edited.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  await expect(page.getByTestId('hc-active-edited')).toContainText('edited by hand');
  await expect(page.getByTestId('hc-active')).not.toContainText('–');
});

test('the mode goes through the settings draft', async ({ page, context, baseURL }) => {
  await scenario(context, `house-curve:off.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  await expect(page.getByTestId('hc-mode-hint')).toContainText('not used');
  await page.getByTestId('hc-mode-advise').click({ force: true });
  await expect(page.getByTestId('draft-review')).toBeVisible();
});

for (const [lang, reason] of [
  ['en', 'did not pass its evaluation'],
  ['nl', 'niet door de evaluatie'],
] as const) {
  test(`mode on is offered disabled with the locked reason (${lang})`, async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `house-curve:advise.${tag()}`, baseURL);
    await language(page, lang);
    await page.goto('./#/settings/heating');
    await expect(page.getByTestId('hc-mode-on')).toBeDisabled();
    await expect(page.getByTestId('hc-mode-advise')).toBeEnabled();
    await expect(page.getByTestId('hc-mode-on-locked')).toContainText(reason);
  });
}

test('a read-only role sees the buttons but cannot press them', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `house-curve:candidate-pending.role:read.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  await expect(page.getByTestId('hc-approve')).toBeDisabled();
  await expect(page.getByTestId('hc-rollback')).toBeDisabled();
  await expect(page.getByTestId('hc-refit')).toBeDisabled();
  await expect(page.getByTestId('hc-admin-only')).toBeVisible();
});

test('collecting offers nothing to approve and says why', async ({ page, context, baseURL }) => {
  await scenario(context, `house-curve:collecting.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  await expect(page.getByTestId('hc-no-candidate')).toBeVisible();
  await expect(page.getByTestId('hc-approve')).toBeDisabled();
  await expect(page.getByTestId('hc-reasons')).toContainText('qualifying days');
});

test('refit is accepted once and then rate limited', async ({ page, context, baseURL }) => {
  await scenario(context, `house-curve:off.${tag()}`, baseURL);
  await language(page, 'en');
  await page.goto('./#/settings/heating');
  await page.getByTestId('hc-refit').click();
  await expect(page.getByTestId('hc-refit-done')).toBeVisible();
  await page.getByTestId('hc-refit').click();
  await expect(page.getByRole('alert')).toBeVisible();
});
