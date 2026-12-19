import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { sheetVersion } from './sheet';

test.skip(Boolean(process.env['BASE_URL']), 'settings flows run against the mock only');
test.use({ viewport: { width: 1400, height: 1000 } });

const tag = () => `tag:s${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, baseURL?: string, extra = ''): Promise<void> {
  await context.addCookies([
    {
      name: 'ovenbird_mock',
      value: `${tag()}.hold:none${extra}`,
      url: baseURL ?? 'http://127.0.0.1',
    },
  ]);
}

const HEADERS = { 'Content-Type': 'application/json', 'X-Ovenbird-Request': '1' };

/** The versions of the scenario's configuration, newest first, with their comments. */
async function versions(page: Page): Promise<{ version: number; comment: string | null }[]> {
  const body = (await (await page.request.get('api/v1/config/versions')).json()) as {
    versions: { version: number; comment: string | null }[];
  };
  return body.versions;
}

async function stored(page: Page, id: string): Promise<unknown> {
  const doc = (await (await page.request.get('api/v1/config')).json()) as {
    fields: Record<string, { stored: unknown }>;
  };
  return doc.fields[id]?.stored;
}

async function language(page: Page, lang: 'en' | 'nl' = 'en'): Promise<void> {
  await page.addInitScript((l) => localStorage.setItem('ovenbird.language', l), lang);
}

const versionOf = (text: string) => Number(text.replace(/\D/g, ''));

interface SchemaBody {
  fields: Record<string, { tier: string; read_only?: boolean }>;
}

const SECTIONS = [
  'comfort',
  'quiet',
  'stove',
  'alerts',
  'house',
  'heating',
  'sensors',
  'protection',
  'connections',
  'data',
] as const;

/**
 * Fields a section shows only in some states of the mock: the fixed water temperature while
 * weather compensation is off, and the report interval of a periodic room sensor.
 */
const CONDITIONAL = new Set([
  'control_fixed_water_c',
  'control_room_report_interval_s',
  'control_stove_power_off_k',
  'control_stove_power_on_k',
]);

test.describe('settings search', () => {
  test('a synonym finds the away target and opens it highlighted', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/settings');
    await page.getByTestId('settings-search-input').fill('vakantie');
    const hit = page
      .getByTestId('settings-search-results')
      .locator('[data-field="control_away_target_c"]');
    await expect(hit).toBeVisible();
    await hit.click();
    await expect(page).toHaveURL(/#\/settings\/comfort\?field=control_away_target_c$/);
    const field = page.getByTestId('field-control_away_target_c');
    await expect(field).toBeInViewport();
    await expect(field).toHaveClass(/field-highlight/);
  });

  test('following the same field link again highlights the field again', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/settings/comfort?field=control_away_target_c');
    const field = page.getByTestId('field-control_away_target_c');
    await expect(field).toHaveClass(/field-highlight/);
    await expect(field).not.toHaveClass(/field-highlight/, { timeout: 5000 });
    await page.evaluate(() => {
      const link = document.createElement('a');
      link.href = window.location.hash;
      link.textContent = 'again';
      link.dataset['testid'] = 'again-link';
      document.querySelector('main')?.prepend(link);
    });
    await page.getByTestId('again-link').click();
    await expect(field).toHaveClass(/field-highlight/);
  });

  test('a field shown only under a condition says when, in the search and on its page', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/settings');
    await page.getByTestId('settings-search-input').fill('control_fixed_water_c');
    const hit = page
      .getByTestId('settings-search-results')
      .locator('[data-field="control_fixed_water_c"]');
    await expect(hit.getByTestId('settings-hit-hidden')).toHaveText(
      'Shown only when weather compensation is off.',
    );
    await hit.click();
    await expect(page).toHaveURL(/#\/settings\/heating\?field=control_fixed_water_c$/);
    const hint = page.getByTestId('field-hidden-hint');
    await expect(hint).toContainText('is not on this page right now');
    await expect(hint).toContainText('Shown only when weather compensation is off.');
    await page.goto('./#/settings/heating?field=control_curve');
    await expect(page.getByTestId('field-hidden-hint')).toHaveCount(0);
  });

  test('a config key opens the closed block it sits in', async ({ page, context, baseURL }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/settings');
    await page.getByTestId('settings-search-input').fill('control_dayshift_min_sun_wm2');
    const hit = page.getByTestId('settings-hit').first();
    await expect(hit).toHaveAttribute('data-field', 'control_dayshift_min_sun_wm2');
    await expect(hit).toHaveAttribute('data-section', 'heating');
    await hit.click();
    const field = page.getByTestId('field-control_dayshift_min_sun_wm2');
    await expect(field).toBeVisible();
    await expect(field).toBeInViewport();
    await expect(field).toHaveClass(/field-highlight/);
  });

  test('Dutch words find their settings and nothing found is said', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page, 'nl');
    await page.goto('./#/settings');
    const input = page.getByTestId('settings-search-input');
    await input.fill('stooklijn');
    await expect(page.getByTestId('settings-hit').first()).toHaveAttribute(
      'data-field',
      'control_curve',
    );
    await input.fill('geluid');
    await expect(
      page.getByTestId('settings-search-results').locator('[data-section="quiet"]').first(),
    ).toBeVisible();
    await input.fill('qqqzzz');
    await expect(page.getByTestId('settings-search-none')).toBeVisible();
    await input.fill('');
    await expect(page.getByTestId('overview-comfort')).toBeVisible();
  });
});

test('an old section id redirects to its new section and keeps the field', async ({
  page,
  context,
  baseURL,
}) => {
  await scenario(context, baseURL);
  await language(page);
  await page.goto('./#/settings/curve?field=control_curve');
  await expect(page).toHaveURL(/#\/settings\/heating\?field=control_curve$/);
  await expect(page.getByTestId('curve-card')).toBeVisible();
  for (const [old, now] of [
    ['room', 'comfort'],
    ['notify', 'alerts'],
    ['versions', 'data'],
    ['mqtt', 'connections'],
    ['pump-duty', 'protection'],
    ['weather', 'house'],
  ] as const) {
    await page.goto(`./#/settings/${old}`);
    await expect(page).toHaveURL(new RegExp(`#/settings/${now}$`));
  }
  await page.goto('./#/settings/features');
  await expect(page).toHaveURL(/#\/settings$/);
  await expect(page.getByTestId('overview-features')).toBeVisible();
});

