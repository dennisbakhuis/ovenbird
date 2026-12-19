import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'mock scenarios');

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function english(page: Page): Promise<void> {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
}

async function frames(page: Page): Promise<void> {
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
}

/** Wait for the data the setup and problem facts come from, then for the page to paint it. */
function loaded(page: Page): Promise<unknown> {
  const done = (part: string) =>
    page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(part));
  return Promise.all([
    done('/api/v1/health'),
    done('/api/v1/config'),
    done('/api/v1/config/versions'),
    done('/api/v1/decisions/latest'),
  ]).then(() => frames(page));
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
      'it does not follow the weather until ovenbird sends again',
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
    await scenario(
      context,
      `alarms:critical.tag:p${Math.random().toString(36).slice(2, 10)}`,
      baseURL,
    );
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
    const ready = loaded(page);
    await page.goto('./#/status');
    await ready;
    await expect(page.locator('[data-problem="alarm:outlet_overshoot"]')).toBeVisible();
    await expect(page.getByTestId('problem-undo')).toHaveCount(0);
    await page.unrouteAll({ behavior: 'ignoreErrors' });
  });

  test('a mode problem is no hold: no release, no raw text, the mode alarm explains', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `alarms:none.tag:m${Math.random().toString(36).slice(2, 10)}`, baseURL);
    await english(page);
    await page.route('**/api/v1/decisions/latest', async (route) => {
      const response = await route.fetch();
      const body = await response.json();
      const since = new Date(Date.now() - 600_000).toISOString();
      body.control.alarms = [
        {
          code: 'mode_mismatch',
          severity: 'warning',
          message: 'Operating_Mode_State is 1, not heat',
          since,
          detail: {},
        },
      ];
      body.control.adapter = {
        ...body.control.adapter,
        hold: 'Operating_Mode_State is 1, not heat',
        hold_latched: false,
        hold_until: null,
      };
      await route.fulfill({ response, json: body });
    });
    await page.goto('./#/status');
    await expect(page.locator('[data-problem="alarm:mode_mismatch"]')).toBeVisible();
    await expect(page.getByTestId('problem-hold')).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Release hold' })).toHaveCount(0);
    await expect(
      page.locator('[data-problem="alarm:mode_mismatch"]').getByRole('heading', { level: 3 }),
    ).toContainText('Pump mode mismatch');
    await expect(page.getByTestId('status-headline')).not.toContainText('Operating_Mode_State');
    await expect(page.getByTestId('status-headline')).toHaveText('1 problem: Pump mode mismatch');
    await page.unrouteAll({ behavior: 'ignoreErrors' });
  });

  test('a rollback from the undo button completes and names the version it went back to', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(
      context,
      `alarms:critical.tag:u${Math.random().toString(36).slice(2, 10)}`,
      baseURL,
    );
    await english(page);
    await page.goto('./#/status');
    const card = page.locator('[data-problem="alarm:outlet_overshoot"]');
    await card.getByTestId('problem-undo').click();
    await page.getByTestId('rollback-comment').fill('undo from status');
    await page.getByTestId('rollback-confirm').click();
    await expect(page.getByTestId('rollback-dialog')).toBeHidden();
    await expect(page.getByTestId('status-undone')).toHaveText('Settings went back to version 11.');
    await expect(page.getByTestId('problem-undo')).toHaveCount(0);
  });

  test('a non-administrator sees undo and diagnostics disabled with the reason', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:critical', baseURL);
    await english(page);
    await page.route('**/api/v1/control/pause', (route) =>
      route.fulfill({ status: 403, json: { detail: 'forbidden' } }),
    );
    await page.goto('./#/status');
    const card = page.locator('[data-problem="alarm:outlet_overshoot"]');
    await expect(card.getByTestId('problem-undo')).toBeEnabled();
    await card.getByTestId('problem-pause').click();
    await expect(card.getByTestId('problem-undo')).toBeDisabled();
    await expect(card.getByTestId('problem-diagnostics')).toBeDisabled();
    await expect(card.getByTestId('problem-admin-only')).toHaveText(
      'Only an administrator can do this.',
    );
  });

  test('the headline is a heading under the page title and announces changes', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:critical', baseURL);
    await english(page);
    await page.goto('./#/status');
    await expect(page.getByRole('heading', { level: 2, name: /problem/ })).toBeVisible();
    await expect(
      page.getByRole('status').filter({ has: page.getByTestId('status-headline') }),
    ).toBeVisible();
    await expect(
      page.locator('[data-problem="alarm:outlet_overshoot"]').getByRole('heading', { level: 3 }),
    ).toBeVisible();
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

    await expect(page.getByTestId('problem-setup')).toHaveCount(0);
    await page.goto('./#/status');
    await expect(page.getByTestId('problem-setup')).toBeVisible();
    await page.goto('./#/setup');
    await page.getByTestId('setup-curve-ok').check();
    await expect(page.locator('[data-step="curve"]')).toHaveAttribute('data-state', 'done');
    const ready = loaded(page);
    await page.reload();
    await ready;
    await expect(page.locator('[data-step="curve"]')).toHaveAttribute('data-state', 'done');
    await page.goto('./#/status');
    await expect(page.getByTestId('status-headline')).toBeVisible();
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

  test('in Auto the track says ovenbird is in control, without a trial claim', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    const trial = page.waitForResponse((response) =>
      response.url().includes('/api/v1/trial/status'),
    );
    await page.goto('./#/setup');
    await trial;
    await frames(page);
    const current = page.locator('[data-phase][aria-current="step"]');
    await expect(current).toHaveCount(1);
    await expect(current).toHaveAttribute('data-phase', /^(trial|control)$/);
    await expect(page.locator('[data-phase="control"]')).not.toContainText('trial is done');
  });

  test('a failed trial status still reads as in control, not as a finished trial', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    await page.route('**/api/v1/trial/status', (route) =>
      route.fulfill({ status: 500, body: '{}' }),
    );
    await page.goto('./#/setup');
    await expect(page.getByTestId('setup-checklist-card')).toContainText('could not be loaded');
    await expect(page.locator('[data-phase][aria-current="step"]')).toHaveAttribute(
      'data-phase',
      'control',
    );
    await expect(page.locator('[data-phase="control"]')).not.toContainText('trial');
  });

  test('no setup card flashes while the configuration is still loading', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await english(page);
    await page.route(
      (url) => url.pathname.endsWith('/api/v1/config'),
      async (route) => {
        await new Promise((resolve) => setTimeout(resolve, 1500));
        await route.continue();
      },
    );
    await page.goto('./#/status');
    await expect(page.getByTestId('mode-card')).toHaveAttribute('data-mode', 'shadow');
    await expect(page.getByTestId('status-connections')).toBeVisible();
    await expect(page.getByTestId('problem-setup')).toHaveCount(0);
    await expect(page.getByTestId('problem-setup')).toBeVisible({ timeout: 10_000 });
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

test.describe('HeishaMon board card', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('a healthy wired board shows its numbers and the lifetime counters', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    await page.goto('./#/status');
    const card = page.getByTestId('heishamon-card');
    await expect(card).toBeVisible();
    await expect(card.getByTestId('heishamon-network')).toHaveText('Wired (no Wi-Fi)');
    await expect(card.getByTestId('heishamon-summary')).toContainText('v4.2.1');
    await expect(card.getByTestId('heishamon-reads')).toHaveAttribute('data-tone', 'good');
    await expect(card.getByTestId('heishamon-life')).toBeHidden();
    await card.getByTestId('heishamon-details').locator('summary').click();
    await expect(card.getByTestId('heishamon-life')).toContainText('5,120');
    await expect(card.getByTestId('heishamon-options')).toHaveCount(0);
  });

  test('heishamon:warn shows the failed reads, the alarms and the 30-day graphs', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'heishamon:warn', baseURL);
    await english(page);
    await page.goto('./#/status');
    const card = page.getByTestId('heishamon-card');
    await expect(card.getByTestId('heishamon-reads')).toHaveAttribute('data-tone', 'warn');
    await expect(card.getByTestId('heishamon-reads')).toContainText('9.4 %');
    await card.getByTestId('heishamon-details').locator('summary').click();
    await expect(card.getByTestId('heishamon-kinds')).toContainText('Bad checksum');
    await expect(card.getByTestId('heishamon-lwt')).toContainText('Today 2');
    await expect(page.locator('[data-problem="alarm:heishamon_read_errors"]')).toBeVisible();
    await expect(page.locator('[data-problem="alarm:heishamon_reconnects"]')).toBeVisible();
    await expect(card.getByTestId('heishamon-graphs').locator('svg').first()).toBeVisible();
    await expect(card.getByTestId('heishamon-graphs')).not.toContainText('°C');
  });

  test('before the first statistics the card says so', async ({ page, context, baseURL }) => {
    await scenario(context, 'heishamon:unknown', baseURL);
    await english(page);
    await page.goto('./#/status');
    await expect(page.getByTestId('heishamon-waiting')).toBeVisible();
  });

  test('expert view lists the board options; an unreachable board is explained', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'alarms:none', baseURL);
    await english(page);
    await page.addInitScript(() => localStorage.setItem('ovenbird.expert', 'on'));
    await page.goto('./#/status');
    await page.getByTestId('heishamon-details').locator('summary').click();
    const options = page.getByTestId('heishamon-options');
    await expect(options).toContainText('Listen only');
    await expect(options).toContainText('OpenTherm');
    await context.clearCookies();
    await scenario(context, 'heishamon:unknown.alarms:none', baseURL);
    await page.reload();
    await expect(page.getByTestId('heishamon-options-error')).toContainText('could not be reached');
  });
});

test.describe('HeishaMon board card on a phone', () => {
  test.use({ viewport: { width: 400, height: 860 } });

  test('the card fits', async ({ page, context, baseURL }) => {
    await scenario(context, 'heishamon:warn', baseURL);
    await english(page);
    await page.goto('./#/status');
    await expect(page.getByTestId('heishamon-card')).toBeVisible();
    await noHorizontalScroll(page);
  });
});
