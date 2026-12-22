import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'the pro-mode scenarios run on the mock');

const tag = () => `tag:p${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function english(page: Page, expert: boolean): Promise<void> {
  await page.addInitScript((on) => {
    localStorage.setItem('ovenbird.language', 'en');
    localStorage.setItem('ovenbird.expert', on ? 'on' : 'off');
  }, expert);
}

test('with pro mode off the pump’s own settings stay read-only, even in expert view', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, tag(), baseURL);
  await english(page, true);
  await page.goto('./#/insights/pump');
  await expect(page.getByTestId('pump-pro-off')).toContainText('Pro mode is off');
  await expect(page.getByTestId('pump-pro')).toHaveCount(0);
  await expect(page.getByTestId('pump-edit-quiet_mode_priority')).toHaveCount(0);
  await page.getByTestId('pump-group-quiet').locator('summary').click();
  await expect(page.getByTestId('pump-row-quiet_mode_priority')).toContainText(
    'Quiet mode priority',
  );
});

test('pro mode needs expert view before the rows become editable', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `pro:on.${tag()}`, baseURL);
  await english(page, false);
  await page.goto('./#/insights/pump');
  await expect(page.getByTestId('pump-settings')).toBeVisible();
  await expect(page.getByTestId('pump-pro')).toHaveCount(0);
  await expect(page.getByTestId('pump-pro-off')).toHaveCount(0);
  await expect(page.getByTestId('pump-edit-holiday_mode')).toHaveCount(0);
});

test('in pro mode and expert view a pro setting is written with a warning and verified', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `pro:on.${tag()}`, baseURL);
  await english(page, true);
  await page.goto('./#/insights/pump');
  const pro = page.getByTestId('pump-pro');
  await expect(pro).toBeVisible();
  await expect(page.getByTestId('pump-pro-notice')).toContainText('how the pump itself behaves');
  for (const id of [
    'quiet_mode_priority',
    'powerful_mode_time',
    'holiday_mode',
    'heater_on_outdoor',
    'heater_delay_time',
    'heater_start_delta',
    'heater_stop_delta',
  ])
    await expect(pro.getByTestId(`pump-edit-${id}`)).toBeVisible();
  await page.screenshot({ path: 'e2e/shots/pump-pro.png', fullPage: true });

  await page.getByTestId('pump-edit-holiday_mode').click();
  const dialog = page.getByTestId('pump-dialog');
  await expect(dialog.getByTestId('pump-pro-warning')).toBeVisible();
  await expect(dialog.getByTestId('pump-input').locator('option')).toHaveText(['Off', 'Scheduled']);
  await dialog.getByTestId('pump-input').selectOption('1');
  await dialog.getByTestId('pump-confirm-input').fill('1');
  await dialog.getByTestId('pump-confirm').click();
  await expect(
    page.getByTestId('pump-status-holiday_mode').getByTestId('command-progress'),
  ).toHaveAttribute('data-status', 'verified', { timeout: 15_000 });
  await expect(page.getByTestId('pump-value-holiday_mode')).toHaveText('Scheduled');
});

test('force defrost asks for an explicit confirmation and reports its progress', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `pro:on.${tag()}`, baseURL);
  await english(page, true);
  await page.goto('./#/insights/pump');
  await expect(page.getByTestId('pump-action-refusal-error_reset')).toContainText(
    'no error to reset',
  );
  await expect(page.getByTestId('pump-action-run-error_reset')).toBeDisabled();
  await page.getByTestId('pump-action-run-force_defrost').click();
  const dialog = page.getByTestId('pump-action-dialog');
  await expect(dialog.getByTestId('pump-action-warning')).toContainText('Heating stops');
  await page.screenshot({ path: 'e2e/shots/pump-pro-defrost.png' });
  await expect(dialog.getByTestId('pump-action-confirm')).toBeDisabled();
  await dialog.getByTestId('pump-action-understood').check();
  await dialog.getByTestId('pump-action-confirm').click();
  await expect(dialog).toBeHidden();
  await expect(
    page.getByTestId('pump-action-status-force_defrost').getByTestId('command-progress'),
  ).toHaveAttribute('data-status', 'verified', { timeout: 15_000 });
});

test('error reset names the pump’s error and is offered only while there is one', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, `pro:error.${tag()}`, baseURL);
  await english(page, true);
  await page.goto('./#/insights/pump');
  await expect(page.getByTestId('pump-action-run-error_reset')).toBeEnabled();
  await page.getByTestId('pump-action-run-error_reset').click();
  await expect(page.getByTestId('pump-action-warning')).toContainText('now H76');
  await page.getByTestId('pump-action-understood').check();
  await page.getByTestId('pump-action-confirm').click();
  await expect(
    page.getByTestId('pump-action-status-error_reset').getByTestId('command-progress'),
  ).toHaveAttribute('data-status', 'verified', { timeout: 15_000 });
  await expect(page.getByTestId('pump-action-refusal-error_reset')).toContainText(
    'no error to reset',
  );
});

test('Settings → Protection holds the pro-mode switch with its warning', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, tag(), baseURL);
  await english(page, false);
  await page.goto('./#/settings/protection');
  const card = page.getByTestId('pump-pro-settings');
  await expect(card).toContainText('Pro mode');
  await expect(card.getByTestId('pump-pro-warning')).toContainText('how the pump itself behaves');
  await expect(card.getByRole('switch', { name: /Pro mode for pump settings/ })).not.toBeChecked();
});

for (const name of ['read', 'operate'] as const) {
  test(`with the ${name} role the pump rows are disabled before any write is tried`, async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `pro:on.role:${name}.${tag()}`, baseURL);
    await english(page, true);
    const requests: string[] = [];
    page.on('request', (request) => {
      if (request.method() !== 'GET') requests.push(request.url());
    });
    await page.goto('./#/insights/pump');
    await expect(page.getByTestId('pump-pro')).toBeVisible();
    await expect(page.getByTestId('pump-edit-quiet_mode_priority')).toHaveCount(0);
    await page.getByTestId('pump-group-quiet').locator('summary').click();
    await expect(page.getByTestId('pump-not-admin').first()).toBeVisible();
    expect(requests).toEqual([]);
  });
}

test('the admin role leaves the pump rows editable', async ({ page, context, baseURL }) => {
  await scenario(context, `pro:on.${tag()}`, baseURL);
  await english(page, true);
  await page.goto('./#/insights/pump');
  await expect(page.getByTestId('pump-pro').getByTestId('pump-edit-holiday_mode')).toBeEnabled();
  await expect(page.getByTestId('pump-not-admin')).toHaveCount(0);
});
