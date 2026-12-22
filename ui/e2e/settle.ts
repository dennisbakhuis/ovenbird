import type { Page } from '@playwright/test';

/**
 * Wait until the page has stopped moving: fonts loaded, every finite animation and transition
 * finished and two frames painted. Used before screenshots and layout measurements.
 */
export async function settled(page: Page): Promise<void> {
  await page.evaluate(async () => {
    await document.fonts.ready;
    const finite = document
      .getAnimations()
      .filter((animation) => animation.effect?.getComputedTiming().iterations !== Infinity);
    await Promise.all(finite.map((animation) => animation.finished.catch(() => undefined)));
    await new Promise<void>((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
    );
  });
}

/**
 * Wait until `measure` returns the same value for `frames` animation frames in a row, so a late
 * data load or re-render has finished before a layout is taken as the reference.
 */
export async function stable<T>(page: Page, measure: () => Promise<T>, frames = 12): Promise<T> {
  let last = JSON.stringify(await measure());
  let same = 0;
  while (same < frames) {
    await page.evaluate(
      () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve())),
    );
    const next = JSON.stringify(await measure());
    same = next === last ? same + 1 : 0;
    last = next;
  }
  return JSON.parse(last) as T;
}
