import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { settled } from './settle';

test.skip(Boolean(process.env['BASE_URL']), 'the time schedule runs against the mock only');
test.use({ viewport: { width: 1400, height: 1000 } });

const tag = () => `tag:t${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([
    {
      name: 'ovenbird_mock',
      value: `${tag()}.hold:none.${value}`,
      url: baseURL ?? 'http://127.0.0.1',
    },
  ]);
}

async function language(page: Page, lang: 'en' | 'nl' = 'en'): Promise<void> {
  await page.addInitScript((l) => localStorage.setItem('ovenbird.language', l), lang);
}

async function storedEntries(page: Page): Promise<{ id: number; time: string }[]> {
  const doc = (await (await page.request.get('api/v1/config')).json()) as {
    fields: Record<string, { value: { id: number; time: string }[] }>;
  };
  return doc.fields['control_schedule_entries']!.value;
}

test.describe('the editor', () => {
  test('shows the week and the entries of a schedule', async ({ page, context, baseURL }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await expect(page.getByTestId('schedule-week')).toBeVisible();
    await expect(page.getByTestId('schedule-count')).toHaveText('7 of 16');
    await expect(page.getByTestId('schedule-row-mon')).toBeVisible();
    await expect(page.getByTestId('schedule-row-sun')).toBeVisible();
    const monday = page.getByTestId('schedule-row-mon').locator('[data-slot="room"]');
    await expect(monday.first()).toContainText('19.5 °C');
    await expect(
      page.getByTestId('schedule-row-mon').locator('[data-conditional="true"]').first(),
    ).toBeVisible();
    await expect(page.getByTestId('schedule-coming')).toHaveAttribute('data-source', 'service');
    await settled(page);
    await page.screenshot({ path: 'e2e/shots/schedule-week.png', fullPage: true });
  });

  test('adds an entry and saves it through the review', async ({ page, context, baseURL }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await page.getByTestId('schedule-add').click();
    await expect(page.getByTestId('schedule-entry-8')).toBeVisible();
    await expect(page.getByTestId('schedule-count')).toHaveText('8 of 16');
    await expect(page.getByTestId('schedule-coming')).toHaveAttribute('data-source', 'draft');
    await page.getByTestId('draft-review').click();
    await expect(page.getByTestId('preview-now')).toBeVisible();
    await page.getByTestId('preview-apply').click();
    await expect(page.getByTestId('draft-bar')).toBeHidden();
    expect(await storedEntries(page)).toHaveLength(8);
    await page.reload();
    await expect(page.getByTestId('schedule-entry-8')).toBeVisible();
  });

  test('shows a validation error on the entry it belongs to', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await page.getByTestId('schedule-add').click();
    const time = page.getByTestId('schedule-time-8');
    await time.fill('22:30');
    const issue = page.getByTestId('schedule-issue-8');
    await expect(issue).toContainText('same time');
    await expect(page.getByTestId('schedule-entry-8')).toHaveClass(/invalid/);
    await expect(page.getByTestId('schedule-entry-2')).not.toHaveClass(/invalid/);
    await expect(page.locator('[data-testid^="schedule-issue-"]')).toHaveCount(1);
    await time.fill('23:05');
    await expect(issue).toHaveCount(0);
  });

  test('asks for a day on an entry without one and refuses to review it', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await page.getByTestId('schedule-add').click();
    for (const day of ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']) {
      const chip = page.getByTestId(`schedule-day-8-${day}`);
      if ((await chip.getAttribute('aria-pressed')) === 'true') await chip.click();
    }
    await expect(page.getByTestId('schedule-issue-8')).toHaveText('Pick at least one day.');
    await expect(page.getByTestId('schedule-entry-8')).toHaveClass(/invalid/);
  });

  test('keeps pump power entries out of reach until the schedule may switch the pump', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await expect(
      page.getByTestId('schedule-action-1').locator('option[value="pump_power"]'),
    ).toBeDisabled();
    await page.getByTestId('schedule-add').click();
    await page
      .getByTestId('schedule-entry-8')
      .getByTestId('schedule-action-8')
      .selectOption('quiet');
    await expect(page.getByTestId('schedule-level-8-1')).toBeVisible();
  });

  test('marks a scheduled night power-off and warns about the wall panel', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'schedule:power', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await expect(
      page.getByTestId('schedule-row-tue').locator('[data-tone="pump-off"]').first(),
    ).toContainText('Off');
    await expect(page.getByTestId('schedule-power-warning-5')).toContainText('wall panel');
    await expect(
      page.getByTestId('schedule-action-5').locator('option[value="pump_power"]'),
    ).toBeEnabled();
  });

  test('speaks Dutch', async ({ page, context, baseURL }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page, 'nl');
    await page.goto('./#/settings/comfort');
    await expect(page.getByTestId('schedule-summary-2')).toContainText('werkdagen 22:30');
    await expect(page.getByTestId('schedule-summary-2')).toContainText('verlaagd naar 19,5 °C');
    await expect(page.getByTestId('schedule-count')).toHaveText('7 van 16');
  });
});

test.describe('on a phone', () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test('shows one day at a time and keeps the entries usable', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await expect(page.getByTestId('schedule-day-picker')).toBeVisible();
    await expect(page.locator('[data-testid^="schedule-row-"]')).toHaveCount(1);
    await page.getByTestId('schedule-day-wed').click();
    await expect(page.getByTestId('schedule-row-wed')).toBeVisible();
    await expect(page.locator('[data-testid^="schedule-row-"]')).toHaveCount(1);
    const entry = page.getByTestId('schedule-entry-1');
    await entry.scrollIntoViewIfNeeded();
    await expect(entry.getByTestId('schedule-action-1')).toBeVisible();
    await expect(entry.getByTestId('schedule-enabled-1')).toBeVisible();
    await page.getByTestId('schedule-add').click();
    await expect(page.getByTestId('schedule-entry-8')).toBeVisible();
    await settled(page);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
    const box = await page.getByTestId('schedule-card').boundingBox();
    expect(box!.x + box!.width).toBeLessThanOrEqual(391);
    await page.screenshot({ path: 'e2e/shots/schedule-phone.png', fullPage: true });
  });
});

test.describe('on Home', () => {
  test('says what changes next and links to the editor', async ({ page, context, baseURL }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page);
    await page.goto('./#/home');
    const next = page.getByTestId('home-schedule-next');
    await expect(next).toBeVisible();
    await expect(next).toContainText(/^Next: .+ (at \d\d:\d\d|tomorrow \d\d:\d\d|\w{3} \d\d:\d\d)/);
    await next.getByRole('link').click();
    await expect(page.getByTestId('schedule-editor')).toBeVisible();
  });

  test('has no schedule line while schedules are off', async ({ page, context, baseURL }) => {
    await scenario(context, 'quiet:off', baseURL);
    await language(page);
    await page.goto('./#/home');
    await expect(page.getByTestId('room-hero')).toBeVisible();
    await expect(page.getByTestId('home-schedule-next')).toHaveCount(0);
    await expect(page.getByTestId('home-schedule-active')).toHaveCount(0);
  });

  test('says why a scheduled setback waits for the wood stove', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, 'schedule:paused', baseURL);
    await language(page);
    await page.goto('./#/home');
    const line = page.getByTestId('home-schedule-active');
    await expect(line).toHaveAttribute('data-paused', 'stove');
    await expect(line).toContainText('waits while the wood stove runs');
  });

  test('in Dutch', async ({ page, context, baseURL }) => {
    await scenario(context, 'schedule:week', baseURL);
    await language(page, 'nl');
    await page.goto('./#/home');
    await expect(page.getByTestId('home-schedule-next')).toContainText(/^Volgende: /);
  });
});

test('on a phone the next-change line wraps instead of hiding the pump change', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, 'schedule:power', baseURL);
  await language(page, 'nl');
  await page.setViewportSize({ width: 390, height: 900 });
  await page.goto('./#/home');
  const link = page.getByTestId('home-schedule-next').locator('a');
  await expect(link).toContainText('pomp uit');
  await settled(page);
  const clipped = await link.evaluate((el) => el.scrollWidth > el.clientWidth + 1);
  expect(clipped).toBe(false);
});