test.describe('quick save', () => {
  test('the comfort target saves from Settings after a pause, and Undo puts it back', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    const comfort = page.getByLabel('Comfort target', { exact: true });
    const before = await comfort.inputValue();
    const version = versionOf(await sheetVersion(page));
    await page.getByTestId('comfort-stepper-inc').click();
    const toast = page.getByTestId('quick-toast');
    await expect(toast).toContainText('Saved');
    await expect(page.getByTestId('toasts')).toHaveAttribute('role', 'status');
    await expect(page.getByTestId('draft-bar')).toBeHidden();
    await expect.poll(async () => versionOf(await sheetVersion(page))).toBe(version + 1);
    await expect(comfort).not.toHaveValue(before);
    await page.getByTestId('quick-undo').click();
    await expect(toast).toContainText('Change undone');
    await expect.poll(async () => versionOf(await sheetVersion(page))).toBe(version + 2);
    await expect(comfort).toHaveValue(before);
    await page.goto('./#/settings/data');
    await expect(page.getByTestId(`version-${version + 1}`)).toContainText(
      'Quick change from Settings',
    );
    await expect(page.getByTestId(`version-${version + 2}`)).toContainText('Undo quick change');
  });

  test('the comfort target saves from Home at once, and Undo puts it back', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/home');
    const version = versionOf(await sheetVersion(page));
    await page.getByRole('button', { name: /change the comfort temperature/i }).click();
    const sheet = page.getByTestId('comfort-sheet');
    await expect(sheet).toBeVisible();
    await page.getByTestId('comfort-sheet-stepper-dec').click();
    const save = page.getByTestId('comfort-sheet-review');
    await expect(save).toHaveAttribute('data-quick', 'true');
    await expect(save).toHaveText('Save');
    await save.click();
    await expect(sheet).toBeHidden();
    await expect(page.getByTestId('preview-dialog')).toHaveCount(0);
    const toast = page.getByTestId('quick-toast');
    await expect(toast).toContainText('Saved');
    const undo = page.getByTestId('quick-undo');
    await undo.focus();
    await expect(undo).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(toast).toContainText('Change undone');
    await expect.poll(async () => versionOf(await sheetVersion(page))).toBe(version + 2);
    await page.goto('./#/settings/data');
    await expect(page.getByTestId(`version-${version + 1}`)).toContainText(
      'Quick change from Home',
    );
  });

  test('without the admin role the comfort target waits in the draft, in Settings and on Home', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, '.role:operate');
    await language(page);
    await page.route('**/api/v1/config/signals', (route) =>
      route.fulfill({ status: 403, contentType: 'application/json', body: '{"detail":"admin"}' }),
    );
    await page.goto('./#/settings/comfort');
    await page.getByTestId('comfort-stepper-inc').click();
    await expect(page.getByTestId('quick-note-control_comfort_c')).toContainText('admin login');
    await expect(page.getByTestId('draft-count')).toHaveText('1 change');
    await expect(page.getByTestId('quick-toast')).toHaveCount(0);
    await page.getByTestId('draft-discard').click();
    await expect(page.getByTestId('draft-bar')).toBeHidden();

    await page.goto('./#/home');
    await page.getByRole('button', { name: /change the comfort temperature/i }).click();
    await page.getByTestId('comfort-sheet-stepper-inc').click();
    const review = page.getByTestId('comfort-sheet-review');
    await expect(review).toHaveAttribute('data-quick', 'false');
    await review.click();
    await expect(page.getByTestId('quick-fallback')).toContainText('admin login');
    await expect(page.getByTestId('preview-dialog')).toBeVisible();
    await expect(page.getByTestId('preview-apply')).toBeDisabled();
    await page.keyboard.press('Escape');
    await page.getByTestId('draft-discard').click();
    await expect(page.getByTestId('draft-bar')).toBeHidden();
  });

  test('with other changes in the draft the comfort target waits for the review', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.goto('./#/settings/comfort');
    await page
      .getByTestId('feature-switch-away')
      .getByRole('switch')
      .first()
      .locator('xpath=..')
      .click();
    await expect(page.getByTestId('draft-count')).toHaveText('1 change');
    await page.getByTestId('comfort-stepper-inc').click();
    await expect(page.getByTestId('quick-note-control_comfort_c')).toContainText('other changes');
    await expect(page.getByTestId('draft-count')).toHaveText('2 changes');
    await expect(page.getByTestId('quick-toast')).toHaveCount(0);
    await expect(
      page.getByTestId('field-control_comfort_c').getByTestId('changed-chip'),
    ).toBeVisible();

    await page.goto('./#/home');
    await page.getByRole('button', { name: /change the comfort temperature/i }).click();
    await page.getByTestId('comfort-sheet-stepper-inc').click();
    const review = page.getByTestId('comfort-sheet-review');
    await expect(review).toHaveAttribute('data-quick', 'false');
    await expect(review).toHaveText('Check and apply');
    await review.click();
    await expect(page.getByTestId('quick-fallback')).toContainText('other changes');
    await expect(page.getByTestId('preview-dialog')).toBeVisible();
    await page.keyboard.press('Escape');
    await page.getByTestId('draft-discard').click();
    await expect(page.getByTestId('draft-bar')).toBeHidden();
  });
});

