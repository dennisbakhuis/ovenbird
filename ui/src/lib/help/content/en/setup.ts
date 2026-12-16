import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'setup',
  title: 'Setup guide',
  lead: 'Eight short steps to get ovenbird ready, and the road from watching to taking over the pump. Nothing is blocked: work through the steps in any order.',
  art: 'welcome',
  sections: [
    {
      id: 'guide',
      kind: 'see',
      title: 'The eight steps',
      body: 'Each step has a state: **Done** (ovenbird sees it is in order), **To do**, **Optional** or **Skipped**. The first, third, fourth and fifth steps are needed before ovenbird takes over: the connection to the heat pump, a room thermometer that reports fresh values, the heating type and the heating curve. Home Assistant, weather, notifications and comfort are optional; **Skip** one you do not want and it counts as done.\n\nThe button of a step opens the exact setting. A link **Back to the setup guide** brings you back. The heating curve is done once you changed it; if it is fine as it is, tick **My heating curve is fine**.',
      target: 'setup.guide',
    },
    {
      id: 'phases',
      kind: 'see',
      title: 'Watching, trial run, in control',
      body: 'The track under the steps shows where ovenbird is. In **Watching** it reads the pump and decides, but sends nothing. In the **Trial run** it controls the pump and you compare the first week with before. When the trial is done, **ovenbird is in control**. The checklist below holds what is still needed before go-live; the details are in [Advanced → Go-live](#/advanced/golive).',
      target: 'setup.phases',
    },
    {
      id: 'status',
      kind: 'know',
      title: 'Where the guide shows up',
      body: 'While ovenbird is not in Auto and a required step is open, [Status](#/status) shows a card **Setup n/8: continue**. Once everything required is done, or ovenbird is in Auto, the card goes away. The guide stays here for later.',
    },
  ],
  related: ['switching', 'system/trial', 'activity'],
  aliases: ['first run', 'onboarding', 'wizard', 'getting started'],
};
