import { expect, test, type Page } from '@playwright/test';
import { pinCycleMinute } from './clock';
import { allowedHeight } from './budget';
import { settled } from './settle';
import { sheetVersion } from './sheet';

test.skip(Boolean(process.env['BASE_URL']), 'state-changing flows run against the mock only');

test.use({ viewport: { width: 1400, height: 1000 } });
test.describe.configure({ mode: 'serial' });

const NORMAL_MINUTE = 50;
const COMFORT_PHONE_PX = 3000;
const HEATING_PHONE_PX = 4500;

test.beforeEach(async ({ context, baseURL }) => {
  await pinCycleMinute(context, baseURL, NORMAL_MINUTE);
});

/**
 * Keep quick save out of a flow about the review: the role and the signal list (admin only) do not
 * answer, so the app cannot tell whether the user is an admin and a quick field waits in the draft for
 * the review like any other.
 */
async function reviewOnly(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"busy"}' }),
  );
  await page.route('**/api/v1/config/signals', (route) =>
    route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"busy"}' }),
  );
}

test('switching off and on moves between Auto and Switched off', async ({ page }) => {
  await page.goto('./#/home');
  const chip = page.getByTestId('mode-chip');
  await expect(chip).toHaveAttribute('data-mode', 'auto');
  await chip.click();
  await page.getByTestId('pause').click();
  await expect(chip).toHaveAttribute('data-mode', 'paused');
  await expect(chip).toHaveAttribute('data-control', 'paused');
  await expect(chip).toContainText(
    'Switched off: ovenbird decides but sends nothing until you switch it on',
  );
  await expect(page.getByTestId('sheet-control')).toHaveText(
    'Switched off: ovenbird sends nothing; the pump keeps its last setpoint.',
  );
  await expect(page.getByTestId('control-line')).toHaveAttribute('data-control', 'paused');
  await expect(page.getByTestId('line-pair-would')).toContainText(/ovenbird asks \d+ °C/);
  await expect(page.getByTestId('line-pair-has')).toContainText(/pump uses \d+ °C/);
  await page.getByTestId('resume').click();
  await expect(page.getByTestId('resume-first')).toContainText(
    /First, ovenbird will set the water temperature to \d+ °C \(the pump uses \d+ °C\)/,
  );
  await page.getByTestId('resume-confirm').click();
  await expect(chip).toHaveAttribute('data-mode', 'auto');
});

test('an admin can release the hold', async ({ page }) => {
  await page.goto('./#/status/holds');
  await expect(page.getByTestId('strip-hold')).toBeVisible();
  await page.getByRole('button', { name: 'Release hold' }).click();
  await page.getByLabel('Reason (optional)').fill('checked the remote');
  await page.getByRole('button', { name: 'Release now' }).click();
  await expect(page.getByTestId('no-hold')).toBeVisible();
  await expect(page.getByTestId('strip-hold')).toBeHidden();
});

test('the Status mode card switches ovenbird off and on', async ({ page }) => {
  await page.goto('./#/status');
  const card = page.getByTestId('mode-card');
  const toggle = page.getByTestId('mode-switch');
  const toggleLabel = toggle.locator('xpath=..');
  await expect(card).toHaveAttribute('data-mode', 'auto');
  await expect(toggle).toBeChecked();
  await toggleLabel.click();
  await expect(card).toHaveAttribute('data-mode', 'paused');
  await expect(toggle).not.toBeChecked();
  await toggleLabel.click();
  await expect(page.getByTestId('mode-resume-first')).toBeVisible();
  await page.getByTestId('mode-resume-confirm').click();
  await expect(card).toHaveAttribute('data-mode', 'auto');
  await expect(toggle).toBeChecked();
});

test('Dutch shows its own wording while switched off', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'nl'));
  await page.goto('./#/home');
  await page.getByTestId('mode-chip').click();
  await page.getByTestId('pause').click();
  await expect(page.getByTestId('mode-chip')).toContainText(
    'Uitgezet: ovenbird beslist maar stuurt niets tot je hem aanzet',
  );
  await page.getByTestId('resume').click();
  await page.getByTestId('resume-confirm').click();
  await expect(page.getByTestId('mode-chip')).toHaveAttribute('data-mode', 'auto');
});

