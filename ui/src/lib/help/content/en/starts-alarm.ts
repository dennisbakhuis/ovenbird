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
      body: 'In [Settings → Alerts & notifications](#/settings/alerts) switch on **Start-count alarm**. It is on by default. **Most starts per hour** (default 4) and **Most starts per day** (default 30) are the limits: the alarm goes off when the hourly limit is exceeded in two hours in a row, or the daily limit within 24 hours. A restart after a defrost is not counted.',
      target: 'starts-alarm.switch',
    },
    {
      id: 'counting',
      kind: 'know',
      title: 'How starts are counted',
      body: 'A start is counted when the compressor goes from stopped to running (at or above its lowest running frequency). The restart after a [[defrost]] is not counted: the pump picks up the run it interrupted, so a run counts once however many defrosts it has. A compressor that is already running when ovenbird starts is not a start. The start times of the last 24 hours are kept, so a restart of ovenbird does not reset the counts.\n\n**Per hour** looks at the last 60 minutes and the 60 minutes before them: the alarm goes off only when **both** hours are above the limit, so one busy hour does not trigger it. **Per day** looks at the last 24 hours. The defaults are 4 per hour and 30 per day.',
    },
    {
      id: 'reading',
      kind: 'see',
      title: 'What the alarm shows',
      body: 'On [Status](#/status) the alarm names the counts and the limit that was exceeded, with advice. It is a **warning**, sent to your notification channels when its severity is above your lowest severity to send ([Alerts](#/settings/alerts)), and it clears when the starts are back within the limits. It only watches: it never changes the heating or stops the pump. The [Pump](#/insights/pump) page shows the starts per day and the run lengths, and [Advanced → Go-live](#/advanced/golive) the share of short runs.',
    },
    {
      id: 'why',
      kind: 'know',
      title: 'Why starts matter',
      body: 'Every start costs efficiency and causes wear. Many starts in a short time is [[short-cycling|short cycling]]: the pump starts, stops early and starts again. The alarm shows on [Status](#/status) and goes to your notification channels like any warning.',
    },
  ],
  questions: [
    {
      id: 'normal',
      q: 'How many starts are normal?',
      a: 'It depends on the weather and the house. In mild weather the pump may start and stop more; in cold weather it runs longer. Several starts an hour for hours on end is not normal: that is [[short-cycling|short cycling]]. The defaults (4 an hour, 30 a day) are a cautious starting point; change them only when you know your house.',
    },
    {
      id: 'what-now',
      q: 'The alarm went off. What can I do?',
      a: 'Check that **Minimum run** and **Slow start** are on in [Pump protection](#/settings/protection), that the heating curve is not too low, and that the room sensor works. If it keeps happening, ask your installer for advice.',
    },
  ],
  related: ['settings/behaviour', 'settings/notify', 'status'],
  aliases: ['short cycling', 'starts per hour', 'compressor starts'],
};
