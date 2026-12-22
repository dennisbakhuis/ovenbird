import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { pinCycleMinute } from './clock';

test.skip(Boolean(process.env['BASE_URL']), 'mock scenarios');

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function english(page: Page): Promise<void> {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
}

test.describe('who controls the pump', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('Shadow next to Node-RED: ovenbird only watches and shows both values', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await pinCycleMinute(context, baseURL, 50);
    await english(page);
    await page.goto('./#/home');
    const chip = page.getByTestId('mode-chip');
    await expect(chip).toHaveAttribute('data-control', 'watching');
    await expect(page.getByTestId('status-pill')).toHaveClass(/manual/);
    await expect(page.getByTestId('strip-sentence')).toHaveText(
      'ovenbird only watches; another controller writes',
    );
    const line = page.getByTestId('control-line');
    await expect(line).toContainText('Nothing is sent to the pump');
    const would = await page.getByTestId('line-pair-would').innerText();
    const has = await page.getByTestId('line-pair-has').innerText();
    expect(Number(would.match(/\d+/)?.[0]) + 2).toBe(Number(has.match(/\d+/)?.[0]));
    await expect(page.getByTestId('line-pair-would')).toContainText(/\d/);
    await expect(page.getByTestId('line-pair-has')).toContainText(/\d/);
    await line.getByRole('button').click();
    await expect(page.getByTestId('mode-sheet')).toBeVisible();
    await expect(page.getByTestId('sheet-control')).toContainText('only watches');
    await page.keyboard.press('Escape');
    await page.goto('./#/insights/why');
    await expect(page.getByTestId('waterfall').first()).toHaveAttribute('data-sends', 'false');
    await expect(page.getByTestId('waterfall').first()).toContainText('ovenbird asks');
    await expect(page.getByTestId('waterfall').first()).toContainText('Pump uses');
    await page.goto('./#/status');
    await expect(page.getByTestId('mode-card')).toContainText('the mode is Shadow');
  });

  test('a latched hold: ovenbird waits until released, in plain words', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'hold:latched', baseURL);
    await english(page);
    await page.goto('./#/status/holds');
    const hold = page.getByTestId('strip-hold');
    await expect(hold).toContainText(
      'ovenbird is waiting until an administrator releases it: someone else changed the pump; the pump keeps 31 °C',
    );
    await expect(page.getByTestId('mode-chip')).toHaveAttribute('data-control', 'held');
    await expect(page.getByTestId('status-pill')).toHaveClass(/limited/);
    await expect(page.getByTestId('hold-card')).toContainText('Someone else changed the pump');
    await expect(page.getByTestId('hold-card')).toContainText('3 holds in the last 12 h.');
    await expect(page.getByTestId('control-line')).toHaveAttribute('data-control', 'held');
  });

  test('switched off: the line names it and the switch-on names the first write', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'mode:paused', baseURL);
    await pinCycleMinute(context, baseURL, 50);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('mode-chip')).toHaveAttribute('data-control', 'paused');
    await expect(page.getByTestId('strip-sentence')).toHaveText(
      'Switched off: ovenbird sends nothing; the pump keeps its last setpoint',
    );
    await page.getByTestId('mode-chip').click();
    await page.getByTestId('resume').click();
    await expect(page.getByTestId('resume-first')).toContainText(
      /First, ovenbird will set the water temperature to \d+ °C \(the pump uses \d+ °C\)\./,
    );
    await page.getByRole('button', { name: 'Cancel' }).click();
  });

  test('a simulation carries a badge and the service time when its clock is off', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'simulation:on.clock:behind', baseURL);
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('sim-badge')).toHaveText(/Simulation/i);
    await expect(page.getByTestId('service-clock')).toContainText(/Service time \d+ \w+/);
  });

  test('no badge and no service time on a real installation in step with the browser', async ({
    page,
  }) => {
    await english(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('room-value')).toContainText(/\d/);
    await expect(page.getByTestId('sim-badge')).toHaveCount(0);
    await expect(page.getByTestId('service-clock')).toHaveCount(0);
  });

  for (const [value, trust, text] of [
    ['room:old', 'reduced', 'ovenbird trusts it less (45 %)'],
    ['room:untrusted', 'untrusted', 'Room value not trusted'],
  ] as const) {
    test(`the room line follows the controller's trust: ${trust}`, async ({
      page,
      context,
      baseURL,
    }) => {
      await scenario(context, value, baseURL);
      await english(page);
      await page.goto('./#/home');
      const line = page.getByTestId('room-trust');
      await expect(line).toHaveAttribute('data-trust', trust);
      await expect(line).toContainText(text);
      await expect(line).not.toContainText('Sensor ok');
      await expect(line.getByRole('link')).toHaveAttribute('href', '#/insights/why');
    });
  }

  test('Dutch on a phone: the hold chip says "tot", the sentence is plain', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'hold:timed', baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'nl'));
    await page.setViewportSize({ width: 400, height: 860 });
    await page.goto('./#/home');
    await expect(page.getByTestId('strip-hold').locator('.short')).toHaveText(/^tot \d\d:\d\d$/);
    await expect(page.getByTestId('control-line')).toContainText(
      /ovenbird wacht tot (vandaag|morgen) \d\d:\d\d/,
    );
    await expect(page.getByTestId('control-line')).not.toContainText('iemand anders');
    await expect(page.getByTestId('verdict-text')).toContainText(
      'iemand anders heeft de pomp aangepast',
    );
    await expect(page.getByTestId('line-pair-has')).toContainText('pomp gebruikt 31 °C');

    await page.goto('./#/insights/pump');
    await expect(page.getByTestId('control-line')).toContainText(
      /ovenbird wacht tot (vandaag|morgen) \d\d:\d\d: iemand anders heeft de pomp aangepast/,
    );
  });

  test('Dutch on a phone: Shadow shows both values in the line', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'mode:shadow', baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'nl'));
    await page.setViewportSize({ width: 400, height: 860 });
    await page.goto('./#/home');
    await expect(page.getByTestId('control-line')).toContainText(
      'ovenbird kijkt alleen mee; een andere regelaar stuurt de pomp',
    );
    await expect(page.getByTestId('line-pair-would')).toContainText('ovenbird vraagt');
    await expect(page.getByTestId('line-pair-has')).toContainText('pomp gebruikt');
    const strip = await page.getByTestId('topbar').boundingBox();
    expect(strip?.height ?? 0).toBeLessThanOrEqual(60);
  });
});

