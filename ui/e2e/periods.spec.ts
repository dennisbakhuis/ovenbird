import { expect, test, type BrowserContext, type Page } from '@playwright/test';

test.skip(Boolean(process.env['BASE_URL']), 'Period scenarios run on the mock');

const tag = () => `tag:p${Math.random().toString(36).slice(2, 10)}`;

async function scenario(context: BrowserContext, value: string, baseURL?: string): Promise<void> {
  await context.addCookies([{ name: 'ovenbird_mock', value, url: baseURL ?? 'http://127.0.0.1' }]);
}

test.describe('Insights → Energy by period', () => {
  test.use({ viewport: { width: 1200, height: 1000 } });

  test('shows months, years and seasons with charts and a table', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, tag(), baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    await page.goto('#/insights');
    await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', 'month');
    await expect(page.getByTestId('periods-scatter')).toBeVisible();
    await expect(page.getByTestId('periods-grid')).toHaveCount(0);
    await page.getByTestId('periods-view-season').click();
    await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', 'season');
    await expect(page.getByTestId('periods-curves')).toBeVisible();
    await expect(page.getByTestId('periods-cop')).toContainText('Seasonal COP');
    await page.getByTestId('periods-view-year').click();
    await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', 'year');
    await page.getByTestId('periods-table').locator('summary').click();
    await expect(page.getByTestId('periods-table-body')).toBeVisible();
  });

  test('shows grid and solar figures when the service has them', async ({
    page,
    context,
    baseURL,
  }) => {
    await scenario(context, `${tag()}.periods:grid`, baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    await page.goto('#/insights');
    await expect(page.getByTestId('periods-grid')).toBeVisible();
    await expect(page.getByTestId('periods-solar-share')).toBeVisible();
  });

  test('hides the panel on an older service', async ({ page, context, baseURL }) => {
    await scenario(context, `${tag()}.periods:missing`, baseURL);
    await page.goto('#/insights');
    await expect(page.getByTestId('energy-summary')).toBeVisible();
    await expect(page.getByTestId('periods')).toHaveCount(0);
  });
});

async function textBoxes(page: Page, testid: string) {
  return page.getByTestId(testid).evaluate((root) => {
    const rows: { svg: DOMRect; boxes: { text: string; box: DOMRect }[] }[] = [];
    for (const svg of root.querySelectorAll('svg')) {
      const boxes = [...svg.querySelectorAll('text.label, text.tick')].map((node) => ({
        text: node.textContent ?? '',
        box: node.getBoundingClientRect(),
      }));
      rows.push({ svg: svg.getBoundingClientRect(), boxes });
    }
    return rows.map((row) => ({
      texts: row.boxes
        .filter((b) => b.box.left < row.svg.left - 0.5 || b.box.right > row.svg.right + 0.5)
        .map(
          (b) =>
            `${b.text}:${Math.round(b.box.left - row.svg.left)}:${Math.round(row.svg.right - b.box.right)}`,
        ),
      clipped: row.boxes.filter(
        (b) => b.box.left < row.svg.left - 0.5 || b.box.right > row.svg.right + 0.5,
      ).length,
      overlaps: row.boxes.filter((b, i) =>
        row.boxes.some(
          (o, j) =>
            j > i &&
            b.box.left < o.box.right &&
            o.box.left < b.box.right &&
            b.box.top < o.box.bottom &&
            o.box.top < b.box.bottom,
        ),
      ).length,
    }));
  });
}

for (const [width, name] of [
  [390, 'phone'],
  [1280, 'desktop'],
] as const) {
  test.describe(`Period axes on a ${name}`, () => {
    test.use({ viewport: { width, height: 1000 } });

    for (const view of ['month', 'year', 'season'] as const) {
      test(`labels do not collide or clip in the ${view} view`, async ({
        page,
        context,
        baseURL,
      }) => {
        await scenario(context, tag(), baseURL);
        await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
        await page.goto('#/insights');
        await page.getByTestId(`periods-view-${view}`).click();
        await expect(page.getByTestId('periods-blocks')).toHaveAttribute('data-view', view);
        for (const id of ['periods-hdd', 'periods-cop', 'periods-heat', 'periods-curves']) {
          if ((await page.getByTestId(id).count()) === 0) continue;
          await page.getByTestId(id).scrollIntoViewIfNeeded();
          for (const result of await textBoxes(page, id)) {
            expect(result.clipped, `${id} clipped ${JSON.stringify(result)}`).toBe(0);
            expect(result.overlaps, `${id} overlapping`).toBe(0);
          }
        }
      });
    }
  });
}

test.describe('Period table labels', () => {
  test.use({ viewport: { width: 1200, height: 1000 } });

  test('are localised in English and Dutch', async ({ page, context, baseURL }) => {
    await scenario(context, tag(), baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'nl'));
    await page.goto('#/insights');
    await page.getByTestId('periods-table').locator('summary').click();
    const body = page.getByTestId('periods-table-body');
    await expect(body.locator('tbody th').first()).toHaveText(/november 2026|december 2026/i);
    await expect(body).not.toContainText(/\b20\d\d-\d\d\b(?!\d)/);
    await page.getByTestId('periods-view-season').click();
    await expect(body.locator('tbody th').first()).toHaveText(/20\d\d–\d\d/);
  });

  test('show self-consumption next to the solar figures', async ({ page, context, baseURL }) => {
    await scenario(context, `${tag()}.periods:grid`, baseURL);
    await page.addInitScript(() => localStorage.setItem('ovenbird.language', 'en'));
    await page.goto('#/insights');
    await expect(page.getByTestId('periods-self-consumption')).toBeVisible();
    await page.getByTestId('periods-table').locator('summary').click();
    await expect(page.getByTestId('periods-table-body')).toContainText('Solar used in the house');
  });
});