test('edit the curve, review it as a picture and apply', async ({ page }) => {
  await page.goto('./#/settings/heating');
  expect(await sheetVersion(page)).toBe('Settings v12');
  await page.getByTestId('point-water-1-inc').click();
  await expect(page.getByTestId('draft-count')).toHaveText('1 change');
  await expect(page.getByTestId('curve-draft')).toBeVisible();
  await expect(page.getByTestId('curve-draft-now')).toBeVisible();
  await expect(page.getByTestId('strip-draft')).toBeVisible();

  await page.getByTestId('draft-review').click();
  const dialog = page.getByTestId('preview-dialog');
  await expect(dialog).toBeVisible();
  const row = page.getByTestId('diff-row-control_curve');
  await expect(row.locator('svg[role="img"]')).toHaveAttribute('aria-label', /largest change \+1/);
  await expect(page.getByTestId('preview-now')).toBeVisible();
  await expect(page.getByTestId('preview-delta')).toHaveText(/K now|no change now/);
  await expect(page.getByTestId('preview-openloop')).toBeVisible();
  await expect(page.getByTestId('preview-identity')).toHaveAttribute('data-ok', 'true');
  await expect(page.getByTestId('preview-openloop').getByTestId('time-chart')).toBeVisible();
  await page.screenshot({ path: 'e2e/shots/flow-review-curve.png' });
  await page.getByTestId('preview-apply').click();

  await expect(dialog).toBeHidden();
  await expect(page.getByTestId('apply-notice')).toContainText('Version 13');
  await expect.poll(() => sheetVersion(page)).toBe('Settings v13');
  await expect(page.getByTestId('strip-draft')).toBeHidden();
  await expect(page.getByTestId('draft-bar')).toBeHidden();
});

test('when the admin role is unknown the comfort target goes through the review', async ({
  page,
}) => {
  await reviewOnly(page);
  await page.goto('./#/settings/comfort');
  await expect(page.getByTestId('comfort-card')).toBeVisible();
  const comfort = page.getByLabel('Comfort target', { exact: true });
  await comfort.fill('22.4');
  await comfort.press('Enter');
  await expect(
    page.getByTestId('field-control_comfort_c').getByTestId('changed-chip'),
  ).toBeVisible();
  await page.getByTestId('comfort-stepper-inc').click();
  await expect(comfort).toHaveValue('22.5');
  await expect(page.getByTestId('draft-count')).toHaveText('1 change');
  await expect(page.getByTestId('quick-note-control_comfort_c')).toContainText('could not tell');
  await expect(page.getByTestId('quick-toast')).toHaveCount(0);

  await page.getByTestId('draft-review').click();
  await expect(page.getByTestId('preview-comfort')).toContainText(
    'Warmer: comfort temperature 21.5 → 22.5 °C.',
  );
  await expect(page.getByTestId('preview-comfort-water')).toBeVisible();
  await expect(page.getByTestId('diff-row-control_comfort_c')).toHaveCount(0);
  await page.getByTestId('preview-details').locator('summary').first().click();
  await expect(page.getByTestId('diff-row-control_comfort_c')).toContainText('22.5');
  await expect(page.getByTestId('diff-row-control_comfort_c')).toContainText('+1 K');
  await expect(page.getByTestId('preview-now')).toBeVisible();
  await page.getByTestId('preview-details').locator('summary').first().click();
  await page.getByTestId('preview-comment').fill('a bit warmer');
  await page.getByTestId('preview-apply').click();

  await expect(page.getByTestId('preview-dialog')).toBeHidden();
  await expect(page.getByTestId('apply-notice')).toContainText(/Version \d+/);
  await expect(comfort).toHaveValue('22.5');
  await expect(page.getByTestId('field-control_comfort_c').getByTestId('changed-chip')).toHaveCount(
    0,
  );
});

