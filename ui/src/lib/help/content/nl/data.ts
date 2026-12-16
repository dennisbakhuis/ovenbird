import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'data',
  title: 'Data & back-up',
  lead: 'Hoe lang ovenbird zijn historie bewaart, en de versies en de back-up van je instellingen.',
  art: 'settings',
  sections: [
    {
      id: 'retention',
      kind: 'do',
      title: 'Hoe lang de historie wordt bewaard',
      body: 'Kies **Kort**, **Standaard**, **Lang** of **Onbeperkt**; elke kaart toont de databasegrootte die erbij hoort. Een vijfde kaart **Eigen keuze** verschijnt als je eigen waarden bij geen van de vier passen. De vijf bewaartermijnen staan onder **Geavanceerd**. Een bewaartermijn die de installatie vastlegt, staat op slot.',
      target: 'data.retention',
    },
    {
      id: 'sizes',
      kind: 'see',
      title: 'Groottes, downloads en het jaararchief',
      body: 'Groottes, de verwachte groei en alle downloads staan op [Geavanceerd → Data](#/advanced/data), samen met het jaararchief van bevroren maanden.',
    },
    {
      id: 'versions',
      kind: 'know',
      title: 'Versies, back-up en vergrendelde instellingen',
      body: 'Onder de bewaarkaart: elke bewaarde [[config-version|versie]] van je instellingen met **Deze versie herstellen**, **Instellingen exporteren** en **Importeren uit bestand…**, en de instellingen die de installatie vastlegt. De details staan in de uitleg Versies en back-up (open die via het register).',
    },
  ],
  questions: [
    {
      id: 'privacy',
      q: 'Is de historie privé?',
      a: 'Ze blijft op je installatie. Ze bevat kamer- en watertemperaturen en de beslissingen van de regeling, die over weken laten zien wanneer het huis bewoond, verwarmd of leeg is. Deel een export met zorg.',
    },
  ],
  related: ['settings/versions', 'system/data', 'settings'],
  aliases: ['back-up', 'backup', 'bewaartermijn', 'export', 'archief'],
};
