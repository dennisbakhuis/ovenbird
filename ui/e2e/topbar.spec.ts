import { expect, test } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { settled } from './settle';

test.skip(Boolean(process.env['BASE_URL']), 'mock scenarios');

for (const width of [960, 1000, 1100, 1280]) {
  for (const drawer of [false, true]) {
    test(`no top nav label is clipped at ${width} px, help drawer ${drawer ? 'open' : 'closed'}`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
      await page.goto('./#/home');
      await expect(page.getByTestId('top-nav')).toBeVisible();
      if (drawer) {
        await page.getByTestId('help-button').click();
        await expect(page.locator('html.help-docked')).toHaveCount(1);
      }
      const clipped = await page.getByTestId('top-nav').evaluate((nav) =>
        [...nav.querySelectorAll('a')]
          .filter((link) => {
            const label = link.querySelector<HTMLElement>('.nav-label');
            if (!label || getComputedStyle(label).position === 'absolute') return false;
            return (
              label.scrollWidth > label.clientWidth ||
              link.scrollWidth > link.clientWidth ||
              link.getBoundingClientRect().right > nav.getBoundingClientRect().right + 0.5
            );
          })
          .map((link) => link.textContent?.trim()),
      );
      expect(clipped).toEqual([]);
    });
  }
}

const SHOTS = process.env['TOPBAR_SHOTS'] ?? 'e2e/shots';
mkdirSync(SHOTS, { recursive: true });

for (const lang of ['en', 'nl'] as const) {
  test(`the version sits next to the logo on desktop ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 900 });
    await page.addInitScript((l) => localStorage.setItem('ovenbird.language', l), lang);
    await page.goto('./#/home');
    const version = page.getByTestId('app-version');
    await expect(version).toHaveText(/^v\d+\.\d+\.\d+/);
    await settled(page);
    const box = await page.getByTestId('topbar').locator('.brand').boundingBox();
    const label = await version.boundingBox();
    expect(box && label && label.x >= box.x + box.width - 1).toBe(true);
    expect(
      box && label && Math.abs(label.y + label.height / 2 - (box.y + box.height / 2)),
    ).toBeLessThan(6);
    const shift = await page.evaluate(() => {
      const nav = document.querySelector('[data-testid="top-nav"]')!;
      const link = document.querySelector<HTMLElement>('[data-testid="app-version"]')!;
      const before = nav.getBoundingClientRect().left;
      link.style.display = 'none';
      const after = nav.getBoundingClientRect().left;
      link.style.display = '';
      return before - after;
    });
    expect(shift).toBe(0);
    await settled(page);
    await page
      .getByTestId('topbar')
      .screenshot({ path: join(SHOTS, `topbar-version-${lang}-1400.png`) });
    await version.click();
    await expect(page).toHaveURL(/#\/advanced\/health$/);
    await expect(page.getByTestId('about-card')).toBeVisible();
  });

  test(`the version heads the More page on the phone ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 400, height: 860 });
    await page.addInitScript((l) => localStorage.setItem('ovenbird.language', l), lang);
    await page.goto('./#/more');
    await expect(page.getByTestId('app-version')).toBeHidden();
    const version = page.getByTestId('more-version');
    await expect(version).toHaveText(/^ovenbird\s*v\d+\.\d+\.\d+/);
    await settled(page);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
    const shift = await page.evaluate(() => {
      const links = document.querySelector('[data-testid="more-links"]')!;
      const link = document.querySelector<HTMLElement>('[data-testid="more-version"]')!;
      const before = links.getBoundingClientRect().top;
      link.style.display = 'none';
      const after = links.getBoundingClientRect().top;
      link.style.display = '';
      return before - after;
    });
    expect(shift).toBe(0);
    await settled(page);
    await page.screenshot({ path: join(SHOTS, `more-version-${lang}-400.png`) });
    await version.click();
    await expect(page).toHaveURL(/#\/advanced\/health$/);
    await expect(page.getByTestId('about-card')).toBeVisible();
  });
}