test('when the admin role is unknown the comfort temperature on Home goes through the review', async ({
  page,
}) => {
  await reviewOnly(page);
  await page.goto('./#/home');
  const target = page.getByRole('button', { name: /change the comfort temperature/i });
  await expect(target).toHaveText(/Target \d+\.\d °C/);
  await expect(target).toBeEnabled();
  await target.click();
  const sheet = page.getByTestId('comfort-sheet');
  await expect(sheet).toBeVisible();
  const nowText = page.getByTestId('comfort-sheet-now');
  await expect(nowText).toContainText(/Now \d+\.\d °C/);
  const before = Number(/Now (\d+\.\d) °C/.exec((await nowText.textContent()) ?? '')?.[1]);
  const after = (before - 0.2).toFixed(1);
  await expect(page.getByTestId('comfort-sheet-review')).toBeDisabled();
  await page.getByTestId('comfort-sheet-stepper-dec').click();
  await page.getByTestId('comfort-sheet-stepper-dec').click();
  await expect(page.getByTestId('comfort-sheet-review')).toHaveText('Check and apply');
  await expect(page.getByTestId('comfort-sheet-review')).toHaveAttribute('data-quick', 'false');
  await page.getByTestId('comfort-sheet-review').click();
  await expect(sheet).toBeHidden();
  await expect(page.getByTestId('quick-fallback')).toContainText('could not tell');
  const dialog = page.getByTestId('preview-dialog');
  await expect(dialog).toBeVisible();
  await expect(page.getByTestId('preview-comfort')).toContainText(
    `Slightly cooler: comfort temperature ${before.toFixed(1)} → ${after} °C.`,
  );
  await page.screenshot({ path: 'e2e/shots/flow-comfort-home.png' });
  await page.getByTestId('preview-apply').click();
  await expect(dialog).toBeHidden();
  await target.click();
  await expect(page.getByTestId('comfort-sheet-now')).toContainText(`Now ${after} °C`);
  await page.keyboard.press('Escape');
  await expect(sheet).toBeHidden();
});

test('the activity range picker sets the window of the timeline and the tabs', async ({ page }) => {
  const windows: string[] = [];
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.pathname.endsWith('/api/v1/alarms')) windows.push(url.search);
  });
  await page.goto('./#/status');
  const range = page.getByTestId('activity-range');
  await expect(range).toBeVisible();
  await expect(page.getByTestId('activity-range-24h')).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(() => windows.at(-1) ?? '').toMatch(/from=.+&to=/);
  const span = (search: string) => {
    const query = new URLSearchParams(search);
    return (Date.parse(query.get('to') ?? '') - Date.parse(query.get('from') ?? '')) / 3_600_000;
  };
  expect(span(windows.at(-1) ?? '')).toBe(24);
  await page.getByTestId('activity-range-7d').click();
  await expect.poll(() => span(windows.at(-1) ?? '')).toBe(168);
  await expect(page.getByTestId('journal-list')).toContainText('Room too cold');
  await page.getByTestId('activity-range-custom').click();
  await page.getByTestId('activity-range-from').fill('2026-11-01T10:00');
  await page.getByTestId('activity-range-to').fill('2026-11-01T09:00');
  await expect(range.getByRole('alert')).toBeVisible();
  await page.getByTestId('activity-range-to').fill('2026-11-02T10:00');
  await expect(range.getByRole('alert')).toBeHidden();
  await expect.poll(() => span(windows.at(-1) ?? '')).toBe(24);

  await page.goto('./#/status/commands');
  const counters = page.getByTestId('command-counters');
  await expect(page.getByText('Since the service started')).toBeVisible();
  await expect(counters.locator('[data-counter=failed]')).toBeVisible();
  await expect(counters.locator('[data-counter=retried]')).toBeVisible();
});

test('active alarms say what ovenbird does and what you can do', async ({ page }) => {
  await page.goto('./#/status');
  const advice = page.locator('[data-testid^=alarm-advice-]').first();
  await expect(advice).toContainText('ovenbird now:');
  await expect(advice).toContainText('You:');
});

test('quiet mode picks a time zone from a list and offers the browser zone', async ({ page }) => {
  await page.goto('./#/settings/quiet');
  await expect(page.getByTestId('quiet-editor')).toBeVisible();
  const more = page.getByTestId('quiet-zone-more');
  if ((await more.count()) > 0) await more.locator('summary').click();
  const select = page.getByTestId('quiet-timezone');
  await expect(select).toBeVisible();
  await expect(page.getByTestId('quiet-now')).toHaveText(/^Now \d\d:\d\d in [A-Za-z_/]+$/);
  const browser = await page.evaluate(() => Intl.DateTimeFormat().resolvedOptions().timeZone);
  const other = browser === 'Asia/Tokyo' ? 'Europe/Lisbon' : 'Asia/Tokyo';
  await select.selectOption(other);
  await expect(page.getByTestId('quiet-now')).toContainText(other);
  await expect(page.getByTestId('quiet-zone-differs')).toContainText(browser);
  await page.getByTestId('quiet-use-browser').click();
  await expect(select).toHaveValue(browser);
  await expect(page.getByTestId('quiet-zone-differs')).toBeHidden();
  await page.getByTestId('draft-discard').click();
});

