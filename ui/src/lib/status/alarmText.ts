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

/**
 * What an alarm means in plain words, what ovenbird does about it and what you can do: the
 * monitor's own sentence (or the translated service message in Dutch), falling back to the
 * service's message, then the advice texts of the alarm code.
 */
export function alarmWords(
  alarm: Pick<Alarm, 'code' | 'message'>,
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
    now: say(`alarmNow_${alarm.code}`) ?? null,
    you: say(`alarmYou_${alarm.code}`) ?? null,
  };
}
