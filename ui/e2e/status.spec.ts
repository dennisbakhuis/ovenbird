import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'mock scenarios');

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function english(page: Page): Promise<void> {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
}

async function noHorizontalScroll(page: Page): Promise<void> {
  const overflow = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    inner: window.innerWidth,
  }));
  expect(overflow.scroll).toBeLessThanOrEqual(overflow.inner);
}

test.describe('Status problems', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('all good: a calm headline, no cards and the connections line', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    await page.goto('./#/status');
    await expect(page.getByTestId('status-headline')).toHaveText('All good');
    await expect(page.getByTestId('status-all-good')).toBeVisible();
    await expect(page.getByTestId('status-problems')).toHaveCount(0);
    await expect(page.getByTestId('status-connections').getByRole('link')).toHaveCount(4);
    await expect(page.getByTestId('conn-pump')).toHaveAttribute('data-tone', 'good');
    await expect(page.getByTestId('conn-pump')).toHaveAttribute('href', '#/settings/connections');
    await expect(page.getByTestId('conn-notify')).toHaveAttribute('href', '#/settings/alerts');
    await expect(page.getByTestId('conn-weather')).toHaveAttribute('href', '#/settings/house');
    await expect(page.getByTestId('health-card')).toBeHidden();
    await page.getByTestId('status-health-details').locator('summary').click();
    await expect(page.getByTestId('health-card')).toBeVisible();
    await expect(page.getByTestId('alarms-active')).toBeVisible();
  });

  test('a hold card explains itself and an admin releases it there', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'hold:latched', baseURL);
    await english(page);
    const released: string[] = [];
    await page.route('**/api/v1/control/release-hold', async (route) => {
      released.push(route.request().postData() ?? '');
      await route.fulfill({
        json: { released: { reason: 'foreign writer' }, by: 'admin', hold: null, safety_hold: [] },
      });
    });
    await page.goto('./#/status');
    await expect(page.getByTestId('status-headline')).toContainText('problem');
    const card = page.getByTestId('problem-hold');
    await expect(card).toBeVisible();
    await expect(card.getByTestId('problem-doing')).toContainText(
      'Holding a safe water temperature',
    );
    await expect(card.getByTestId('hold-card')).toBeVisible();
    await card.getByRole('button', { name: 'Release hold' }).click();
    await card.getByLabel('Reason (optional)').fill('checked the remote');
    await card.getByRole('button', { name: 'Release now' }).click();
    await expect.poll(() => released.length).toBe(1);
    expect(released[0]).toContain('checked the remote');
    await expect(card.getByLabel('Reason (optional)')).toHaveCount(0);
  });

  test('on the Holds tab the hold card points to the tab instead of repeating it', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'hold:latched', baseURL);
    await english(page);
    await page.goto('./#/status/holds');
    await expect(page.getByTestId('problem-hold')).toBeVisible();
    await expect(page.getByTestId('problem-hold-below')).toBeVisible();
    await expect(page.getByTestId('hold-card')).toHaveCount(1);
  });

  test('an alarm card has a gear that lands on the field that drives it', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:critical', baseURL);
    await english(page);
    await page.goto('./#/status');
    const card = page.locator('[data-problem="alarm:outlet_overshoot"]');
    await expect(card).toBeVisible();
    await expect(card).toHaveAttribute('data-severity', 'critical');
    await expect(card).toContainText('What it means');
    await expect(card).toContainText('What ovenbird is doing');
    await expect(card.getByTestId('problem-doing')).toContainText('lower water temperatures');
    await expect(card.getByTestId('problem-diagnostics')).toBeVisible();
    const gear = card.getByTestId('problem-setting');
    await expect(gear).toHaveAttribute(
      'href',
      /#\/settings\/protection\?field=control_max_supply_c/,
    );
    await gear.click();
    await expect(page).toHaveURL(/#\/settings\/protection\?field=control_max_supply_c/);
    await expect(page.locator('[data-field="control_max_supply_c"]')).toBeInViewport();
    await expect(page.locator('[data-field="control_max_supply_c"]')).toHaveClass(
      /field-highlight/,
    );
  });

  test('a critical alarm card can switch ovenbird off and on again', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:critical.tag:statuspause', baseURL);
    await english(page);
    await page.goto('./#/status');
    const card = page.locator('[data-problem="alarm:outlet_overshoot"]');
    await card.getByTestId('problem-pause').click();
    await expect(page.getByTestId('mode-card')).toHaveAttribute('data-mode', 'paused');
    await card.getByTestId('problem-resume').click();
    await card.getByTestId('problem-resume-confirm').click();
    await expect(page.getByTestId('mode-card')).toHaveAttribute('data-mode', 'auto');
  });

  test('undo last settings change shows after a recent apply and opens the rollback', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:critical', baseURL);
    await english(page);
    await page.goto('./#/status');
    const undo = page
      .locator('[data-problem="alarm:outlet_overshoot"]')
      .getByTestId('problem-undo');
    await expect(undo).toBeVisible();
    await expect(undo).toHaveText(/Undo last settings change/);
    await undo.click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await expect(page.getByTestId('rollback-confirm')).toBeVisible();
  });

  test('undo is not offered when the last change is older than two days', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:critical', baseURL);
    await english(page);
    await page.route('**/api/v1/config/versions?**', async (route) => {
      const response = await route.fetch();
      const body = (await response.json()) as {
        versions: { applied_at: string | null; created_at: string }[];
      };
      const old = new Date(Date.now() - 5 * 86_400_000).toISOString();
      await route.fulfill({
        response,
        json: {
          versions: body.versions.map((item) => ({ ...item, applied_at: old, created_at: old })),
        },
      });
    });
    await page.goto('./#/status');
    await expect(page.locator('[data-problem="alarm:outlet_overshoot"]')).toBeVisible();
    await expect(page.getByTestId('problem-undo')).toHaveCount(0);
  });

  test('the tabs keep working under the problems', async ({ page, context, baseURL }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    await page.goto('./#/status');
    await expect(page.getByTestId('activity-range')).toBeVisible();
    await expect(page.getByTestId('alarms-monitors')).toBeVisible();
    await page
      .getByRole('navigation', { name: 'Status sections' })
      .getByRole('link', { name: /Holds/ })
      .click();
    await expect(page).toHaveURL(/#\/status\/holds$/);
    await expect(page.getByTestId('holds-current')).toBeVisible();
  });
});

