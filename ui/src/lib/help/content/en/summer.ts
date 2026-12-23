import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'summer',
  title: 'Summer switch',
  lead: 'Asks for no space heating when it has been warm outside for a while, and brings it back when the weather cools down. The pump itself is switched off only if you ask for that.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Switch it on',
      body: 'It is off until you switch it on in [Settings → Comfort & away](#/settings/comfort). **Heating off above** is the outside temperature (default 18 °C) of the slow average. **Resume below the limit by** adds a margin so it does not switch back and forth, and **Averaging time** sets how slowly the average follows the weather: a day or more means one warm afternoon does not stop the heating.',
      target: 'summer.switch',
    },
    {
      id: 'home',
      kind: 'see',
      title: 'What you see on Home',
      body: 'Home says **Summer switch: no space heating** with the outside average, or **collecting the outside mean first** for one averaging time (a day by default) after you switch it on.',
    },
    {
      id: 'effects',
      kind: 'know',
      title: 'What it does to other things',
      body: 'While the summer switch asks for no space heating, the boost and away targets pause. In the setpoint it shows as the **Summer switch** term: ovenbird asks for the water at its minimum.',
    },
    {
      id: 'power',
      kind: 'know',
      title: 'Switch the pump off too',
      body: 'Off by default. With **Switch the pump off in summer** on, ovenbird also switches the pump off while the summer switch holds the heating off, and on again when it ends. It uses the shortest times from the wood-stove settings. The wall panel always wins: if the pump is off there, ovenbird does nothing, and if you switch it on there, ovenbird leaves it on until the summer period ends. The pump keeps its own frost protection while it has power.',
    },
  ],
  questions: [
    {
      id: 'cold-day',
      q: 'A cold day in summer: will the house stay cold?',
      a: 'The average is slow on purpose. When the days cool down, the average drops below the limit by the margin and heating returns. If it should come back sooner, raise **Heating off above** or shorten the **Averaging time**.',
    },
  ],
  related: ['boost', 'away', 'pump', 'pump-power', 'settings/room'],
  aliases: ['summer mode', 'heating off', 'zomerstand'],
};