test('the section picker replaces the tab row on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 400, height: 860 });
  await page.goto('./#/settings/heating');
  await expect(page.getByTestId('settings-rail')).toBeHidden();
  await page.getByTestId('settings-picker').locator('select').selectOption('quiet');
  await expect(page).toHaveURL(/#\/settings\/quiet$/);
  await expect(page.getByTestId('quiet-editor')).toBeVisible();
});

test('phone page heights stay within budget', async ({ page }) => {
  await page.setViewportSize({ width: 400, height: 860 });
  await page.goto('./#/settings/comfort');
  await expect(page.getByTestId('comfort-card')).toBeVisible();
  await settled(page);
  const room = await page.evaluate(() => document.documentElement.scrollHeight);
  expect(room, 'Comfort height at 400 px').toBeLessThanOrEqual(allowedHeight(COMFORT_PHONE_PX));

  await page.goto('./#/settings/heating');
  await page.getByTestId('emitter-radiators').check();
  await expect(page.getByTestId('preset-diff')).toContainText('Radiators');
  await expect(
    page.getByTestId('preset-diff').getByTestId('diff-row-control_max_supply_c'),
  ).toBeVisible();
  await settled(page);
  await page.screenshot({ path: 'e2e/shots/flow-emitter-switch-phone.png', fullPage: true });
  const emitter = await page.evaluate(() => document.documentElement.scrollHeight);
  expect(emitter, 'Heating height at 400 px with a preset switch').toBeLessThanOrEqual(
    allowedHeight(HEATING_PHONE_PX),
  );
  await page.getByTestId('draft-discard').click();
  await expect(page.getByTestId('draft-bar')).toBeHidden();
});

test('settings work from the keyboard', async ({ page }) => {
  await reviewOnly(page);
  await page.goto('./#/settings/heating');
  const handle = page.getByTestId('curve-handle-1');
  await handle.focus();
  await page.keyboard.press('ArrowUp');
  await expect(page.getByTestId('curve-readout')).toContainText('Point 2');
  await expect(page.getByTestId('draft-count')).toHaveText('1 change');
  await page.keyboard.press('Shift+ArrowDown');
  await expect(handle).toHaveAttribute('aria-valuenow', /34\.5|35\.5/);
  await page.getByTestId('undo-control_curve').focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('draft-bar')).toBeHidden();

  await page.goto('./#/settings/comfort');
  const comfort = page.getByLabel('Comfort target', { exact: true });
  const before = await comfort.inputValue();
  await comfort.focus();
  await page.keyboard.press('ArrowUp');
  await expect(comfort).not.toHaveValue(before);
  const why = page.getByTestId('why-control_comfort_c-button');
  await why.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('why-control_comfort_c')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByTestId('why-control_comfort_c')).toBeHidden();
  await expect(why).toBeFocused();
  await page.getByTestId('draft-review').focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('preview-dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByTestId('preview-dialog')).toBeHidden();
  await page.getByTestId('draft-discard').click();
});

test('a locked field is not editable and names its variable', async ({ page }) => {
  await page.goto('./#/settings/protection');
  const field = page.getByTestId('field-control_min_setpoint_c');
  await expect(field.getByLabel('Minimum water setpoint', { exact: true })).toBeDisabled();
  await expect(field.getByTestId('locked-note')).toContainText('OVENBIRD_CONTROL_MIN_SETPOINT_C');
});

test('the geolocation button is hidden in a non-secure context', async ({ page }) => {
  await page.addInitScript(() =>
    Object.defineProperty(window, 'isSecureContext', { value: false }),
  );
  await page.goto('./#/settings/house');
  await expect(page.getByTestId('weather-location')).toBeVisible();
  await expect(page.getByTestId('use-location')).toHaveCount(0);
});

test.describe('secure context with a mocked position', () => {
  test.use({ geolocation: { latitude: 52.0949, longitude: 5.1234 }, permissions: ['geolocation'] });

  test('"Use my location" fills rounded coordinates and shows the source', async ({ page }) => {
    await page.goto('./#/settings/house');
    await page.getByTestId('use-location').click();
    await expect(page.getByLabel('Latitude', { exact: true })).toHaveValue('52.09');
    await expect(page.getByLabel('Longitude', { exact: true })).toHaveValue('5.12');
    await expect(page.getByTestId('weather-source')).toContainText('this browser');
  });
});

