import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'the notification scenarios run on the mock');

const FAKE_TOKEN = '123456:fake-token-for-tests_0123456789abcdef';
const CHAT = '987654321';
const SERVICE = 'notify.mobile_app_phone';
const HEADERS = { 'Content-Type': 'application/json', 'X-Ovenbird-Request': '1' };

let tags = 0;

/** Give the browser its own mock configuration (kept per scenario cookie), with options on top. */
async function scenario(context: BrowserContext, baseURL?: string, value = ''): Promise<void> {
  tags += 1;
  const tag = `tag:n${tags}${Math.random().toString(36).slice(2, 8)}`;
  await context.addCookies([
    {
      name: 'ovenbird_mock',
      value: value ? `${value}.${tag}` : tag,
      url: baseURL ?? 'http://127.0.0.1',
    },
  ]);
}

async function language(page: Page, lang: 'en' | 'nl'): Promise<void> {
  await page.addInitScript((value) => localStorage.setItem('ovenbird.language', value), lang);
}

async function openSettings(page: Page): Promise<void> {
  await page.goto('./#/settings/notify');
  await expect(page.getByTestId('notify-telegram-card')).toBeVisible();
}

async function saveTelegram(page: Page): Promise<void> {
  await page.getByTestId('notify-token').fill(FAKE_TOKEN);
  await page.getByTestId('notify-chat').fill(CHAT);
  await page.getByTestId('notify-telegram-save').click();
  await expect(page.getByTestId('notify-telegram-notice')).toBeVisible();
}