test.describe('Setup guide', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('shows each step with its state and the phase track', async ({ page, context, baseURL }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await english(page);
    await page.goto('./#/setup');
    const steps = page.getByTestId('setup-steps').locator('li.step');
    await expect(steps).toHaveCount(8);
    await expect(page.locator('[data-step="connect"]')).toHaveAttribute('data-state', 'done');
    await expect(page.locator('[data-step="ha"]')).toHaveAttribute('data-state', 'optional');
    await expect(page.locator('[data-step="room"]')).toHaveAttribute('data-state', 'done');
    await expect(page.locator('[data-step="emitter"]')).toHaveAttribute('data-state', 'done');
    await expect(page.locator('[data-step="curve"]')).toHaveAttribute('data-state', 'todo');
    await expect(page.locator('[data-step="weather"]')).toHaveAttribute('data-state', 'done');
    await expect(page.getByTestId('setup-progress')).toHaveText(/\d of 8 steps done/);
    await expect(page.locator('[data-phase="watching"]')).toHaveAttribute('aria-current', 'step');

    await page.getByTestId('setup-curve-ok').check();
    await expect(page.locator('[data-step="curve"]')).toHaveAttribute('data-state', 'done');
    await page.reload();
    await expect(page.locator('[data-step="curve"]')).toHaveAttribute('data-state', 'done');
    await page.goto('./#/status');
    await expect(page.getByTestId('problem-setup')).toHaveCount(0);
  });

  test('optional steps can be skipped and counted', async ({ page, context, baseURL }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await english(page);
    await page.goto('./#/setup');
    const before = await page.getByTestId('setup-progress').innerText();
    await page.getByTestId('setup-skip-ha').click();
    await expect(page.locator('[data-step="ha"]')).toHaveAttribute('data-state', 'skipped');
    await expect(page.getByTestId('setup-progress')).not.toHaveText(before);
    await expect(page.getByTestId('setup-skip-connect')).toHaveCount(0);
  });

  test('a step opens its setting and a link leads back to the guide', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await english(page);
    await page.goto('./#/setup');
    await page.getByTestId('setup-open-room').click();
    await expect(page).toHaveURL(/#\/settings\/sensors\?field=control_room_signal&return=setup/);
    await expect(page.locator('[data-field="control_room_signal"]')).toBeVisible();
    const back = page.getByTestId('settings-back-setup');
    await expect(back).toHaveText('Back to the setup guide');
    await back.click();
    await expect(page).toHaveURL(/#\/setup$/);
    await page.goto('./#/settings/sensors');
    await expect(page.getByTestId('settings-back-setup')).toHaveCount(0);
  });

  test('in Auto the track says ovenbird is in control', async ({ page, context, baseURL }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    await page.goto('./#/setup');
    await expect(page.locator('[data-phase="watching"]')).not.toHaveAttribute(
      'aria-current',
      'step',
    );
    await expect(page.locator('li[aria-current="step"]')).toHaveCount(1);
  });
});

test.describe('phone layout', () => {
  test.use({ viewport: { width: 400, height: 860 } });

  test('Status problem cards and the connections line fit', async ({ page, context, baseURL }) => {
    await scenario(context, 'alarms:critical', baseURL);
    await english(page);
    await page.goto('./#/status');
    await expect(page.locator('[data-problem="alarm:outlet_overshoot"]')).toBeVisible();
    await expect(page.getByTestId('status-connections')).toBeVisible();
    await noHorizontalScroll(page);
    const gear = await page.getByTestId('problem-setting').first().boundingBox();
    expect(gear?.width ?? 0).toBeGreaterThanOrEqual(40);
    expect(gear?.height ?? 0).toBeGreaterThanOrEqual(40);
  });

  test('the setup guide fits', async ({ page, context, baseURL }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await english(page);
    await page.goto('./#/setup');
    await expect(page.getByTestId('setup-steps')).toBeVisible();
    await expect(page.getByTestId('setup-phases')).toBeVisible();
    await noHorizontalScroll(page);
  });
});
