import { t, tc } from '$lib/core/settings.svelte';
import type { Problem } from './problems';

/**
 * The card title of a problem in the UI language; never a raw service string.
 */
export function problemTitle(problem: Pick<Problem, 'kind' | 'code'>): string {
  const code = problem.code ?? '';
  switch (problem.kind) {
    case 'alarm':
      return tc('alarm_', code);
    case 'hold':
      return code === 'other' ? t('problemHoldTitle') : tc('holdReason_', code);
    case 'link':
      return t(`problemLinkTitle_${code}` as 'problemLinkTitle_mqtt');
    case 'live':
      return t('problemLiveTitle');
    case 'notify':
      return t('problemNotifyTitle');
    default:
      return t('problemSetupTitle');
  }
}