test.describe('Settings, Notifications', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('Telegram is saved write-only and shows as set up', async ({ page, context, baseURL }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    await expect(page.getByTestId('notify-telegram-status')).toHaveText('Not set up');
    await expect(page.getByTestId('notify-telegram-save')).toBeDisabled();
    await expect(page.getByTestId('notify-telegram-remove')).toHaveCount(0);

    await saveTelegram(page);
    await expect(page.getByTestId('notify-telegram-notice')).toContainText(
      'sends alarms to Telegram',
    );
    await expect(page.getByTestId('notify-telegram-status')).toHaveText('Set up');
    await expect(page.getByTestId('notify-token')).toHaveValue('');
    await expect(page.getByTestId('notify-token-row')).toContainText('A token is stored');
    await expect(page.getByTestId('notify-chat')).toHaveValue(CHAT);
    await expect(page.getByTestId('notify-telegram-save')).toBeDisabled();
    await expect(page.locator('body')).not.toContainText(FAKE_TOKEN);

    await page.reload();
    await expect(page.getByTestId('notify-telegram-status')).toHaveText('Set up');
    await expect(page.getByTestId('notify-chat')).toHaveValue(CHAT);
    await expect(page.getByTestId('notify-token-row')).toContainText('A token is stored');

    await page.getByTestId('notify-token').fill('123456:another-fake-token-0123456789abcdef');
    await page.getByTestId('notify-telegram-save').click();
    await expect(page.getByTestId('notify-telegram-notice')).toBeVisible();
    await expect(page.getByTestId('notify-token')).toHaveValue('');
  });

  test('the help explains where the token and the chat id come from', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    const help = page.getByTestId('notify-telegram-help');
    await help.locator('summary').click();
    await expect(help).toContainText('BotFather');
    await expect(help).toContainText('minus sign');
  });

  test('a token without a chat id, and the reverse, is refused with the reason', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    await page.getByTestId('notify-token').fill(FAKE_TOKEN);
    await page.getByTestId('notify-telegram-save').click();
    const failure = page.getByTestId('notify-telegram-failure');
    await expect(failure).toContainText('refused');
    await expect(failure).toContainText('Chat ID: A value is required.');
    await expect(page.getByTestId('notify-telegram-status')).toHaveText('Not set up');

    await page.getByTestId('notify-token').fill('');
    await page.getByTestId('notify-chat').fill(CHAT);
    await page.getByTestId('notify-telegram-save').click();
    await expect(failure).toContainText('Bot token: A value is required.');
  });

  test('values that cannot be right are flagged before saving', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    await page.getByTestId('notify-chat').fill('my chat');
    await expect(page.getByTestId('notify-chat-row')).toContainText('A chat ID is a number');
    await expect(page.getByTestId('notify-telegram-save')).toBeDisabled();
    await page.getByTestId('notify-token').fill('nonsense');
    await expect(page.getByTestId('notify-token-row')).toContainText('A bot token has digits');
    await page.getByTestId('notify-service').fill('mobile_app_phone');
    await expect(page.getByTestId('notify-service-row')).toContainText('looks like notify.');
    await expect(page.getByTestId('notify-home_assistant-save')).toBeDisabled();
  });

  test('the Home Assistant service is saved and removed', async ({ page, context, baseURL }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    await expect(page.getByTestId('notify-home_assistant-status')).toHaveText('Not set up');
    await expect(page.getByTestId('notify-ha-needs-connection')).toHaveCount(0);
    await page.getByTestId('notify-service').fill(SERVICE);
    await page.getByTestId('notify-home_assistant-save').click();
    await expect(page.getByTestId('notify-home_assistant-notice')).toContainText(
      'service is stored',
    );
    await expect(page.getByTestId('notify-home_assistant-status')).toHaveText('Set up');
    await expect(page.getByTestId('notify-service')).toHaveValue(SERVICE);

    await page.getByTestId('notify-home_assistant-remove').click();
    await expect(page.getByTestId('notify-home_assistant-notice')).toContainText('removed');
    await expect(page.getByTestId('notify-home_assistant-status')).toHaveText('Not set up');
    await expect(page.getByTestId('notify-service')).toHaveValue('');
  });

  test('without the Home Assistant connection the service says what is missing', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    const removed = await context.request.put('api/v1/config/ha', {
      headers: HEADERS,
      data: { url: null, token: null },
    });
    expect(removed.ok()).toBe(true);
    await openSettings(page);
    await expect(page.getByTestId('notify-ha-needs-connection')).toContainText(
      'not connected to Home Assistant yet',
    );
    await page.getByTestId('notify-service').fill(SERVICE);
    await page.getByTestId('notify-home_assistant-save').click();
    await expect(page.getByTestId('notify-home_assistant-status')).toHaveText(
      'Needs Home Assistant',
    );
    await page.getByTestId('notify-ha-link').click();
    await expect(page).toHaveURL(/#\/settings\/ha$/);
    await expect(page.getByTestId('ha-card')).toBeVisible();
  });

  test('a channel can be removed again and drops off Advanced → Health', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, 'notify:off');
    await language(page, 'en');
    await openSettings(page);
    await saveTelegram(page);
    await page.goto('./#/advanced/health');
    await expect(page.getByTestId('notify-channel-telegram')).toBeVisible();

    await page.goto('./#/settings/notify');
    await page.getByTestId('notify-telegram-remove').click();
    await expect(page.getByTestId('notify-telegram-notice')).toContainText('Telegram is removed');
    await expect(page.getByTestId('notify-telegram-status')).toHaveText('Not set up');
    await expect(page.getByTestId('notify-token-row')).toContainText('No token is stored');
    await expect(page.getByTestId('notify-chat')).toHaveValue('');
    await expect(page.getByTestId('notify-telegram-remove')).toHaveCount(0);
    await page.goto('./#/advanced/health');
    await expect(page.getByTestId('notify-channel-telegram')).toHaveCount(0);
    await expect(page.getByTestId('notify-none')).toBeVisible();
  });

  test('values set by the installation are locked and name their variable', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, 'notify:env');
    await language(page, 'en');
    await openSettings(page);
    await expect(page.getByTestId('notify-token')).toBeDisabled();
    await expect(page.getByTestId('notify-chat')).toBeDisabled();
    await expect(page.getByTestId('notify-chat')).toHaveValue('-1001234567890');
    await expect(page.getByTestId('notify-token-row')).toContainText(
      'OVENBIRD_NOTIFY_TELEGRAM_TOKEN',
    );
    await expect(page.getByTestId('notify-chat-row')).toContainText(
      'OVENBIRD_NOTIFY_TELEGRAM_CHAT_ID',
    );
    await expect(page.getByTestId('notify-telegram-status')).toHaveText('Set up');
    await expect(page.getByTestId('notify-telegram-save')).toBeDisabled();
    await expect(page.getByTestId('notify-telegram-remove')).toHaveCount(0);

    await page.getByTestId('notify-service').fill(SERVICE);
    await page.getByTestId('notify-home_assistant-save').click();
    await expect(page.getByTestId('notify-home_assistant-notice')).toBeVisible();

    const refused = await context.request.put('api/v1/config/notify', {
      headers: HEADERS,
      data: { telegram_chat_id: '123' },
    });
    expect(refused.status()).toBe(422);
    const body = (await refused.json()) as { errors: { field: string; code: string }[] };
    expect(body.errors).toMatchObject([{ field: 'notify_telegram_chat_id', code: 'locked' }]);
  });

  test('what to send goes through the draft like other settings', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    await expect(page.getByTestId('notify-what')).toBeVisible();
    await page.locator('#field-notify_min_severity').selectOption('critical');
    await expect(page.getByTestId('draft-count')).toContainText('1');
    await expect(page.getByTestId('rail-notify')).toContainText('1');
    await page.getByTestId('draft-review').click();
    await page.getByTestId('preview-apply').click();
    await expect(page.getByTestId('preview-dialog')).toBeHidden();
    await expect(page.getByTestId('apply-notice')).toContainText(/Version \d+/);
    await expect(page.locator('#field-notify_min_severity')).toHaveValue('critical');
  });

  test('a viewer cannot save and is told so', async ({ page, context, baseURL }) => {
    await scenario(context, baseURL, 'role:viewer');
    await language(page, 'en');
    await openSettings(page);
    await page.getByTestId('notify-service').fill(SERVICE);
    await page.getByTestId('notify-home_assistant-save').click();
    await expect(page.getByTestId('notify-home_assistant-failure')).toBeVisible();
  });

  test('the section is in the overview, the rail and the Dutch texts are complete', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'nl');
    await page.goto('./#/settings');
    await expect(page.getByTestId('section-notify')).toContainText('Meldingen');
    await page.getByTestId('section-notify').click();
    await expect(page.getByTestId('notify-telegram-title')).toContainText('Telegram');
    await expect(page.getByTestId('notify-token-row')).toContainText('Bottoken');
    await expect(page.getByTestId('notify-what')).toContainText('Laagste ernst om te sturen');
    const text = await page.locator('main').innerText();
    expect(text).not.toMatch(/\bnotify[A-Z][A-Za-z_]+\b/);
    expect(text).not.toMatch(/cfg\.notify/);
  });
});

