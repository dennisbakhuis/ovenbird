import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'advanced',
  title: 'Advanced',
  lead: 'The tools for taking over from another controller and for looking under the hood. Shown while expert view is on (Settings → This device).',
  art: 'system',
  sections: [
    {
      id: 'tabs',
      kind: 'see',
      title: 'The seven tabs',
      body: '- [Go-live](#/advanced/golive): the checklist before ovenbird takes over, the first weeks compared with before, and handing control back.\n- [Shadow](#/advanced/shadow): what ovenbird asks next to what the pump uses, while another controller writes.\n- [Replay](#/advanced/replay): what a past period would have looked like with other settings.\n- [Signals](#/advanced/signals): every value ovenbird reads, with its age.\n- [Health](#/advanced/health): connections, notifications, the safety net and the installation.\n- [Data](#/advanced/data): size, retention and downloads of the history.\n- [Access & API](#/advanced/access): your role, the login, API keys, the API and the AI assistant (MCP).',
      target: 'advanced.tabs',
    },
    {
      id: 'order',
      kind: 'know',
      title: 'In which order',
      body: 'To take over from another controller: watch in [[shadow|Shadow]] for at least 14 days, work through the Go-live checklist, then go live in Auto. The [Setup guide](#/setup) walks you through the same steps.',
    },
  ],
  questions: [
    {
      id: 'expert',
      q: 'Where did the Advanced tab go?',
      a: 'It shows only while [[expert-view|expert view]] is on. Switch it on in [Settings → This device](#/settings/app).',
    },
  ],
  related: [
    'system',
    'system/trial',
    'system/shadow',
    'system/replay',
    'system/signals',
    'system/data',
    'system/access',
  ],
  aliases: ['expert', 'system'],
};
