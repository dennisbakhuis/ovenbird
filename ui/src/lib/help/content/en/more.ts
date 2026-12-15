import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'more',
  title: 'More',
  lead: 'The fifth tab of the phone’s bottom bar: the setup guide, help and About, and in expert view the Advanced pages.',
  art: 'welcome',
  sections: [
    {
      id: 'links',
      kind: 'see',
      title: 'The pages',
      body: '- **Setup guide**: the checks before ovenbird takes over the pump, each linking to the page with its facts.\n- **Help**: opens this help.\n- **About**: the control mode and whether HeishaMon is online; it opens Advanced → Health with the health checks, notifications, safety net and the installation details.\n- In **expert view** a list of the Advanced pages follows: Go-live, Shadow, Replay, Signals, Health and Data.',
      target: 'more.links',
    },
    {
      id: 'badge',
      kind: 'know',
      title: 'The alarm badge',
      body: 'The badge with the number of alarms sits on **Status**, not on More. It takes the colour of the most serious alarm: red for critical, amber for a warning, blue for information only. No badge: no alarms.',
    },
    {
      id: 'expert',
      kind: 'do',
      title: 'Expert view',
      body: 'Switch **Expert view** on under the gear at the top to see the Advanced pages here and the Commands and Audit tabs on Status. It is remembered on this device only and is off by default.',
    },
    {
      id: 'help',
      kind: 'know',
      title: 'Help on every page',
      body: 'The **?** at the top opens help for the page you are on; on a keyboard, press **?**. **Show me** points at the part of the page a section is about.',
    },
  ],
  questions: [
    {
      id: 'desktop',
      q: 'Where are these pages on a computer?',
      a: 'A wide screen has no More: Home, Insights, Status and Settings sit in the top bar, with Advanced next to them in expert view. The setup guide is under the gear at the top right, and About opens from the version next to the logo.',
    },
    {
      id: 'badge-stays',
      q: 'How do I make the badge go away?',
      a: 'Alarms clear by themselves when their cause is gone. [Status](#/status) shows what is still on and why.',
    },
  ],
  related: ['activity', 'system', 'settings'],
};