test.describe('pump off by ovenbird while paused', () => {
  test.skip(Boolean(process.env['BASE_URL']), 'scenarios run against the mock only');
  test.use({ viewport: { width: 1400, height: 1000 } });

  async function open(
    page: Page,
    context: BrowserContext,
    baseURL: string | undefined,
    value: string,
  ) {
    await scenario(context, value, baseURL);
    await english(page);
    await page.goto('./#/home');
  }

  test('paused on a stove evening still says the pump is off and stays off', async ({
    page,
    context,
    baseURL,
  }) => {
    await open(page, context, baseURL, 'mode:paused.pump:off-stove');
    await expect(page.getByTestId('mode-chip')).toHaveAttribute('data-control', 'paused');
    await expect(page.getByTestId('pump-off-line')).toContainText(
      'The pump is off (ovenbird, wood stove) and stays off until ovenbird controls again or you switch it on at the wall panel',
    );
  });

  test('the control line under the strip is never an empty bar', async ({
    page,
    context,
    baseURL,
  }) => {
    await open(page, context, baseURL, 'pump:off-stove');
    const line = page.getByTestId('control-line');
    await expect(line).toHaveAttribute('data-control', 'pump_off');
    await expect(line).toContainText('stays off until ovenbird controls again');
  });

  test('the pause dialog warns that the pump stays off', async ({ page, context, baseURL }) => {
    await open(page, context, baseURL, 'pump:off-stove');
    await page.getByTestId('mode-chip').click();
    await expect(page.getByTestId('pump-off-warn')).toContainText(
      'ovenbird switched the pump off; it stays off after this. Switch it on at the wall panel if you want heat.',
    );
  });

  test('no warning while the pump is on', async ({ page, context, baseURL }) => {
    await open(page, context, baseURL, 'pump:heating');
    await page.getByTestId('mode-chip').click();
    await expect(page.getByTestId('pump-off-warn')).toHaveCount(0);
    await expect(page.getByTestId('pump-off-line')).toHaveCount(0);
  });
});
