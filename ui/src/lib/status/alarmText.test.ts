import { describe, expect, it } from 'vitest';
import { adviceKey, alarmWords } from './alarmText';

const cold = {
  code: 'room_below_floor',
  message: 'room 18.0 °C against a comfort floor of 19.5 °C',
  detail: {},
};

describe('alarm advice', () => {
  it('uses the plain advice of a cold room', () => {
    expect(adviceKey(cold)).toBe('room_below_floor');
    const words = alarmWords(cold, [], 'en');
    expect(words.you).toContain('open windows');
  });

  it.each(['schedule', 'summer', 'stove'])(
    'names ovenbird’s own pump-off for the %s in both languages',
    (cause) => {
      const alarm = { ...cold, detail: { pump_off_by: cause } };
      expect(adviceKey(alarm)).toBe(`room_below_floor_off_${cause}`);
      for (const language of ['en', 'nl'] as const) {
        const plain = alarmWords(cold, [], language);
        const named = alarmWords(alarm, [], language);
        expect(named.now).not.toBeNull();
        expect(named.you).not.toBeNull();
        expect(named.now).not.toBe(plain.now);
        expect(named.you).not.toBe(plain.you);
      }
    },
  );

  it('falls back to the plain advice for an unknown cause or another alarm', () => {
    expect(adviceKey({ ...cold, detail: { pump_off_by: 'meteor' } })).toBe('room_below_floor');
    expect(adviceKey({ code: 'low_flow', detail: { pump_off_by: 'schedule' } })).toBe('low_flow');
  });
});
