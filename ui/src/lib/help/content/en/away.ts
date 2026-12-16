import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'away',
  title: 'Away',
  lead: 'Lowers the room target while you are away and has the house warm again when you return.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Switch the away control on',
      body: 'The **Away** switch in [Settings → Comfort & away](#/settings/comfort) shows the away control on Home. Off hides it. **Room target while away** is the temperature kept meanwhile, between 10 and 20 °C and below your comfort temperature. **Warm again before you return** (default 6 hours) is how long before your return the house goes back to the comfort temperature: floor heating is slow, so allow hours. Switching the away feature off drops a running away.',
      target: 'away.switch',
    },
    {
      id: 'use',
      kind: 'do',
      title: 'Set away from Home',
      body: 'Tap **Away**, set the target and the day and time you are back, then **Set away**. While it runs the card says **Away until …**; **Warming up for your return** is the stretch before comfort starts again. **I’m back** ends it at once.\n\nPick a moment more than the warm-up lead (6 hours by default) from now, and within 60 days. The away target must be below the comfort temperature.',
      steps: [
        'Tap **Away** on Home.',
        'Set the room target and the date and time you are back.',
        'Choose **Set away**.',
      ],
    },
    {
      id: 'effects',
      kind: 'know',
      title: 'What away changes',
      body: 'Away ends a running [boost](#/settings/comfort?field=control_boost_enabled) and blocks a new one. The sun day shift stays out of the way, and the summer switch pauses the away target while it holds the heating off.',
    },
  ],
  questions: [
    {
      id: 'late',
      q: 'I come back earlier than planned.',
      a: 'Tap **I’m back** on Home. The house starts warming up straight away, but floor heating needs time.',
    },
  ],
  related: ['boost', 'summer', 'home', 'settings/room'],
  aliases: ['holiday', 'vacation', 'absent'],
};
