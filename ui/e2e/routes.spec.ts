import { expect, test, type ConsoleMessage, type Page } from '@playwright/test';
import { settled } from './settle';
import { allowedHeight } from './budget';
import { mkdirSync } from 'node:fs';

const SHOTS = 'e2e/shots';

const OPTIONAL_ENDPOINT =
  /\/api\/v1\/(config|audit|weather|pump|insight|decisions\/series|shadow|trial|notifications|system|diagnostics|history|export|replay|control\/(pause|resume|snapshot|release))/;

interface RouteSpec {
  name: string;
  hash: string | ((page: Page) => Promise<string>);
  landmarks: string[];
}

const ROUTES: RouteSpec[] = [
  {
    name: 'home',
    hash: '#/home',
    landmarks: ['home-verdict', 'room-hero', 'home-actions', 'home-chart', 'home-energy'],
  },
  { name: 'insights', hash: '#/insights', landmarks: ['energy-summary', 'insight-card'] },
  {
    name: 'insights-why',
    hash: '#/insights/why',
    landmarks: ['setpoint-now', 'setpoint-inputs', 'setpoint-history', 'setpoint-table-card'],
  },
  {
    name: 'insights-why-tick',
    hash: async (page) => {
      const response = await page.request.get('api/v1/decisions?limit=5');
      const body = (await response.json()) as { decisions: { at: string }[] };
      const pick = body.decisions[Math.max(0, body.decisions.length - 3)];
      return `#/insights/why?range=6&at=${encodeURIComponent(pick?.at ?? '')}`;
    },
    landmarks: ['setpoint-now', 'setpoint-history'],
  },
  {
    name: 'status',
    hash: '#/status',
    landmarks: [
      'status-headline',
      'status-connections',
      'mode-card',
      'alarms-active',
      'alarms-monitors',
      'alarms-journal',
    ],
  },
  {
    name: 'status-holds',
    hash: '#/status/holds',
    landmarks: ['holds-current', 'holds-incidents'],
  },
  {
    name: 'status-commands',
    hash: '#/status/commands',
    landmarks: ['commands-budget', 'commands-journal'],
  },
  { name: 'status-audit', hash: '#/status/audit', landmarks: ['audit-card'] },
  {
    name: 'advanced-health',
    hash: '#/advanced/health',
    landmarks: ['health-card', 'notify-card', 'safety-net-card', 'about-card'],
  },
  {
    name: 'insights-weather',
    hash: '#/insights/weather',
    landmarks: ['weather-now', 'weather-chart'],
  },
  {
    name: 'settings',
    hash: '#/settings',
    landmarks: ['settings-overview', 'settings-search-input', 'overview-features'],
  },
  {
    name: 'settings-comfort',
    hash: '#/settings/comfort',
    landmarks: ['field-control_comfort_c', 'feature-boost', 'feature-away', 'feature-summer'],
  },
  {
    name: 'settings-quiet',
    hash: '#/settings/quiet',
    landmarks: ['feature-quiet', 'quiet-editor'],
  },
  {
    name: 'settings-stove',
    hash: '#/settings/stove',
    landmarks: ['stove-status', 'feature-stove'],
  },
  {
    name: 'settings-alerts',
    hash: '#/settings/alerts',
    landmarks: [
      'notify-telegram-card',
      'notify-home_assistant-card',
      'notify-what',
      'notify-card',
      'alerts-monitors',
    ],
  },
  {
    name: 'settings-heating',
    hash: '#/settings/heating',
    landmarks: ['preset-diff', 'curve-editor', 'curve-table', 'feature-room_feedback'],
  },
  {
    name: 'settings-sensors',
    hash: '#/settings/sensors',
    landmarks: ['room-sensor-card', 'room-status', 'mqtt-inputs-card', 'ha-sensors'],
  },
  {
    name: 'settings-protection',
    hash: '#/settings/protection',
    landmarks: ['protection-banner', 'group-limits', 'feature-pump_duty'],
  },
  { name: 'settings-connections', hash: '#/settings/connections', landmarks: ['ha-card'] },
  { name: 'settings-app', hash: '#/settings/app', landmarks: ['app-prefs', 'app-links'] },
  { name: 'insights-pump', hash: '#/insights/pump', landmarks: ['pump-live', 'pump-stats'] },
  { name: 'more', hash: '#/more', landmarks: ['more-links', 'more-setup', 'more-about'] },
  {
    name: 'setup',
    hash: '#/setup',
    landmarks: ['setup-lead', 'setup-steps', 'setup-phases', 'setup-checklist-card'],
  },
  { name: 'advanced-signals', hash: '#/advanced/signals', landmarks: ['signals-table'] },
  {
    name: 'advanced-shadow',
    hash: '#/advanced/shadow',
    landmarks: ['shadow-page', 'shadow-range', 'shadow-summary', 'shadow-chart', 'shadow-episodes'],
  },
  {
    name: 'advanced-golive',
    hash: '#/advanced/golive',
    landmarks: [
      'trial-checklist-card',
      'trial-criteria-card',
      'trial-runs-card',
      'trial-release-card',
    ],
  },
  {
    name: 'insights-house',
    hash: '#/insights/house',
    landmarks: ['house-page', 'house-loss-now', 'house-facts-input'],
  },
  {
    name: 'settings-house',
    hash: '#/settings/house',
    landmarks: ['house-section', 'weather-location'],
  },
  {
    name: 'advanced-data',
    hash: '#/advanced/data',
    landmarks: ['storage-card', 'storage-resolutions', 'export-card', 'export-estimate'],
  },
  {
    name: 'settings-data',
    hash: '#/settings/data',
    landmarks: ['data-section', 'export-import', 'locked-table'],
  },
  {
    name: 'advanced-replay',
    hash: '#/advanced/replay',
    landmarks: ['replay-page', 'replay-no-claims', 'replay-coverage', 'replay-run'],
  },
];

