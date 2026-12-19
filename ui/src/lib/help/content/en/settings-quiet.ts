import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/quiet',
  title: 'Quiet mode',
  lead: 'Schedule when the outdoor unit runs in quiet mode, for example at night. Quieter also means less heating power while the window lasts.',
  art: 'settings',
  sections: [
    {
      id: 'windows',
      kind: 'do',
      title: 'Quiet mode windows',
      body: 'The bar shows the day from 0 to 24 hours with your windows in colour. Each window has a start, an end and a level from 1 to 3; a higher level is quieter. A window that ends before it starts runs past midnight, like 22:00 to 07:00.',
      steps: [
        '**Add window** adds a row, up to four.',
        '**From**, **Until** and **Level** set it.',
        'The cross removes a window.',
      ],
      target: 'settings/quiet.windows',
    },
    {
      id: 'timezone',
      kind: 'do',
      title: 'Time zone',
      body: 'The window times are read in this time zone. Pick yours from the list, for example Europe/Amsterdam, so 22:00 means 22:00 on your clock. Under the bar you see the time there now, such as "Now 18:27 in Europe/Amsterdam".\n\nWhen the zone differs from the one your browser uses, a warning says so, with a button **Use** and your browser’s zone to switch to it.',
      target: 'settings/quiet.timezone',
    },
    {
      id: 'cost',
      kind: 'know',
      title: 'What quiet mode costs',
      body: '[[quiet-mode]] limits the outdoor unit to lower its sound. On a cold night the pump may then deliver less heat than the curve asks for, and the house can cool a little. Choose the lowest level that is quiet enough.',
    },
    {
      id: 'start',
      kind: 'know',
      title: 'Quiet around a start',
      body: 'Many heat pumps run the compressor fast for the first minutes of a run, whatever the water temperature asks for, and only then settle. **Quiet around a start** (in Settings → Quiet hours) caps that burst with quiet mode.\n\nWith **Set before the start** on, ovenbird sets the level as soon as a run ends, so the next start is already quiet; after the **Quiet minutes after a start** it goes back to your normal level (a window’s level, or off). Without it, quiet mode follows the start by a minute or more.\n\nBelow **Not below outside temperature** (−5 °C by default) it is not used, so a start on a cold night gets full power. During hot water it is off, and a defrost keeps the level it had. Compare the compressor frequency in the first ten minutes of a run with and without it on [Signals](#/advanced/signals).',
      without: {
        hotWater: {
          body: 'Many heat pumps run the compressor fast for the first minutes of a run, whatever the water temperature asks for, and only then settle. **Quiet around a start** (in Settings → Quiet hours) caps that burst with quiet mode.\n\nWith **Set before the start** on, ovenbird sets the level as soon as a run ends, so the next start is already quiet; after the **Quiet minutes after a start** it goes back to your normal level (a window’s level, or off). Without it, quiet mode follows the start by a minute or more.\n\nBelow **Not below outside temperature** (−5 °C by default) it is not used, so a start on a cold night gets full power. A defrost keeps the level it had. Compare the compressor frequency in the first ten minutes of a run with and without it on [Signals](#/advanced/signals).',
        },
      },
    },
    {
      id: 'who',
      kind: 'know',
      title: 'Who sets quiet mode',
      body: 'With at least one window, or with quiet around a start on, ovenbird sets quiet mode on the pump: the window’s level inside a window, the start level around a start, off otherwise. Changing it on the Panasonic remote then can count as a [[foreign-writer]] and start a hold.\n\nWithout windows and with quiet around a start off, ovenbird never touches quiet mode.',
    },
    {
      id: 'defrost',
      kind: 'know',
      title: 'Quiet level during a defrost',
      body: 'Under **Quiet around a start**, **Quiet level during a defrost** chooses what happens while the pump defrosts. **Keep the level** (default) leaves quiet mode as it is. **Scheduled level (as HeishaMoNR)** sets the level that quiet windows or the start rule ask for, also during the defrost.',
    },
  ],
  questions: [
    {
      id: 'loud',
      q: 'Why is the pump not quiet during a window?',
      a: 'Check the time zone first. Quiet mode lowers the sound but does not silence the unit; level 3 is the quietest. The **Quiet mode** signal on [Signals](#/advanced/signals) shows what the pump reports.',
    },
    {
      id: 'stop',
      q: 'How do I stop the schedule?',
      a: 'Remove all windows and apply. Do it outside a window, when ovenbird has switched quiet mode off: after that it no longer sets quiet mode at all.',
    },
  ],
  related: ['pump', 'settings/behaviour'],
};