test.describe('System, Notifications', () => {
  test.use({ viewport: { width: 1400, height: 1000 } });

  test('each channel shows its state, its target and the result of a test', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, 'notify:mixed');
    await language(page, 'en');
    await page.goto('./#/advanced/health');
    const card = page.getByTestId('notify-card');
    await expect(card.getByTestId('notify-verdict')).toHaveAttribute('data-tone', 'bad');
    const ntfy = card.getByTestId('notify-channel-ntfy');
    const tg = card.getByTestId('notify-channel-telegram');
    const ha = card.getByTestId('notify-channel-home_assistant');
    await expect(ntfy).toHaveAttribute('data-state', 'working');
    await expect(ntfy).toContainText('via ntfy.sh');
    await expect(tg).toHaveAttribute('data-state', 'failing');
    await expect(tg).toContainText('via api.telegram.org');
    await expect(tg).toContainText('chat …321');
    await expect(card.getByTestId('notify-channel-telegram-error')).toContainText('401');
    await expect(card.getByTestId('notify-channel-telegram-error')).toContainText(
      '3 sends in a row failed',
    );
    await expect(ha).toHaveAttribute('data-state', 'untested');
    await expect(ha.getByTestId('notify-channel-home_assistant-state')).toHaveText(
      'Not tested yet',
    );
    await expect(ha).toContainText(`service ${SERVICE}`);

    await card.getByTestId('notify-test').click();
    await expect(card.getByTestId('notify-test-outcome')).toContainText('could not be delivered');
    await expect(card.getByTestId('notify-channel-ntfy-test')).toHaveText('Test arrived');
    await expect(card.getByTestId('notify-channel-home_assistant-test')).toHaveText('Test arrived');
    await expect(card.getByTestId('notify-channel-telegram-test')).toContainText('Test failed');
    await expect(card.getByTestId('notify-channel-telegram-test')).toContainText('401');
    await expect(ha).toHaveAttribute('data-state', 'working');
  });

  test('a channel set up in Settings starts as not tested and works after a test', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'en');
    await openSettings(page);
    await saveTelegram(page);
    await page.goto('./#/advanced/health');
    const card = page.getByTestId('notify-card');
    const tg = card.getByTestId('notify-channel-telegram');
    await expect(tg).toHaveAttribute('data-state', 'untested');
    await expect(tg).toContainText('chat …321');
    await expect(card.getByTestId('notify-verdict')).toHaveAttribute('data-tone', 'warn');
    await card.getByTestId('notify-test').click();
    await expect(card.getByTestId('notify-test-outcome')).toHaveText(
      'Test sent. Check your phone.',
    );
    await expect(tg).toHaveAttribute('data-state', 'working');
    await expect(card.getByTestId('notify-channel-telegram-test')).toHaveText('Test arrived');
    await expect(card.getByTestId('notify-channel-ntfy-test')).toHaveText('Test arrived');
    await expect(card.getByTestId('notify-verdict')).toHaveAttribute('data-tone', 'good');
  });

  test('without a channel the card says so and links to the settings', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, 'notify:off');
    await language(page, 'en');
    await page.goto('./#/advanced/health');
    const card = page.getByTestId('notify-card');
    await expect(card.getByTestId('notify-verdict')).toContainText('only show on this page');
    await expect(card.getByTestId('notify-none')).toContainText('Telegram or Home Assistant');
    await expect(card.getByTestId('notify-none')).toContainText('ntfy');
    await expect(card.getByTestId('notify-test')).toBeDisabled();
    await card.getByTestId('notify-settings-link').click();
    await expect(page).toHaveURL(/#\/settings\/notify$/);
    await expect(page.getByTestId('notify-telegram-card')).toBeVisible();
  });

  test('a Home Assistant service without the connection is named, not counted', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, 'notify:off');
    await language(page, 'en');
    await context.request.put('api/v1/config/notify', {
      headers: HEADERS,
      data: { ha_service: SERVICE },
    });
    await context.request.put('api/v1/config/ha', {
      headers: HEADERS,
      data: { url: null, token: null },
    });
    await page.goto('./#/advanced/health');
    const card = page.getByTestId('notify-card');
    await expect(card.getByTestId('notify-channel-home_assistant')).toHaveCount(0);
    await expect(card.getByTestId('notify-ha-waiting')).toContainText(SERVICE);
    await expect(card.getByTestId('notify-none')).toBeVisible();
  });

  test('a service older than the channels still works with one ntfy row', async ({
    page,
    context,
    baseURL,
  }) => {
    const problems: string[] = [];
    page.on('pageerror', (error) => problems.push(error.message));
    await scenario(context, baseURL, 'notify:legacy');
    await language(page, 'en');
    const status = await context.request.get('api/v1/notifications/status');
    const body = (await status.json()) as Record<string, unknown>;
    expect(body).not.toHaveProperty('channels');
    expect(body).not.toHaveProperty('configured');
    await page.goto('./#/advanced/health');
    const card = page.getByTestId('notify-card');
    await expect(card.getByTestId('notify-channel-ntfy')).toContainText('via ntfy.sh');
    await expect(card.getByTestId('notify-channel-telegram')).toHaveCount(0);
    await expect(card.getByTestId('notify-verdict')).toHaveAttribute('data-tone', 'good');
    await card.getByTestId('notify-test').click();
    await expect(card.getByTestId('notify-test-outcome')).toHaveText(
      'Test sent. Check your phone.',
    );
    await expect(card.getByTestId('notify-channel-ntfy-test')).toHaveCount(0);
    await page.goto('./#/home');
    await expect(page.getByTestId('home-verdict')).toBeVisible();
    expect(problems).toEqual([]);
  });

  test('the Dutch card has no missing texts', async ({ page, context, baseURL }) => {
    await scenario(context, baseURL, 'notify:mixed');
    await language(page, 'nl');
    await page.goto('./#/advanced/health');
    const card = page.getByTestId('notify-card');
    await expect(card.getByTestId('notify-channel-telegram')).toContainText('Mislukt');
    await expect(card.getByTestId('notify-channel-home_assistant')).toContainText(
      'Nog niet getest',
    );
    const text = await card.innerText();
    expect(text).not.toMatch(/\bnotify[A-Z][A-Za-z_]+\b/);
  });

  test.describe('on a phone', () => {
    test.use({ viewport: { width: 400, height: 860 } });

    test('both pages fit the width', async ({ page, context, baseURL }) => {
      await scenario(context, baseURL, 'notify:mixed');
      await language(page, 'nl');
      for (const hash of ['#/advanced/health', '#/settings/notify']) {
        await page.goto(`./${hash}`);
        await expect(page.locator('main h1').first()).toBeVisible();
        await page.waitForTimeout(300);
        const width = await page.evaluate(() => document.documentElement.scrollWidth);
        expect(width, hash).toBeLessThanOrEqual(400);
      }
    });
  });
});
