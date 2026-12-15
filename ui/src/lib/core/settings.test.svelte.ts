import { afterEach, describe, expect, it, vi } from 'vitest';

function stubStorage(initial: Record<string, string> = {}): Record<string, string> {
  const store: Record<string, string> = { ...initial };
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => store[key] ?? null,
    setItem: (key: string, value: string) => {
      store[key] = value;
    },
  });
  return store;
}

async function freshSettings() {
  vi.resetModules();
  return (await import('./settings.svelte')).settings;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('expert view', () => {
  it('is off by default and remembered on this device', async () => {
    const store = stubStorage();
    const settings = await freshSettings();
    expect(settings.expert).toBe(false);
    settings.setExpert(true);
    expect(settings.expert).toBe(true);
    expect(store['ovenbird.expert']).toBe('on');
    expect((await freshSettings()).expert).toBe(true);
    settings.setExpert(false);
    expect(store['ovenbird.expert']).toBe('off');
  });

  it('ignores an unknown stored value', async () => {
    stubStorage({ 'ovenbird.expert': 'maybe' });
    expect((await freshSettings()).expert).toBe(false);
  });
});
