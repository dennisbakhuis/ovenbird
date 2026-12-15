import { describe, expect, it } from 'vitest';
import { adminPasswordShort, type SystemAbout } from './about';

function about(extra: Record<string, unknown>): SystemAbout {
  return { version: '0.6.6', ...extra } as unknown as SystemAbout;
}

describe('adminPasswordShort', () => {
  it('follows the service report', () => {
    expect(adminPasswordShort(about({ admin_password_short: true }))).toBe(true);
    expect(adminPasswordShort(about({ admin_password_short: false }))).toBe(false);
  });

  it('stays quiet without a report', () => {
    expect(adminPasswordShort(about({}))).toBe(false);
    expect(adminPasswordShort(null)).toBe(false);
    expect(adminPasswordShort(undefined)).toBe(false);
  });
});
