import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'start',
  title: 'Start here',
  lead: 'What ovenbird does with your heat pump, who is in control right now, what happens if ovenbird stops, and where to look first.',
  art: 'welcome',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'What ovenbird does',
      body: 'Every minute ovenbird works out one number: the water temperature for the pump, the [[setpoint]]. It starts from the [[heating-curve|heating curve]] for the outside temperature and adds [[room-feedback|room correction]] when the room is colder or warmer than your comfort temperature.\n\novenbird sends that number through [[heishamon|HeishaMon]] and checks that the pump took it. The pump itself still decides when to start and stop.',
    },
    {
      id: 'modes',
      kind: 'know',
      title: 'The modes',
      body: '- **Auto**: ovenbird reads the pump, decides and sends ([[auto-mode]]).\n- **Shadow**: it reads and decides every minute but never sends ([[shadow]]). The pump runs on its own settings or on another controller.\n- **Switched off**: ovenbird sends nothing until you switch it on; it keeps reading and deciding.\n- **Off**: it neither decides nor sends.\n\nThe mode chip in the top bar opens the mode sheet with the details.',
    },
    {
      id: 'who',
      kind: 'see',
      title: 'Who controls the pump',
      body: 'The line under the status bar says in one sentence what ovenbird does right now, for example "ovenbird controls the pump", "ovenbird only watches; another controller writes" or "ovenbird is waiting until 18:25". It follows what really happens, not only the mode ([[control-state]]).\n\nWhenever ovenbird does not send, you see **ovenbird asks** (ovenbird’s value) next to **pump uses** (what the pump runs on).',
    },
    {
      id: 'stops',
      kind: 'know',
      title: 'If ovenbird stops',
      body: 'The pump keeps the last water temperature it received and keeps heating on it: it does not switch off. Only the adjusting stops: no changes for the weather or the room until ovenbird runs again.\n\nAfter a restart ovenbird sends nothing until fresh pump data has arrived, and carries on with what it had learned. A safety rule on HeishaMon itself can keep the water temperature inside a safe band while ovenbird is down; ovenbird writes the rule text for you under [Advanced → Health](#/advanced/health), in the safety net card (switch on expert view first).',
    },
    {
      id: 'first',
      kind: 'do',
      title: 'Where to look first',
      body: 'Start on [Home](#/home). The line at the top sums up the house: "The house is at temperature", "Warming up" or "Needs attention: …".\n\nWhen something is wrong, ovenbird raises an [[alarm]]. The status bar counts them, and [Status](#/status) lists each one, with what ovenbird does about it now and what you can do. Not set up yet? The [Setup guide](#/setup) goes through the checks one by one.',
    },
    {
      id: 'where',
      kind: 'see',
      title: 'Where things are',
      body: '- [Home](#/home): the house now, with quick actions such as Boost and Away.\n- [Insights](#/insights): energy, the heat pump, weather, the house and **Why** the water temperature is what it is.\n- [Status](#/status): alarms, the mode and its switch, holds, commands and audit.\n- [Settings](#/settings): everything you can change. **Search settings** at the top finds a setting by name; **What’s switched on** lists every feature.\n- [Advanced](#/advanced): Go-live, Shadow, Replay, Signals, Health and Data. It shows while [[expert-view|expert view]] is on.\n- [Setup guide](#/setup): the checks before ovenbird takes over.',
    },
    {
      id: 'warmer',
      kind: 'do',
      title: 'Warmer or cooler',
      body: 'Tap the target on Home’s room card ("Target 21.0 °C") to change the comfort temperature in steps of 0.1 °C, or open [Settings → Comfort & away](#/settings/comfort). A change takes effect within about a minute, and every earlier version can be restored.',
    },
  ],
  questions: [
    {
      id: 'notification',
      q: 'Will I get a notification when something is wrong?',
      a: 'Yes, once you set up a channel: Telegram or a Home Assistant notify service in [Settings → Alerts & notifications](#/settings/alerts), or ntfy through the add-on options or the environment. Warnings and critical alarms go to every channel by default; change it under Alerts & notifications, where **Send test** also shows that a message arrives. Without a channel alarms show only in the app: in the status bar, on Home and on [Status](#/status).',
    },
    {
      id: 'fallback',
      q: 'Is there a fallback when ovenbird or the network is down?',
      a: 'The pump keeps the last water temperature it received, so the house stays heated, only without adjustments. On top of that a rule on HeishaMon can keep the pump inside the [[envelope|safety envelope]] while ovenbird is down. ovenbird renders the rule text for you in [Advanced → Health](#/advanced/health), in the safety net card (switch on expert view first); you paste it on the board. While ovenbird runs, every setpoint stays inside that envelope.',
    },
    {
      id: 'home-assistant',
      q: 'What happens when Home Assistant restarts?',
      a: 'ovenbird keeps running: it is a separate service that talks to the pump through HeishaMon. It reads the room sensor from Home Assistant; without it, it runs on the heating curve and lets a warming correction it built up fade out over 24 hours.',
    },
    {
      id: 'try',
      q: 'Can I try ovenbird without letting it control the pump?',
      a: 'Yes, that is what [[shadow|Shadow]] is for. ovenbird decides every minute next to your current controller, such as Node-RED, without writing anything. [Insights → Why](#/insights/why) shows what ovenbird asks next to what the pump uses.',
    },
  ],
  related: ['switching', 'home', 'status', 'settings', 'advanced'],
  aliases: [
    'who controls',
    'notification',
    'notifications',
    'getting started',
    'overview',
    'navigation',
    'where is',
  ],
};