test.describe('quick save under the service’s apply limits', () => {
  test('edits made while the service asks to wait are applied together as one version', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, '.apply:6');
    await language(page);
    await page.goto('./#/settings/comfort');
    const comfort = page.getByLabel('Comfort target', { exact: true });
    const start = Number(await comfort.inputValue());
    const first = (await versions(page))[0]!.version;
    const step = page.getByTestId('comfort-stepper-inc');
    const toast = page.getByTestId('quick-toast');
    await step.click();
    await expect(toast).toContainText('Saved');
    await step.click();
    await expect(toast).toContainText(/Saving in \d s…/);
    await expect(page.getByTestId('strip-draft')).toHaveAttribute('data-quick', 'waiting');
    await expect(page.getByTestId('strip-draft')).toContainText(/Saving in \d s…/);
    await expect(page.getByTestId('draft-quick')).toContainText(/Saving in \d s…/);
    await step.click();
    await expect(page.getByTestId('draft-count')).toHaveText('1 change');
    await expect(toast).toContainText('Saved', { timeout: 10_000 });
    await expect(page.getByTestId('draft-bar')).toBeHidden();
    await expect(toast).toHaveCount(1);
    const list = await versions(page);
    expect(list.map((v) => v.version).slice(0, 3)).toEqual([first + 2, first + 1, first]);
    expect(await stored(page, 'control_comfort_c')).toBeCloseTo(start + 0.3, 5);
  });

  test('Undo right after a save waits for the service, counting down, then applies', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, '.apply:4');
    await language(page);
    await page.goto('./#/settings/comfort');
    const comfort = page.getByLabel('Comfort target', { exact: true });
    const before = await comfort.inputValue();
    await page.getByTestId('comfort-stepper-inc').click();
    const toast = page.getByTestId('quick-toast');
    await expect(toast).toContainText('Saved');
    await page.getByTestId('quick-undo').click();
    await expect(toast).toContainText(/Undoing in \d s…/);
    await expect(page.getByTestId('strip-draft')).toContainText(/Undoing in \d s…/);
    await expect(toast).toContainText('Change undone', { timeout: 10_000 });
    await expect(comfort).toHaveValue(before);
    expect((await versions(page))[0]!.comment).toBe('Undo quick change');
  });

  test('an undo still applies after its toast is closed and the page reloaded', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, '.apply:6');
    await language(page);
    await page.goto('./#/settings/comfort');
    const comfort = page.getByLabel('Comfort target', { exact: true });
    const before = await comfort.inputValue();
    await page.getByTestId('comfort-stepper-inc').click();
    const toast = page.getByTestId('quick-toast');
    await expect(toast).toContainText('Saved');
    const saved = (await versions(page))[0]!.version;
    await page.getByTestId('quick-undo').click();
    await expect(toast).toContainText(/Undoing in \d s…/);
    await toast.getByRole('button', { name: 'Close' }).click();
    await expect(toast).toHaveCount(0);
    await page.reload();
    await expect(page.getByTestId('draft-quick')).toContainText(/Undoing in \d s…/);
    await expect
      .poll(async () => (await versions(page))[0]!.version, { timeout: 10_000 })
      .toBe(saved + 1);
    expect((await versions(page))[0]!.comment).toBe('Undo quick change');
    await expect(comfort).toHaveValue(before);
    await expect(page.getByTestId('draft-bar')).toBeHidden();
  });

  test('once the day’s applies are used up the change waits in the draft, said plainly', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, '.apply:0.applies:1');
    await language(page);
    await page.goto('./#/settings/comfort');
    const step = page.getByTestId('comfort-stepper-inc');
    const toast = page.getByTestId('quick-toast');
    await step.click();
    await expect(toast).toContainText('Saved');
    const saved = (await versions(page))[0]!.version;
    await step.click();
    await expect(toast).toContainText('apply it tomorrow');
    await expect(page.getByTestId('quick-note-control_comfort_c')).toContainText(
      'apply it tomorrow',
    );
    await expect(page.getByTestId('draft-count')).toHaveText('1 change');
    await step.click();
    await expect(page.getByTestId('quick-note-control_comfort_c')).toContainText(
      'apply it tomorrow',
    );
    await page.waitForTimeout(1500);
    expect((await versions(page))[0]!.version).toBe(saved);
    await page.getByTestId('draft-discard').click();
    await expect(page.getByTestId('draft-bar')).toBeHidden();
  });

  test('a change from Home that fails after the sheet closed says so and offers the review', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL);
    await language(page);
    await page.route('**/api/v1/config/validate', (route) =>
      route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"busy"}' }),
    );
    await page.goto('./#/home');
    const version = (await versions(page))[0]!.version;
    await page.getByRole('button', { name: /change the comfort temperature/i }).click();
    await page.getByTestId('comfort-sheet-stepper-inc').click();
    await page.getByTestId('comfort-sheet-review').click();
    await expect(page.getByTestId('comfort-sheet')).toBeHidden();
    const toast = page.getByTestId('quick-toast');
    await expect(toast).toContainText('did not answer');
    await page.getByTestId('quick-review').click();
    await expect(page.getByTestId('preview-dialog')).toBeVisible();
    expect((await versions(page))[0]!.version).toBe(version);
    await page.keyboard.press('Escape');
    await page.getByTestId('draft-discard').click();
    await expect(page.getByTestId('draft-bar')).toBeHidden();
  });

  test('undoing back to a value outside the usual range acknowledges the warning', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, baseURL, '.apply:3');
    await language(page);
    const doc = (await (await page.request.get('api/v1/config')).json()) as { version: number };
    const warm = await page.request.put('api/v1/config', {
      headers: HEADERS,
      data: {
        base_version: doc.version,
        changes: { control_summer_off_c: 22.5 },
        comment: 'e2e warm summer',
        acknowledge: ['above_soft_max'],
      },
    });
    expect(warm.status()).toBe(200);
    const puts: number[] = [];
    page.on('response', (response) => {
      if (response.request().method() === 'PUT' && response.url().endsWith('/api/v1/config'))
        puts.push(response.status());
    });
    await page.goto('./#/settings/comfort?field=control_summer_off_c');
    const input = page.getByTestId('field-control_summer_off_c').locator('input');
    await expect(input).toHaveValue('22.5');
    await input.fill('22');
    await input.press('Tab');
    const toast = page.getByTestId('quick-toast');
    await expect(toast).toContainText('Saved', { timeout: 10_000 });
    expect(await stored(page, 'control_summer_off_c')).toBe(22);
    await page.getByTestId('quick-undo').click();
    await expect(toast).toContainText('Change undone', { timeout: 10_000 });
    expect(await stored(page, 'control_summer_off_c')).toBe(22.5);
    expect(puts).not.toContain(422);
    expect(puts.filter((status) => status === 200)).toHaveLength(2);
  });
});

