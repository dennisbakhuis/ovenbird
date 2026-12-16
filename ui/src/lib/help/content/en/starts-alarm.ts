import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'starts-alarm',
  title: 'Start-count alarm',
  lead: 'Raises an alarm when the compressor starts too often. It only watches and never changes the heating.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Switch it on and set the limits',
      body: 'In [Settings → Alerts & notifications](#/settings/alerts) switch on **Start-count alarm**. **Most starts per hour** and **Most starts per day** are the limits: more starts than that raise the alarm.',
      target: 'starts-alarm.switch',
    },
    {
      id: 'why',
      kind: 'know',
      title: 'Why starts matter',
      body: 'Every start costs efficiency and wear. Many starts in a short time is [[short-cycling|short cycling]]: the pump starts, stops early and starts again. The alarm shows on [Status](#/status) and goes to your notification channels like any warning.',
    },
  ],
  questions: [
    {
      id: 'what-now',
      q: 'The alarm went off. What can I do?',
      a: 'Check that **Minimum run** and **Slow start** are on in [Pump protection](#/settings/protection), that the heating curve is not too low, and that the room sensor works. If it keeps happening, ask your installer for advice.',
    },
  ],
  related: ['settings/behaviour', 'settings/notify', 'status'],
  aliases: ['short cycling', 'starts per hour', 'compressor starts'],
};
