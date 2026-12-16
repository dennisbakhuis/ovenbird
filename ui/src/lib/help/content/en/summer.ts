import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'summer',
  title: 'Summer switch',
  lead: 'Holds space heating off when it has been warm outside for a while, and brings it back when the weather cools down.',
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
      body: 'Home says **Summer switch: no space heating** with the outside average, or **collecting the outside mean first** during the first days after you switch it on.',
    },
    {
      id: 'effects',
      kind: 'know',
      title: 'What it does to other things',
      body: 'While the summer switch holds the heating off, the boost and away targets pause. In the setpoint it shows as the **Summer switch** term: the water stays at its minimum.',
    },
  ],
  questions: [
    {
      id: 'cold-day',
      q: 'A cold day in summer: will the house stay cold?',
      a: 'The average is slow on purpose. When the days cool down, the average drops below the limit by the margin and heating returns. If it should come back sooner, raise **Heating off above** or shorten the **Averaging time**.',
    },
  ],
  related: ['boost', 'away', 'pump', 'settings/room'],
  aliases: ['summer mode', 'heating off', 'zomerstand'],
};
