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
      id: 'modes',
      kind: 'know',
      title: 'The modes: shadow, auto, off',
      body: 'ovenbird runs in one of three modes. **[[shadow|Shadow]]**: it reads the pump and decides but sends nothing, so you can compare it with your current controller. **[[auto-mode|Auto]]**: it controls the pump. **Off** (switched off or paused): it keeps deciding but sends nothing, like Shadow. The installation sets a ceiling (`OVENBIRD_CONTROL_MODE`) the app cannot go above; the app can go down and back up. Auto also needs the permission to send commands and a command broker that is on the list: see the gates on [Access & API](#/advanced/access).',
      target: 'advanced.modes',
    },
    {
      id: 'roles',
      kind: 'know',
      title: 'Roles',
      body: 'What you may do depends on your role: **read** looks only, **operate** also uses the daily controls (pause, boost, away, the wood stove, a test notification, replay), **administrator** changes everything, including settings, pump settings, release of control and keys. What a tab does with your role is noted under it in the list below. The role badge in the top bar shows yours; the help on access and login explains how it is decided.',
    },
    {
      id: 'per-tab',
      kind: 'see',
      title: 'What each tab is for',
      body: '- **Go-live**: the checklist that tells you whether ovenbird is ready to take over, the first weeks compared with before, and releasing control. Mostly administrator.\n- **Shadow**: what ovenbird would send next to what the pump uses, with the episodes where they differ.\n- **Replay**: re-run a past period with other settings to see how the setpoint would have differed (operate to start one).\n- **Signals**: every value ovenbird reads, with its age, and which ones are stale.\n- **Health**: connections, notifications and the watchdog ping, the safety net, and About this installation (the version and the installation fields).\n- **Data**: the size and retention of the history, downloads and the yearly archive. Some downloads are administrator-only.\n- **Access & API**: your role, the login and the publish gates, API keys, the API with its reference, and the AI assistant (MCP). Making keys needs administrator.',
      target: 'advanced.per-tab',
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
    'system/access',
    'system',
    'system/trial',
    'system/shadow',
    'system/replay',
    'system/signals',
    'system/data',
    'settings/installation',
  ],
  aliases: ['expert', 'system'],
};
