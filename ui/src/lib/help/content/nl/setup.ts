import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'setup',
  title: 'Installatiegids',
  lead: 'Acht korte stappen om ovenbird klaar te maken, en de weg van meekijken naar het overnemen van de warmtepomp. Niets is geblokkeerd: doe de stappen in elke volgorde.',
  art: 'welcome',
  sections: [
    {
      id: 'guide',
      kind: 'see',
      title: 'De acht stappen',
      body: 'Elke stap heeft een status: **Klaar** (ovenbird ziet dat het in orde is), **Te doen**, **Optioneel** of **Overgeslagen**. De eerste, derde, vierde en vijfde stap zijn nodig voordat ovenbird overneemt: de verbinding met de warmtepomp, een kamerthermometer die verse waarden meldt, het soort verwarming en de stooklijn. Home Assistant, weer, meldingen en comfort zijn optioneel; met **Overslaan** telt een stap die je niet wilt als klaar.\n\nDe knop van een stap opent de juiste instelling. Een link **Terug naar de installatiegids** brengt je terug. De stooklijn is klaar zodra je hem hebt aangepast; is hij goed zoals hij is, vink dan **Mijn stooklijn is goed** aan.',
      target: 'setup.guide',
    },
    {
      id: 'phases',
      kind: 'see',
      title: 'Meekijken, proefperiode, ovenbird regelt',
      body: 'Het spoor onder de stappen laat zien waar ovenbird staat. Bij **Meekijken** leest het de warmtepomp en beslist het, maar stuurt niets. In de **proefperiode** regelt het de warmtepomp en vergelijk je de eerste week met eerder. Is de proef klaar, dan **regelt ovenbird**. De checklist eronder bevat wat nog nodig is voor de overname; de details staan in [Geavanceerd → Overstap](#/advanced/golive).',
      target: 'setup.phases',
    },
    {
      id: 'status',
      kind: 'know',
      title: 'Waar de gids opduikt',
      body: 'Zolang ovenbird niet op Automatisch staat en een verplichte stap openstaat, toont [Status](#/status) een kaart **Installatie n/8: verder**. Is alles wat verplicht is klaar, of staat ovenbird op Automatisch, dan verdwijnt de kaart. De gids blijft hier voor later.',
    },
  ],
  related: ['switching', 'system/trial', 'activity'],
  aliases: ['eerste keer', 'installeren', 'beginnen'],
};
