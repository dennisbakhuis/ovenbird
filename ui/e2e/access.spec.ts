import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'the access scenarios run on the mock');

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

async function language(page: Page, code: 'en' | 'nl' = 'en'): Promise<void> {
  await page.addInitScript((value) => localStorage.setItem('ovenbird.language', value), code);
}

const tag = () => `tag:a${Math.random().toString(36).slice(2, 10)}`;

test.use({ viewport: { width: 1400, height: 1000 } });

test.describe('Access & API', () => {
  test('shows the role, the login and the publish gates with their variables', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await language(page);
    await page.goto('./#/advanced/access');
    await expect(page.getByTestId('you-role')).toContainText('Administrator');
    await expect(page.getByTestId('you-via')).toContainText('administrator login');
    await expect(page.getByTestId('login-auth')).toContainText('OVENBIRD_AUTH');
    await expect(page.getByTestId('login-proxies')).toContainText('OVENBIRD_TRUSTED_PROXIES');
    await expect(page.getByTestId('gate-brokers')).toContainText('OVENBIRD_COMMAND_BROKERS');
    await expect(page.getByTestId('gate-publishing')).toContainText('Yes');
    await expect(page.getByTestId('auth-off-notice')).toHaveCount(0);
    await expect(page.getByTestId('role-badge')).toHaveText('admin');
  });

  test('says so when the login is off and the badge follows', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `auth:off.${tag()}`, baseURL);
    await language(page);
    await page.goto('./#/advanced/access');
    await expect(page.getByTestId('auth-off-notice')).toContainText(
      /every device on your local network/i,
    );
    await expect(page.getByTestId('you-via')).toContainText('Open access');
    const badge = page.getByTestId('role-badge');
    await expect(badge).toHaveText('login off');
    await badge.click();
    await expect(page).toHaveURL(/#\/advanced\/access$/);
  });

  test('makes a key, shows the secret once, and revokes a key after confirming', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `keys:revoked.${tag()}`, baseURL);
    await language(page);
    await page.goto('./#/advanced/access/keys');
    const table = page.getByTestId('keys-table');
    await expect(table.locator('tr[data-state="revoked"]')).toHaveCount(1);
    await expect(page.getByTestId('keys-env')).toContainText('OVENBIRD_OPERATE_TOKEN');

    await page.getByTestId('key-new').click();
    await page.getByTestId('key-name').fill('Home script');
    await page.getByTestId('key-role-operate').check();
    await page.getByTestId('key-expiry').selectOption('90');
    await page.getByTestId('key-submit').click();
    const secret = page.getByTestId('secret-value');
    await expect(secret).toHaveValue(/^ovb_/);
    await expect(page.getByTestId('secret-warning')).toBeVisible();
    const value = await secret.inputValue();
    await page.getByTestId('secret-stored').click();
    await expect(page.getByTestId('key-dialog')).toHaveCount(0);
    await expect(page.locator('body')).not.toContainText(value);
    const stored = await page.evaluate(() =>
      JSON.stringify({ ...localStorage, ...sessionStorage }),
    );
    expect(stored).not.toContain(value);
    const row = table.locator('tr[data-key="Home script"]');
    await expect(row).toContainText('Operate');
    await expect(row).toContainText('ovb_');

    await row.getByTestId('key-revoke').click();
    await expect(page.getByTestId('revoke-dialog')).toContainText('Home script');
    await page.getByTestId('revoke-confirm').click();
    await expect(page.getByTestId('keys-notice')).toContainText('Home script');
    await expect(row).toHaveAttribute('data-state', 'revoked');
  });

  test('refuses a name that is taken in words', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await language(page);
    await page.goto('./#/advanced/access/keys');
    await page.getByTestId('key-new').click();
    await page.getByTestId('key-name').fill('grafana');
    await page.getByTestId('key-submit').click();
    await expect(page.getByTestId('key-error')).toContainText('exists already');
  });

  test('explains instead of listing keys for the operate role', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `role:operate.tokens:set.${tag()}`, baseURL);
    await language(page);
    await page.goto('./#/advanced/access/keys');
    await expect(page.getByTestId('keys-forbidden')).toContainText('Only an administrator');
    await expect(page.getByTestId('key-new')).toHaveCount(0);
    await expect(page.getByTestId('keys-env')).toContainText('OVENBIRD_READ_TOKEN');
    await expect(page.getByTestId('role-badge')).toHaveText('operate');
  });

  test('describes the API and filters the endpoint reference', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await language(page);
    await page.goto('./#/advanced/access/api');
    await expect(page.getByTestId('api-base')).toHaveText(/\/api\/v1$/);
    await expect(page.getByTestId('api-curl')).toContainText('Authorization: Bearer');
    await expect(page.getByTestId('api-openapi')).toHaveAttribute(
      'href',
      /api\/v1\/openapi\.json$/,
    );
    const operations = page.getByTestId('reference-op');
    await expect(operations.first()).toBeVisible();
    const all = await operations.count();
    await page.getByTestId('reference-search').fill('boost');
    await expect(operations.first()).toContainText('boost');
    expect(await operations.count()).toBeLessThan(all);
    await page.getByTestId('reference-search').fill('zzzqqq');
    await expect(page.getByTestId('reference-empty')).toBeVisible();
    await page.getByTestId('reference-search').fill('');
    await page.getByTestId('reference-group-auth').click();
    await expect(page.locator('[data-testid="reference-op"]').first()).toContainText('auth/');
  });

  test('makes a key for the assistant and fills it into the setup commands', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `keys:none.${tag()}`, baseURL);
    await language(page);
    await page.goto('./#/advanced/access/mcp');
    await expect(page.getByTestId('mcp-tools-read')).toContainText('get_status');
    await expect(page.getByTestId('mcp-name')).toHaveValue('AI assistant');
    await page.getByTestId('mcp-mode-operate').check();
    await page.getByTestId('mcp-create').click();
    const secret = await page.getByTestId('secret-value').inputValue();
    expect(secret).toMatch(/^ovb_/);
    const command = await page.getByTestId('mcp-claude-code-command').textContent();
    expect(command).toContain(`OVENBIRD_TOKEN=${secret}`);
    expect(command).toContain('OVENBIRD_MCP_ACTIONS=on');
    expect(command).toContain(`OVENBIRD_URL=${new URL(page.url()).origin}`);
    const desktop = JSON.parse((await page.getByTestId('mcp-desktop-config').textContent()) ?? '');
    expect(desktop.mcpServers.ovenbird.env.OVENBIRD_TOKEN).toBe(secret);
    await page.getByTestId('secret-stored').click();
    await expect(page.locator('body')).not.toContainText(secret);
    await page.goto('./#/advanced/access/keys');
    await expect(page.getByTestId('keys-table')).toContainText('AI assistant');
  });

  test('speaks Dutch', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await language(page, 'nl');
    await page.goto('./#/advanced/access');
    await expect(page.getByRole('link', { name: 'API-sleutels' })).toBeVisible();
    await expect(page.getByTestId('login-card')).toContainText('Gebruikersnaam beheerder');
    await page.getByRole('link', { name: 'AI-assistent (MCP)' }).click();
    await expect(page.getByTestId('mcp-create')).toContainText('Sleutel maken');
  });

  test('the help button opens the topic of the open tab', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await language(page);
    await page.goto('./#/advanced/access');
    await page.getByTestId('help-button').click();
    await expect(page.getByTestId('help-title')).toHaveText('Advanced: access and login');
    await page.goto('./#/advanced/access/keys');
    await expect(page.getByTestId('help-title')).toHaveText('API keys');
  });
});
