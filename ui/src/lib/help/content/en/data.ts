import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'data',
  title: 'Data & backup',
  lead: 'How long ovenbird keeps its history, and the versions and backup of your settings.',
  art: 'settings',
  sections: [
    {
      id: 'retention',
      kind: 'do',
      title: 'How long the history is kept',
      body: 'Pick **Short**, **Standard**, **Long** or **Unlimited**; each card shows the database size it would reach. A fifth **Custom** card appears when your own values match none of them. The five retention fields sit under **Advanced**. A retention set by the installation shows locked.',
      target: 'data.retention',
    },
    {
      id: 'sizes',
      kind: 'see',
      title: 'Sizes, downloads and the yearly archive',
      body: 'Sizes, the expected growth and every download live on [Advanced → Data](#/advanced/data), together with the yearly archive of frozen months.',
    },
    {
      id: 'versions',
      kind: 'know',
      title: 'Versions, backup and locked settings',
      body: 'Below the retention card: every saved [[config-version|version]] of your settings with **Roll back to this version**, **Export settings** and **Import from file…**, and the settings the installation fixes. The details are in the help for Versions and backup (open it from the help index).',
    },
  ],
  questions: [
    {
      id: 'privacy',
      q: 'Is the history private?',
      a: 'It stays on your installation. It holds room and water temperatures and the decisions of the controller, which over weeks show when the house is occupied, heated or empty. Share an export with care.',
    },
  ],
  related: ['settings/versions', 'system/data', 'settings'],
  aliases: ['backup', 'retention', 'export', 'archive'],
};
