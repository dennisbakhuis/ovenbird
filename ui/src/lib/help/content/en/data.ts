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
      id: 'presets',
      kind: 'know',
      title: 'What the four choices mean',
      body: '**Short** keeps about a month of detail. **Standard** (the default) keeps 90 days of 1-minute data. **Long** keeps a year of detail. **Unlimited** keeps everything and keeps growing, so watch the disk. The hourly averages stay forever in every choice and the 15-minute averages too, except in Short (a year), which is why charts over years still work after the raw samples are gone. Under **Advanced** on the card, five fields set each resolution on its own (raw samples, 1-minute, 15-minute and hourly averages, and the journal of decisions); 0 keeps forever, anything else is at least one day. A change takes effect within a minute, without a restart.',
    },
    {
      id: 'sizes',
      kind: 'see',
      title: 'Sizes, downloads and the yearly archive',
      body: 'Sizes, the expected growth and every download live on [Advanced → Data](#/advanced/data), together with the yearly archive of frozen months.',
    },
    {
      id: 'archive-switch',
      kind: 'do',
      title: 'The yearly archive',
      body: 'Every finished month is frozen into a zip of its own, independent of the retention, in the data folder. **Yearly archive** here switches that on or off (on by default; administrators only). Downloads, single months and deleting are on [Advanced → Data](#/advanced/data).',
    },
    {
      id: 'paths',
      kind: 'know',
      title: 'Where the data lives',
      body: 'Everything ovenbird stores sits in one **Data folder** (`OVENBIRD_DATA_DIR`): the settings database, the history, the journals, the yearly archive and a regular snapshot for backups. Back that folder up. It is read-only on this page because the installation decides it; the installation fields on this page also show the web UI folder, the configuration seed file, the log level and the safety band declaration, each with its variable. The help on installation fields explains them.',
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
      id: 'space',
      q: 'The database is still big after I shortened the retention.',
      a: 'The file only shrinks when it is rebuilt. Press **Free space now** on [Advanced → Data](#/advanced/data); it needs free disk space of about twice the database.',
    },
    {
      id: 'backup',
      q: 'How do I back up my settings and history?',
      a: 'Settings: **Export settings** under the versions on this page gives a file without passwords or tokens. History: **Full archive** on [Advanced → Data](#/advanced/data) (administrators), or a copy of the data folder.',
    },
    {
      id: 'privacy',
      q: 'Is the history private?',
      a: 'It stays on your installation. It holds room and water temperatures and the decisions of the controller, which over weeks show when the house is occupied, heated or empty. Share an export with care.',
    },
  ],
  related: ['settings/versions', 'system/data', 'settings/installation', 'settings'],
  aliases: ['backup', 'retention', 'export', 'archive'],
};
