import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/device',
  title: 'This device',
  lead: 'The preferences this browser keeps for itself: the language, the theme and expert view. They apply at once and are not part of the settings versions.',
  art: 'settings',
  sections: [
    {
      id: 'about',
      kind: 'know',
      title: 'Only for this browser',
      body: 'Language, theme and expert view are stored in this browser. Another phone or computer has its own. They are not saved on the ovenbird server, not part of the [[config-version|settings versions]] and cannot be rolled back; they also need no administrator rights, so anyone who can open ovenbird can change them for their own device.',
      target: 'settings/device.about',
    },
    {
      id: 'language',
      kind: 'do',
      title: 'Language',
      body: 'Choose **English**, **Nederlands** or **Browser**. With Browser, the app follows the language of your browser and the line below says which one that is. This is the language of the app and of this help. The language of the messages on your phone is a separate setting under [Alerts](#/settings/alerts) (**Language of the messages**).',
      target: 'settings/device.language',
    },
    {
      id: 'theme',
      kind: 'do',
      title: 'Theme',
      body: 'Choose **Device** (follow the light or dark setting of your phone or computer), **Light** or **Dark**.',
      target: 'settings/device.theme',
    },
    {
      id: 'expert',
      kind: 'do',
      title: 'Expert view',
      body: 'Switch on **Expert view** to show the [Advanced](#/advanced) pages (go-live, shadow, replay, signals, health, data, access) and the Commands and Audit tabs of Status. Under each setting it also shows its config key and default, and it lists the tuning internals that the installation fixes, read-only. Normal use needs none of it. Switching it off only hides the pages; nothing is switched off.',
      target: 'settings/device.expert',
    },
    {
      id: 'units',
      kind: 'know',
      title: 'Units',
      body: 'There is no unit switch: ovenbird shows temperatures in °C, power in W or kW, energy in kWh and flow in l/min. Sensors that report °F or K are converted to °C when they arrive.',
    },
    {
      id: 'links',
      kind: 'see',
      title: 'The links on this page',
      body: 'Under the preferences are two shortcuts: the [Setup guide](#/setup) and **About this installation** ([Advanced → Health](#/advanced/health)) with the version, the connections and the installation fields.',
    },
  ],
  questions: [
    {
      id: 'gone',
      q: 'My language or theme went back after clearing the browser data.',
      a: 'They live in the browser. Clearing the site data, or using a private window, forgets them; set them again here.',
    },
  ],
  related: ['settings', 'advanced', 'settings/installation'],
  aliases: ['language', 'taal', 'theme', 'dark mode', 'expert', 'units', 'eenheden', 'browser'],
};
