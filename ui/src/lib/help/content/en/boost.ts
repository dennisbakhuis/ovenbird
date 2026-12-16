import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'boost',
  title: 'Boost',
  lead: 'A quick, temporary change of the room target from Home: warmer for a visit, cooler for a hot afternoon. It ends by itself.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Switch the boost control on',
      body: 'The **Boost** switch in [Settings → Comfort & away](#/settings/comfort) shows the boost control on Home. Off hides it. **Default boost** and **Default boost length** are used when you start a boost without choosing.',
      target: 'boost.switch',
    },
    {
      id: 'use',
      kind: 'do',
      title: 'Start a boost',
      body: 'On Home, tap **Boost**, pick how much (−1, +0.5, +1 or +1.5 K) and for how long (1, 2 or 4 hours), then **Start**. While it runs the card shows the target, the time left and **Stop boost**.',
      steps: [
        'Tap **Boost** on Home.',
        'Choose how much warmer or cooler and for how long.',
        'Choose **Start**.',
      ],
    },
    {
      id: 'pauses',
      kind: 'know',
      title: 'What pauses or ends a boost',
      body: 'Away, and starting [[wood-stove|wood-stove mode]] by hand, end a running boost; while away is set a boost cannot start. An automatic stove episode and the [summer switch](#/settings/comfort?field=control_summer_enabled) pause it; its clock keeps running, so it may be over when they stop. Switching the boost feature off drops a running boost.',
    },
  ],
  questions: [
    {
      id: 'saved',
      q: 'Does a boost change my comfort temperature?',
      a: 'No. The comfort temperature stays as it was; the boost adds an offset for a while. When it ends, the target is your comfort temperature again.',
    },
  ],
  related: ['away', 'summer', 'home', 'settings/room'],
  aliases: ['warmer', 'cooler', 'temporary', 'offset'],
};
