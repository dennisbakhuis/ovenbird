import { expect, test } from '@playwright/test';
import { unreadableButtons, unreadableText } from './contrast';
import { settled } from './settle';

/**
 * Buttons and text that only appear in some states (the setup card in Shadow, hold and alarm actions,
 * failing notifications, a burning stove, boost and away) keep readable text in both colour
 * schemes. The suite runs on the production bundle, where 0.8.4 drew the setup card's link
 * button in its own colour.
 */
const STATES: { scenario: string; routes: string[]; waitFor?: Record<string, string> }[] = [
  {
    scenario: 'mode:shadow',
    routes: ['home', 'status', 'setup', 'more', 'advanced/golive'],
    waitFor: { status: 'problem-setup-continue' },
  },
  { scenario: 'mode:paused', routes: ['home', 'status'] },
  { scenario: 'hold:latched', routes: ['home', 'status', 'status/holds'] },
  { scenario: 'alarms:critical', routes: ['home', 'status'] },
  { scenario: 'notify:failing', routes: ['status', 'settings/alerts', 'advanced/health'] },
  { scenario: 'stove:active', routes: ['home', 'settings/stove'] },
  { scenario: 'boost:active.away:active', routes: ['home', 'settings/comfort'] },
  { scenario: 'newapi:missing', routes: ['advanced/shadow', 'advanced/replay'] },
];

for (const scheme of ['light', 'dark'] as const) {
  test.describe(`readable in other states, ${scheme}`, () => {
    test.use({ colorScheme: scheme });
    for (const state of STATES) {
      test(`${state.scenario}`, async ({ page, context, baseURL }) => {
        const tag = `tag:r${Math.random().toString(36).slice(2, 10)}`;
        await context.addCookies([
          {
            name: 'ovenbird_mock',
            value: `${tag}.${state.scenario}`,
            url: baseURL ?? 'http://127.0.0.1',
          },
        ]);
        await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
        for (const route of state.routes) {
          await page.goto(`./#/${route}`);
          await expect(page.locator('main h1').first()).toBeAttached();
          const shown = state.waitFor?.[route];
          if (shown) await expect(page.getByTestId(shown)).toBeVisible({ timeout: 15_000 });
          await page.waitForLoadState('networkidle');
          await expect(page.getByTestId('app-version').first()).toBeVisible();
          await settled(page);
          expect(await unreadableButtons(page), `${route} button text contrast`).toEqual([]);
          expect(await unreadableText(page), `${route} text contrast`).toEqual([]);
        }
      });
    }
  });
}