test('a pump setting is written with confirmation and verified', async ({ page }) => {
  await page.goto('./#/insights/pump');
  await page.getByTestId('pump-edit-heat_delta').click();
  await page.getByTestId('pump-input').fill('4');
  await page.getByTestId('pump-confirm-input').fill('4');
  await page.getByTestId('pump-confirm').click();
  await expect(page.getByTestId('command-progress')).toBeVisible();
  await expect(page.getByTestId('command-progress')).toHaveAttribute('data-status', 'verified', {
    timeout: 15_000,
  });
  await expect(page.getByTestId('pump-value-heat_delta')).toContainText('4');
});

test('without a preview endpoint the dialog validates only and still applies', async ({ page }) => {
  await page.route('**/api/v1/config/preview', (route) =>
    route.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"nf"}' }),
  );
  await reviewOnly(page);
  await page.goto('./#/settings/comfort');
  await page.getByLabel('Comfort target', { exact: true }).fill('22.1');
  await page.getByLabel('Comfort target', { exact: true }).press('Enter');
  await page.getByTestId('draft-review').click();
  await expect(page.getByTestId('preview-missing')).toBeVisible();
  await page.screenshot({ path: 'e2e/shots/flow-preview-missing.png' });
  await expect(page.getByTestId('preview-now')).toHaveCount(0);
  await expect(page.getByTestId('preview-comfort')).toContainText('comfort temperature');
  await expect(page.getByTestId('preview-apply')).toBeEnabled();
  await page.getByTestId('preview-apply').click();
  await expect(page.getByTestId('apply-notice')).toContainText('Version');
});

test('a rollback goes through the rollback endpoint and is recorded as one', async ({ page }) => {
  await page.goto('./#/settings/data');
  await expect(page.getByTestId('rollback-11')).toBeVisible();
  const before = await sheetVersion(page);
  await page.getByTestId('rollback-11').click();
  await expect(page.getByTestId('rollback-dialog')).toBeVisible();
  await expect(page.getByTestId('rollback-dialog').getByTestId('diff-table')).toBeVisible();
  await expect(
    page.getByTestId('rollback-dialog').getByTestId('diff-table').locator('li').first(),
  ).toBeVisible();
  await page.screenshot({ path: 'e2e/shots/flow-rollback-dialog.png' });
  await page.getByTestId('rollback-comment').fill('back to 11');
  await page.getByTestId('rollback-confirm').click();
  await expect(page.getByTestId('rollback-dialog')).toBeHidden();
  await expect(page.getByTestId('versions-message')).toContainText('Rolled back');
  await expect.poll(() => sheetVersion(page)).not.toBe(before);
  const newest = Number(before.replace(/\D/g, '')) + 1;
  await expect(page.getByTestId(`version-${newest}`)).toContainText('rollback');
  await expect(page.getByTestId(`version-${newest}`)).toContainText('back to 11');
});

test('a validation error from the server blocks applying and is explained', async ({ page }) => {
  await page.goto('./#/settings/sensors');
  const room = page.locator('select#field-control_room_signal');
  await expect(room).toBeVisible();
  await room.selectOption('');
  await page.getByTestId('draft-review').click();
  await expect(page.getByTestId('preview-errors')).toContainText('room sensor');
  await page.screenshot({ path: 'e2e/shots/flow-preview-errors.png' });
  await expect(page.getByTestId('preview-apply')).toBeDisabled();
});

test('a change applied while switched off says that nothing is sent', async ({
  page,
  context,
  baseURL,
}) => {
  await context.addCookies([
    { name: 'ovenbird_mock', value: 'mode:paused', url: baseURL ?? 'http://127.0.0.1' },
  ]);
  await reviewOnly(page);
  await page.goto('./#/settings/comfort');
  const comfort = page.getByLabel('Comfort target', { exact: true });
  await comfort.fill('21.6');
  await comfort.press('Enter');
  await page.getByTestId('draft-review').click();
  await page.getByTestId('preview-apply').click();
  await expect(page.getByTestId('apply-notice')).toContainText(
    'But ovenbird sends nothing to the pump while it is switched off.',
  );
});
