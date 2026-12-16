import type { Page } from '@playwright/test';

/**
 * Wait for running animations, then return the visible, enabled buttons (`.btn`, links styled as buttons included) whose text has
 * less than 4.5:1 contrast with the first opaque background behind them, as `text: ratio`.
 */
export async function unreadableButtons(page: Page): Promise<string[]> {
  return page.evaluate(async () => {
    const finite = document
      .getAnimations()
      .filter((animation) => animation.effect?.getComputedTiming().iterations !== Infinity);
    await Promise.all(finite.map((animation) => animation.finished.catch(() => undefined)));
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
        return [(parts[0] ?? 0) * 255, (parts[1] ?? 0) * 255, (parts[2] ?? 0) * 255, parts[3] ?? 1];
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
}

/**
 * Wait for running animations, then return the visible text (HTML text and SVG labels) with less contrast than WCAG AA asks
 * (4.5:1, or 3:1 from 24 px or bold 18.66 px) against the backgrounds behind it, as
 * `element "text": ratio`. Only ancestors whose box holds the text's centre count as its
 * background, so a label hanging outside a coloured mark is read against what is under it.
 * Disabled controls, visually hidden text and text over a gradient are left out.
 */
export async function unreadableText(page: Page): Promise<string[]> {
  return page.evaluate(async () => {
    const finite = document
      .getAnimations()
      .filter((animation) => animation.effect?.getComputedTiming().iterations !== Infinity);
    await Promise.all(finite.map((animation) => animation.finished.catch(() => undefined)));
    type Rgba = { r: number; g: number; b: number; a: number };
    const parse = (value: string): Rgba | null => {
      const rgb = value.match(/^rgba?\(([^)]+)\)$/);
      if (rgb?.[1]) {
        const p = rgb[1]
          .split(/[\s,/]+/)
          .filter(Boolean)
          .map(Number);
        return { r: p[0] ?? 0, g: p[1] ?? 0, b: p[2] ?? 0, a: p[3] ?? 1 };
      }
      const srgb = value.match(/^color\(srgb ([^)]+)\)$/);
      if (srgb?.[1]) {
        const p = srgb[1]
          .split(/[\s/]+/)
          .filter(Boolean)
          .map(Number);
        return { r: (p[0] ?? 0) * 255, g: (p[1] ?? 0) * 255, b: (p[2] ?? 0) * 255, a: p[3] ?? 1 };
      }
      return null;
    };
    const over = (top: Rgba, under: Rgba): Rgba => ({
      r: top.r * top.a + under.r * (1 - top.a),
      g: top.g * top.a + under.g * (1 - top.a),
      b: top.b * top.a + under.b * (1 - top.a),
      a: 1,
    });
    const luminance = (c: Rgba) => {
      const f = (v: number) => {
        const s = v / 255;
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      };
      return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
    };
    const found: string[] = [];
    for (const element of document.querySelectorAll<Element>('body *')) {
      const text = [...element.childNodes]
        .filter((node) => node.nodeType === Node.TEXT_NODE)
        .map((node) => node.textContent ?? '')
        .join('')
        .trim();
      if (!text) continue;
      const style = getComputedStyle(element);
      const box = element.getBoundingClientRect();
      if (box.width <= 1 || box.height <= 1 || style.visibility === 'hidden') continue;
      if (style.clip === 'rect(0px, 0px, 0px, 0px)' || style.clipPath === 'inset(50%)') continue;
      if (element.closest(':disabled, [aria-disabled="true"]')) continue;
      let opacity = 1;
      for (let node: Element | null = element; node; node = node.parentElement) {
        opacity *= Number(getComputedStyle(node).opacity);
      }
      if (opacity < 0.1) continue;
      const svg = element instanceof SVGElement;
      const colour = parse(svg ? style.fill : style.color);
      if (!colour) continue;
      const x = box.left + box.width / 2;
      const y = box.top + box.height / 2;
      const layers: Rgba[] = [];
      let gradient = false;
      for (let node: Element | null = element; node; node = node.parentElement) {
        const own = getComputedStyle(node);
        const area = node.getBoundingClientRect();
        if (x < area.left || x > area.right || y < area.top || y > area.bottom) continue;
        if (own.backgroundImage.includes('gradient')) gradient = true;
        const fill = parse(own.backgroundColor);
        if (fill && fill.a > 0) {
          layers.push(fill);
          if (fill.a >= 1) break;
        }
      }
      if (gradient) continue;
      let ground: Rgba = parse(getComputedStyle(document.body).backgroundColor) ?? {
        r: 255,
        g: 255,
        b: 255,
        a: 1,
      };
      if (ground.a < 1) ground = { r: 255, g: 255, b: 255, a: 1 };
      for (const layer of layers.reverse()) ground = over(layer, ground);
      const ink = over({ ...colour, a: colour.a * opacity }, ground);
      const [light, dark] = [luminance(ink), luminance(ground)].sort((a, b) => b - a);
      const ratio = ((light ?? 0) + 0.05) / ((dark ?? 0) + 0.05);
      const size = parseFloat(style.fontSize);
      const large = size >= 24 || (Number(style.fontWeight) >= 700 && size >= 18.66);
      if (ratio < (large ? 3 : 4.5)) {
        found.push(`${element.tagName.toLowerCase()} "${text.slice(0, 40)}": ${ratio.toFixed(2)}`);
      }
    }
    return found;
  });
}