const PHONE_BUDGET: Record<string, number> = {
  home: 1960,
  'insights-why': 2600,
  'insights-weather': 1600,
  'insights-pump': 2500,
  status: 4500,
  'status-holds': 3400,
  'status-commands': 3800,
  'status-audit': 3350,
  setup: 2900,
  'advanced-signals': 1600,
  'settings-comfort': 3000,
  'settings-alerts': 4000,
  'settings-heating': 4500,
  'settings-sensors': 3000,
  'settings-protection': 3600,
  'settings-house': 4000,
  'settings-data': 4000,
  'advanced-data': 3600,
};
const DEFAULT_PHONE_BUDGET = 2500;

const VIEWPORTS = [
  { label: 'desktop', width: 1400, height: 1000 },
  { label: 'phone', width: 400, height: 860 },
] as const;

const SCHEMES = ['light', 'dark'] as const;

function isIgnorable(message: ConsoleMessage): boolean {
  if (message.type() !== 'error') return true;
  const text = message.text();
  const url = message.location().url;
  return /status of (404|405)/.test(text) && OPTIONAL_ENDPOINT.test(url);
}

mkdirSync(SHOTS, { recursive: true });

for (const viewport of VIEWPORTS) {
  for (const scheme of SCHEMES) {
    test.describe(`${viewport.label} ${scheme}`, () => {
      test.use({
        viewport: { width: viewport.width, height: viewport.height },
        colorScheme: scheme,
      });

      for (const route of ROUTES) {
        test(`${route.name}`, async ({ page }) => {
          const problems: string[] = [];
          page.on('console', (message) => {
            if (!isIgnorable(message)) problems.push(`${message.type()}: ${message.text()}`);
          });
          page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`));

          await page.goto('./');
          const hash = typeof route.hash === 'string' ? route.hash : await route.hash(page);
          await page.evaluate((value) => (window.location.hash = value), hash);

          await expect(page.getByTestId('status-strip')).toBeVisible();
          await expect(page.getByTestId('mode-chip')).toContainText(
            /Auto|Shadow|Switched off|Off|Manual/,
          );
          for (const landmark of route.landmarks) {
            const target = page.getByTestId(landmark);
            await expect(
              process.env['BASE_URL'] ? target.or(page.getByTestId('unavailable')).first() : target,
            ).toBeVisible();
          }
          await expect(page.locator('main h1').first()).toBeAttached();

          if (route.name === 'home') {
            await expect(page.getByTestId('room-value')).toContainText(/\d/);
            await expect(page.getByTestId('waterfall')).toHaveCount(0);
            await expect(page.getByTestId('home-chart').getByTestId('time-chart')).toBeVisible();
          }
          if (route.name.startsWith('insights-why')) {
            await expect(page.getByTestId('reason-sentence')).toBeVisible();
            await expect(page.getByTestId('waterfall').first()).toBeVisible();
            await expect(
              page.getByTestId('setpoint-history').getByTestId('time-chart'),
            ).toBeVisible();
            await expect(page.getByTestId('reason-strip')).toBeVisible();
          }
          if (route.name === 'insights-why') {
            await expect(
              page.getByTestId('decision-table').locator('tbody tr').first(),
            ).toBeVisible();
          }
          if (route.name === 'status-audit') {
            await expect(
              page
                .getByTestId('audit-table')
                .or(page.getByTestId('audit-missing'))
                .or(page.getByTestId('audit-forbidden')),
            ).toBeVisible();
          }

          const bottom = page.getByTestId('bottom-nav');
          const top = page.getByTestId('top-nav');
          if (viewport.width <= 640) {
            await expect(bottom).toBeVisible();
            await expect(top).toBeHidden();
          } else {
            await expect(bottom).toBeHidden();
            await expect(top).toBeVisible();
          }

          if (viewport.width <= 640) {
            const strip = await page.getByTestId('topbar').boundingBox();
            expect(strip?.height ?? 0, 'status strip is one row').toBeLessThanOrEqual(60);
          }

          await settled(page);
          const overflow = await page.evaluate(() => ({
            scroll: document.documentElement.scrollWidth,
            inner: window.innerWidth,
          }));
          expect(overflow.scroll, 'horizontal overflow').toBeLessThanOrEqual(overflow.inner);

          const unreadable = await page.evaluate(() => {
            const channels = (value: string): number[] | null => {
              const rgb = value.match(/^rgba?\(([^)]+)\)$/);
              if (rgb?.[1]) {
                const parts = rgb[1]
                  .split(/[\s,/]+/)
                  .filter(Boolean)
                  .map(Number);
                return [parts[0] ?? 0, parts[1] ?? 0, parts[2] ?? 0, parts[3] ?? 1];
              }
              const srgb = value.match(/^color\(srgb ([^)]+)\)$/);
              if (srgb?.[1]) {
                const parts = srgb[1]
                  .split(/[\s/]+/)
                  .filter(Boolean)
                  .map(Number);
                return [
                  (parts[0] ?? 0) * 255,
                  (parts[1] ?? 0) * 255,
                  (parts[2] ?? 0) * 255,
                  parts[3] ?? 1,
                ];
              }
              return null;
            };
            const luminance = (c: number[]) => {
              const [r, g, b] = c.slice(0, 3).map((v) => {
                const s = v / 255;
                return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
              });
              return 0.2126 * (r ?? 0) + 0.7152 * (g ?? 0) + 0.0722 * (b ?? 0);
            };
            const ground = (element: Element): number[] | null => {
              for (let node: Element | null = element; node; node = node.parentElement) {
                const fill = channels(getComputedStyle(node).backgroundColor);
                if (fill && fill[3] === 1) return fill;
              }
              return channels(getComputedStyle(document.body).backgroundColor);
            };
            return [...document.querySelectorAll<HTMLElement>('.btn')]
              .filter((button) => {
                const box = button.getBoundingClientRect();
                return (
                  box.width > 0 &&
                  box.height > 0 &&
                  (button.textContent ?? '').trim() !== '' &&
                  !button.matches(':disabled, [aria-disabled="true"]')
                );
              })
              .flatMap((button) => {
                const text = channels(getComputedStyle(button).color);
                const back = ground(button);
                if (!text || !back) return [];
                const [light, dark] = [luminance(text), luminance(back)].sort((a, b) => b - a);
                const ratio = ((light ?? 0) + 0.05) / ((dark ?? 0) + 0.05);
                return ratio < 4.5
                  ? [`${(button.textContent ?? '').trim().slice(0, 40)}: ${ratio.toFixed(2)}`]
                  : [];
              });
          });
          expect(unreadable, 'button text contrast').toEqual([]);

          if (viewport.width <= 640) {
            const budget = PHONE_BUDGET[route.name] ?? DEFAULT_PHONE_BUDGET;
            const height = await page.evaluate(() => document.documentElement.scrollHeight);
            expect(height, `phone page height of ${route.name}`).toBeLessThanOrEqual(
              allowedHeight(budget),
            );
          }

          await page.screenshot({
            path: `${SHOTS}/${route.name}-${viewport.label}-${scheme}.png`,
            fullPage: true,
          });
          expect(problems).toEqual([]);
        });
      }
    });
  }
}

test.describe('Dutch phone heights', () => {
  test.skip(Boolean(process.env['BASE_URL']), 'budgets are measured on the default mock');
  test.use({ viewport: { width: 400, height: 860 } });

  const DUTCH = { home: '#/home', 'insights-pump': '#/insights/pump' } as const;
  for (const name of ['home', 'insights-pump'] as const) {
    test(`${name} stays within its budget in Dutch`, async ({ page }) => {
      await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'nl'));
      await page.goto(`./${DUTCH[name]}`);
      await expect(page.locator('html')).toHaveAttribute('lang', 'nl');
      await expect(
        page.getByTestId(name === 'home' ? 'home-chart' : 'pump-settings'),
      ).toBeVisible();
      await settled(page);
      const height = await page.evaluate(() => document.documentElement.scrollHeight);
      expect(height, `Dutch phone height of ${name}`).toBeLessThanOrEqual(
        allowedHeight(PHONE_BUDGET[name] ?? 0),
      );
    });
  }
});

test.describe('shell', () => {
  test.skip(Boolean(process.env['BASE_URL']), 'shell interactions run against the mock only');

  test('strip pills link to Status and the mode chip opens its sheet', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/home');
    await expect(page.getByTestId('alarm-count')).toHaveAttribute('href', '#/status');
    await expect(page.getByTestId('strip-hold')).toHaveAttribute('href', '#/status/holds');
    await expect(page.getByTestId('config-version')).toHaveCount(0);
    await page.getByTestId('mode-chip').click();
    await expect(page.getByTestId('mode-sheet')).toBeVisible();
    await expect(page.getByTestId('config-version')).toHaveAttribute('href', '#/settings/data');
    await expect(page.getByTestId('pause')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('mode-sheet')).toBeHidden();
    await expect(page.getByTestId('mode-chip')).toBeFocused();
    await page.getByTestId('strip-hold').click();
    await expect(page).toHaveURL(/#\/status\/holds$/);
  });

  test('This device switches theme and language at once, by keyboard too', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.emulateMedia({ colorScheme: 'light' });
    await page.goto('./#/settings/app');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await expect(page.getByTestId('app-prefs')).toBeVisible();
    await page.getByTestId('theme-dark').focus();
    await page.keyboard.press('Space');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.getByTestId('language-nl').check();
    await expect(page.getByTestId('top-nav')).toContainText('Thuis');
    await expect(page.getByTestId('app-prefs')).toContainText('Taal');
    await expect(page.getByTestId('app-setup')).toHaveAttribute('href', '#/setup');
    await expect(page.getByTestId('app-about')).toHaveAttribute('href', '#/advanced/health');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await expect(page.getByTestId('top-nav')).toContainText('Thuis');
    await page.getByTestId('theme-auto').check();
    await page.getByTestId('language-auto').check();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await expect(page.getByTestId('top-nav')).toContainText('Home');
    await page.getByTestId('expert-view').locator('xpath=..').click();
    await expect(page.getByTestId('expert-view')).toBeChecked();
    await page.goto('./#/settings/comfort');
    await expect(page.getByTestId('field-key-control_comfort_c')).toContainText(
      'control_comfort_c',
    );
  });

  test('a new page starts at the top and a sheet locks the page scroll', async ({ page }) => {
    await page.setViewportSize({ width: 400, height: 860 });
    await page.goto('./#/home');
    await expect(page.getByTestId('home-chart').getByTestId('time-chart')).toBeVisible();
    await expect(page.getByTestId('home-verdict')).toBeVisible();
    await expect
      .poll(() =>
        page.evaluate(() => {
          window.scrollTo(0, document.documentElement.scrollHeight);
          return window.scrollY;
        }),
      )
      .toBeGreaterThan(800);
    await page.getByTestId('bottom-insights').click();
    await expect(page.getByTestId('insight-card')).toBeVisible();
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
    await page.getByTestId('mode-chip').click();
    await expect(page.getByTestId('mode-sheet')).toHaveAttribute('aria-modal', 'true');
    expect(await page.evaluate(() => document.documentElement.style.overflow)).toBe('hidden');
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('mode-sheet')).toBeHidden();
    await expect.poll(() => page.evaluate(() => document.documentElement.style.overflow)).toBe('');
  });

  test('pages follow the service clock when it runs behind the browser', async ({
    page,
    context,
    baseURL,
  }) => {
    await context.addCookies([
      { name: 'ovenbird_mock', value: 'clock:behind', url: baseURL ?? 'http://127.0.0.1' },
    ]);
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/home');
    const chart = page.getByTestId('home-chart');
    await expect(chart.getByTestId('time-chart')).toBeVisible();
    await expect(chart.getByTestId('home-chart-empty')).toHaveCount(0);
    await expect(page.getByTestId('home-energy')).not.toContainText(/Energy today\s*0\s*kWh/);
    await page.goto('./#/insights/pump');
    await expect(page.getByTestId('pump-live')).toBeVisible();
    await expect(page.locator('[data-testid=time-chart]').first()).toBeVisible();
    await expect(page.getByTestId('flow-empty')).toHaveCount(0);
    await page.goto('./#/status');
    await expect(page.getByTestId('activity-timeline')).toBeVisible();
    await expect(page.getByTestId('strip-hold')).toContainText(/until (today|tomorrow) \d/);
  });

  test('a critical alarm comes with its monitor tripped above the limit', async ({
    page,
    context,
    baseURL,
  }) => {
    test.skip(Boolean(process.env['BASE_URL']), 'mock scenario');
    await context.addCookies([
      { name: 'ovenbird_mock', value: 'alarms:critical', url: baseURL ?? 'http://127.0.0.1' },
    ]);
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/status');
    const monitor = page
      .getByTestId('monitor-table')
      .locator('li')
      .filter({ hasText: 'Outlet too hot' });
    await expect(monitor).toHaveAttribute('data-status', 'active');
    await expect(monitor).toContainText('48.2');
    await expect(monitor).toContainText('45');
  });

  test('Energy and Pump count the same compressor starts today', async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 1000 });
    await page.goto('./#/insights');
    await page.getByTestId('energy-range-today').click();
    await page.getByTestId('energy-wear').locator('summary').click();
    const energyValue = page.getByTestId('wear-starts').locator('.value');
    await expect(energyValue).toHaveText(/^\d+$/);
    const home = await energyValue.textContent();
    await page.goto('./#/insights/pump');
    await expect(page.getByTestId('pump-stats-title')).toHaveText('Today, since 00:00');
    await expect(page.getByTestId('pump-starts').locator('.value')).toHaveText(home ?? '');
    await expect(page.getByTestId('loop-runs')).toContainText(`${home} starts today`);
  });

  for (const language of ['en', 'nl'] as const) {
    test(`the top navigation fits at tablet widths, ${language}`, async ({ page }) => {
      await page.addInitScript(
        (value) => localStorage.setItem('ovenbird.language', value),
        language,
      );
      for (const width of [641, 700, 780, 860, 1000]) {
        await page.setViewportSize({ width, height: 900 });
        await page.goto('./#/insights/house');
        const nav = page.getByTestId('top-nav');
        await expect(nav).toBeVisible();
        const fit = await nav.evaluate((element) => {
          const list = element.querySelector('ul') as HTMLElement;
          const box = element.getBoundingClientRect();
          const links = [...element.querySelectorAll('a')].map((a) => a.getBoundingClientRect());
          return {
            clipped: list.scrollWidth - list.clientWidth,
            beyond: Math.max(...links.map((r) => r.right)) - box.right,
          };
        });
        expect(fit.clipped, `nav clipped at ${width} px`).toBeLessThanOrEqual(0);
        expect(fit.beyond, `nav link beyond the bar at ${width} px`).toBeLessThanOrEqual(0.5);
        const active = nav.locator('a[aria-current="page"] .nav-label');
        expect((await active.boundingBox())?.width ?? 0, 'active label shown').toBeGreaterThan(20);
        const strip = await page.getByTestId('status-strip').boundingBox();
        expect(strip?.height ?? 0, `status strip is one row at ${width} px`).toBeLessThanOrEqual(
          48,
        );
      }
    });
  }

  for (const viewport of VIEWPORTS) {
    for (const scheme of SCHEMES) {
      test(`framed in Home Assistant, ${viewport.label} ${scheme}`, async ({ page }) => {
        await page.setViewportSize({ width: viewport.width, height: viewport.height });
        await page.emulateMedia({ colorScheme: scheme });
        await page.goto('./__frame?route=home');
        const frame = page.frameLocator('[data-testid=ingress-frame]');
        await expect(frame.getByTestId('room-hero')).toBeVisible();
        await expect(frame.locator('html')).toHaveAttribute('data-framed', '');
        await expect(frame.locator('.brand')).toBeHidden();
        await settled(page);
        await page.screenshot({ path: `${SHOTS}/framed-${viewport.label}-${scheme}.png` });
      });
    }
  }
});
