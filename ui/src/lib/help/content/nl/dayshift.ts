import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'dayshift',
  title: 'Zonnige dagverschuiving',
  lead: 'Experimenteel. Op een zonnige, milde dag gaat het kamerdoel een beetje omhoog en de nacht erna een beetje omlaag, zodat het huis de warmte van de zon opslaat en de pomp ’s nachts minder draait.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Uit, Schaduw of Aan',
      body: 'Kies bij [Instellingen → Verwarming](#/settings/heating) **Uit**, **Schaduw** of **Aan**. In [[shadow|Schaduw]] legt hij alleen vast wat de dagverschuiving zou doen en stuurt hij niets: begin daar. **Aan** vraagt een vinkje dat je een experimentele functie wilt proberen; in de simulator werden huizen met grote ramen op het zuiden er te warm van.',
      target: 'dayshift.switch',
    },
    {
      id: 'times',
      kind: 'know',
      title: 'Dag, nacht en de verschuivingen',
      body: '**Dag begint** en **Dag eindigt** geven het venster waarin het kamerdoel stijgt met **Overdag warmer**. Na een zonnige dag mag de nacht tussen **Nacht begint** en **Nacht eindigt** **’s Nachts koeler** zijn, en is de kamer weer warm op **Weer warm om**, met **Opwarmtijd** als speling. Vloerverwarming heeft zo’n 4 tot 5 uur nodig.',
    },
    {
      id: 'guards',
      kind: 'know',
      title: 'Wanneer hij zich inhoudt',
      body: 'Hij heeft genoeg zon in de verwachting nodig, buiten niet kouder dan de grens die je instelt, een betrouwbare kamertemperatuur en een verse verwachting. Hij blijft erbuiten zolang de [[wood-stove|houtkachelmodus]] of afwezig actief is. De kaart op [Inzichten → Waarom](#/insights/why) zegt wat hij nu doet en wat hem tegenhield.',
    },
  ],
  questions: [
    {
      id: 'try',
      q: 'Hoe probeer ik hem veilig uit?',
      a: 'Zet hem een week of twee op **Schaduw** en kijk wat hij zegt te zullen doen. Zet hem pas op **Aan** als dat past bij hoe jouw huis zich gedraagt.',
    },
  ],
  related: ['setpoint', 'settings/room', 'weather'],
  aliases: ['zon', 'zonnewarmte', 'dagverschuiving', 'experimenteel'],
};