test('connection cards say they save straight away', async ({ page, context, baseURL }) => {
  await scenario(context, baseURL);
  await language(page);
  await page.goto('./#/settings/connections');
  await expect(page.getByTestId('mqtt-card').getByTestId('saves-now')).toHaveText(
    'Saves straight away',
  );
  await expect(page.getByTestId('ha-card').getByTestId('saves-now')).toBeVisible();
  await page.goto('./#/settings/alerts');
  await expect(page.getByTestId('notify-telegram-card').getByTestId('saves-now')).toBeVisible();
});

test('in expert view every editable field is in exactly one section', async ({
  page,
  context,
  baseURL,
}) => {
  test.setTimeout(90_000);
  await scenario(context, baseURL);
  await language(page);
  await page.addInitScript(() => localStorage.setItem('ovenbird.expert', 'on'));
  const schema = (await (await page.request.get('api/v1/config/schema')).json()) as SchemaBody;
  const editable = Object.entries(schema.fields)
    .filter(([, def]) => def.tier !== 'expert' && !def.read_only)
    .map(([id]) => id);
  const where = new Map<string, string[]>();
  for (const section of SECTIONS) {
    await page.goto(`./#/settings/${section}`);
    await expect(page.getByTestId(`rail-${section}`)).toHaveAttribute('aria-current', 'page');
    await expect(page.locator('main [data-field]').first()).toBeAttached();
    await page.waitForTimeout(300);
    const ids = await page
      .locator('main [data-field]:not(tr), main [data-fields]')
      .evaluateAll((nodes) => [
        ...new Set(
          nodes.flatMap((n) => [
            ...(n.getAttribute('data-field') ?? '').split(' '),
            ...(n.getAttribute('data-fields') ?? '').split(' '),
          ]),
        ),
      ]);
    for (const id of ids.filter(Boolean)) where.set(id, [...(where.get(id) ?? []), section]);
  }
  const twice = [...where.entries()].filter(([, sections]) => sections.length > 1);
  expect(twice, 'fields shown in more than one section').toEqual([]);
  const missing = editable.filter((id) => !where.has(id) && !CONDITIONAL.has(id));
  expect(missing, 'editable fields no section shows').toEqual([]);
});
