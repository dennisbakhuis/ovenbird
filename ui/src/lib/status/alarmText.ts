import type { Language } from '$lib/i18n';
import { translateOptional } from '$lib/i18n';
import { monitorText, serviceMessageText } from '$lib/activity/serviceText';
import type { MonitorWithLimit } from '$lib/activity/monitors';
import type { Alarm } from '$lib/core/types';

export interface AlarmWords {
  meaning: string;
  now: string | null;
  you: string | null;
}

const PUMP_OFF_CAUSES = new Set(['schedule', 'summer', 'stove']);

/**
 * The key suffix of an alarm's advice texts: the code, or for a cold room while ovenbird has the
 * pump switched off itself (`detail.pump_off_by`) the code with that cause.
 */
export function adviceKey(alarm: Pick<Alarm, 'code'> & { detail?: Alarm['detail'] }): string {
  const cause = alarm.detail?.['pump_off_by'];
  if (alarm.code === 'room_below_floor' && typeof cause === 'string' && PUMP_OFF_CAUSES.has(cause))
    return `${alarm.code}_off_${cause}`;
  return alarm.code;
}

/**
 * What an alarm means in plain words, what ovenbird does about it and what you can do: the
 * monitor's own sentence (or the translated service message in Dutch), falling back to the
 * service's message, then the advice texts of the alarm code (see `adviceKey`).
 */
export function alarmWords(
  alarm: Pick<Alarm, 'code' | 'message'> & { detail?: Alarm['detail'] },
  monitors: readonly MonitorWithLimit[],
  language: Language,
): AlarmWords {
  const say = (key: string, params?: Record<string, string | number>) =>
    translateOptional(language, key, params);
  const monitor = monitors.find((item) => item.code === alarm.code);
  const composed = monitor ? monitorText(monitor, { say, locale: language }) : null;
  const meaning =
    composed ??
    (language === 'en'
      ? null
      : (say(`alarmText_${alarm.code}`) ??
        serviceMessageText(alarm.message, { say, locale: language }))) ??
    alarm.message;
  return {
    meaning,
    now: say(`alarmNow_${adviceKey(alarm)}`) ?? say(`alarmNow_${alarm.code}`) ?? null,
    you: say(`alarmYou_${adviceKey(alarm)}`) ?? say(`alarmYou_${alarm.code}`) ?? null,
  };
}