test.describe('navigation', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
  });

  const MOVED = [
    [
      '#/setpoint?range=6&at=2026-11-08T01:00:00Z',
      /#\/insights\/why\?range=6&at=2026-11-08T01%3A00%3A00Z$/,
    ],
    ['#/activity/holds', /#\/status\/holds$/],
    ['#/system/trial', /#\/advanced\/golive$/],
    ['#/signals', /#\/advanced\/signals$/],
    ['#/system', /#\/status$/],
  ] as const;

  for (const [from, to] of MOVED) {
    test(`the old ${from} opens its new place`, async ({ page }) => {
      await page.setViewportSize({ width: 1400, height: 1000 });
      await page.goto(`./${from}`);
      await expect(page).toHaveURL(to);
      await expect(page.locator('main h1').first()).toBeAttached();
    });
  }

  test('an old hash keeps its query and the Why tab reads it', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/home');
    const response = await page.request.get('api/v1/decisions?limit=5');
    const body = (await response.json()) as { decisions: { at: string }[] };
    const at = body.decisions[Math.max(0, body.decisions.length - 3)]?.at ?? '';
    await page.evaluate((value) => (window.location.hash = value), `#/setpoint?at=${at}`);
    await expect(page).toHaveURL(/#\/insights\/why\?at=/);
    expect(new URL(page.url()).hash).toBe(`#/insights/why?at=${encodeURIComponent(at)}`);
    await expect(page.getByTestId('setpoint-now')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Back to now' }).first()).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(/#\/home$/);
  });

  test('the wide top bar holds the four areas and marks the current one', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/insights/why');
    const nav = page.getByTestId('top-nav');
    await expect(nav.locator('.nav-label')).toHaveText(['Home', 'Insights', 'Status', 'Settings']);
    await expect(page.getByTestId('nav-advanced')).toHaveCount(0);
    await expect(page.getByTestId('nav-activity')).toHaveCount(0);
    await expect(page.getByTestId('nav-system')).toHaveCount(0);
    await expect(page.getByTestId('nav-insights')).toHaveAttribute('aria-current', 'page');
    await page.getByTestId('nav-status').click();
    await expect(page).toHaveURL(/#\/status$/);
    await expect(page.getByTestId('mode-card')).toBeVisible();
    await page.goto('./#/status/holds');
    await expect(page.getByTestId('nav-status')).toHaveAttribute('aria-current', 'page');
    const tabs = page.getByRole('navigation', { name: 'Status sections' });
    await expect(tabs.getByRole('link')).toHaveText([/Alarms/, /Holds/]);
    await page.goto('./#/status/audit');
    await expect(tabs.getByRole('link')).toHaveText([/Alarms/, /Holds/, /Audit/]);
    await expect(page.getByTestId('audit-card')).toBeVisible();
    await page.getByTestId('strip-sentence').or(page.getByTestId('strip-hold')).click();
    await expect(page).toHaveURL(/#\/status(\/holds)?$/);
  });

  test('the phone bottom bar has five areas and More holds the rest', async ({ page }) => {
    await page.setViewportSize({ width: 400, height: 860 });
    await page.goto('./#/home');
    const bottom = page.getByTestId('bottom-nav');
    await expect(bottom.locator('a .label')).toHaveText([
      'Home',
      'Insights',
      'Status',
      'Settings',
      'More',
    ]);
    await page.getByTestId('bottom-more').click();
    await expect(page).toHaveURL(/#\/more$/);
    await expect(page.getByTestId('bottom-more')).toHaveAttribute('aria-current', 'page');
    await expect(page.getByTestId('more-setup')).toBeVisible();
    await expect(page.getByTestId('more-about')).toHaveAttribute('href', '#/advanced/health');
    await expect(page.getByTestId('more-advanced')).toHaveCount(0);
    await expect(page.getByTestId('more-signals')).toHaveCount(0);
    await page.getByTestId('more-help').click();
    await expect(page.getByTestId('help-drawer')).toBeVisible();
    await page.getByTestId('help-close').click();
    await page.getByTestId('more-setup').click();
    await expect(page.getByTestId('setup-checklist-card')).toBeVisible();
    await expect(page.getByTestId('bottom-more')).toHaveAttribute('aria-current', 'page');
    await page.getByTestId('bottom-status').click();
    await expect(page.getByTestId('bottom-status')).toHaveAttribute('aria-current', 'page');
  });

  test('expert view shows Advanced and the expert tabs, per device', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/status');
    const tabs = page.getByRole('navigation', { name: 'Status sections' });
    await expect(tabs.getByRole('link', { name: /Commands/ })).toHaveCount(0);
    await page.goto('./#/settings/app');
    const expert = page.getByTestId('expert-view');
    await expect(expert).not.toBeChecked();
    await expert.locator('xpath=..').click();
    await expect(expert).toBeChecked();
    await expect(page.getByTestId('nav-advanced')).toBeVisible();
    await page.goto('./#/status');
    await expect(tabs.getByRole('link', { name: /Commands/ })).toBeVisible();
    await expect(tabs.getByRole('link', { name: /Audit/ })).toBeVisible();
    await page.getByTestId('nav-advanced').click();
    await expect(page).toHaveURL(/#\/advanced$/);
    await expect(page.getByTestId('trial-checklist-card')).toBeVisible();
    await expect(page.getByTestId('nav-advanced')).toHaveAttribute('aria-current', 'page');
    await page.reload();
    await expect(page.getByTestId('nav-advanced')).toBeVisible();

    await page.setViewportSize({ width: 400, height: 860 });
    await page.goto('./#/more');
    const advanced = page.getByTestId('more-advanced');
    await expect(advanced.getByRole('link')).toHaveCount(7);
    await page.getByTestId('more-advanced-signals').click();
    await expect(page).toHaveURL(/#\/advanced\/signals$/);
    await expect(page.getByTestId('signals-table')).toBeVisible();
    await expect(page.getByTestId('bottom-more')).toHaveAttribute('aria-current', 'page');

    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/settings/app');
    await page.getByTestId('expert-view').locator('xpath=..').click();
    await expect(page.getByTestId('expert-view')).not.toBeChecked();
    await page.goto('./#/advanced/signals');
    await expect(page.getByTestId('nav-advanced')).toHaveAttribute('aria-current', 'page');
    await page.getByTestId('nav-home').click();
    await expect(page.getByTestId('nav-advanced')).toHaveCount(0);
  });

  test('an Advanced page reached by link marks Advanced even without expert view', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/advanced/health');
    await expect(page.getByTestId('nav-advanced')).toHaveAttribute('aria-current', 'page');
    await page.goto('./#/setup');
    await expect(page.getByTestId('setup-checklist-card')).toBeVisible();
    await expect(page.getByTestId('nav-advanced')).toHaveCount(0);
    await expect(page.getByTestId('top-nav').locator('[aria-current="page"]')).toHaveCount(0);
  });

  test('the setup guide opens from the settings overview on a wide screen', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/settings');
    await page.getByTestId('overview-setup').click();
    await expect(page).toHaveURL(/#\/setup$/);
    await expect(page.getByTestId('setup-checklist-card')).toBeVisible();
  });

  test('a phone keeps the Status tab in view, by deep link and by tapping a tab', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 400, height: 860 });
    await page.goto('./#/status/holds');
    await expect(page.getByTestId('holds-current')).toBeInViewport();

    await page.goto('./#/home');
    await page.getByTestId('bottom-status').click();
    await expect(page.getByTestId('alarms-active')).toBeAttached();
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
    const tabs = page.getByRole('navigation', { name: 'Status sections' });
    await tabs.scrollIntoViewIfNeeded();
    await tabs.getByRole('link', { name: /Holds/ }).click();
    await expect(page).toHaveURL(/#\/status\/holds$/);
    await expect(page.getByTestId('holds-current')).toBeInViewport();
    expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(0);
  });

  test('the Energy tab says so when the service has no insight figures', async ({ page }) => {
    await page.route('**/api/v1/insight/daily**', (route) =>
      route.fulfill({ status: 404, body: '{}' }),
    );
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/insights');
    await expect(page.getByTestId('insights-energy-missing')).toHaveText(
      'Energy figures are not available from this service.',
    );
    await expect(page.getByTestId('insight-card')).toHaveCount(0);
    await expect(page.getByTestId('insight-week')).toHaveCount(0);
    await expect(page.locator('[data-help="insights.daily"]')).toHaveCount(0);
  });
});

test.describe('setup card on Status', () => {
  test('shows while the controller is not in Auto and a required step is open', async ({
    page,
    context,
    baseURL,
  }) => {
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    const own = `tag:s${Math.random().toString(36).slice(2, 10)}`;
    const url = baseURL ?? 'http://127.0.0.1';
    await context.addCookies([{ name: 'ovenbird_mock', value: own, url }]);
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/status');
    await expect(page.getByTestId('mode-card')).toHaveAttribute('data-mode', 'auto');
    await expect(page.getByTestId('problem-setup')).toHaveCount(0);
    await context.addCookies([{ name: 'ovenbird_mock', value: `${own}.mode:shadow`, url }]);
    await page.reload();
    await expect(page.getByTestId('mode-card')).toHaveAttribute('data-mode', 'shadow');
    const link = page.getByTestId('problem-setup-continue');
    await expect(link).toHaveText(/Setup \d\/8: continue/, { timeout: 15_000 });
    await link.click();
    await expect(page).toHaveURL(/#\/setup$/);
  });
});

test.describe('colour scheme switch', () => {
  test.use({ colorScheme: 'dark' });

  test('one tap moves automatic → light → dark → automatic and is remembered', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    await page.goto('./#/home');
    const button = page.getByTestId('theme-button');
    const html = page.locator('html');
    await expect(button).toHaveAttribute('data-theme-choice', 'auto');
    await expect(button).toHaveAccessibleName('Colour scheme: automatic. Switch to light');
    await expect(html).toHaveAttribute('data-theme', 'dark');

    await button.click();
    await expect(button).toHaveAttribute('data-theme-choice', 'light');
    await expect(html).toHaveAttribute('data-theme', 'light');
    await expect(page.getByTestId('theme-announce')).toHaveText('Colour scheme: light');

    await button.click();
    await expect(button).toHaveAttribute('data-theme-choice', 'dark');
    await expect(html).toHaveAttribute('data-theme', 'dark');

    await page.reload();
    await expect(page.getByTestId('theme-button')).toHaveAttribute('data-theme-choice', 'dark');
    await expect(html).toHaveAttribute('data-theme', 'dark');

    await page.getByTestId('theme-button').click();
    await expect(page.getByTestId('theme-button')).toHaveAttribute('data-theme-choice', 'auto');
    await expect(html).toHaveAttribute('data-theme', 'dark');
  });

  test('the switch sits in the top bar on the phone too', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 800 });
    await page.goto('./#/home');
    const box = await page.getByTestId('theme-button').boundingBox();
    expect(box?.width ?? 0).toBeGreaterThanOrEqual(24);
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  });
});
