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
      id: 'presets',
      kind: 'know',
      title: 'Wat de vier keuzes betekenen',
      body: '**Kort** bewaart ongeveer een maand aan detail. **Standaard** (de standaardkeuze) bewaart 90 dagen aan 1-minuutgegevens. **Lang** bewaart een jaar aan detail. **Onbeperkt** bewaart alles en blijft groeien, dus let op de schijf. De uurgemiddelden blijven in elke keuze voor altijd bewaard en de 15-minutengemiddelden ook, behalve bij Kort (een jaar), daarom werken grafieken over jaren nog als de ruwe metingen weg zijn. Onder **Geavanceerd** op de kaart stellen vijf velden elke resolutie apart in (ruwe metingen, 1-minuut-, 15-minuten- en uurgemiddelden, en het logboek van beslissingen); 0 bewaart voor altijd, al het andere is minstens één dag. Een wijziging werkt binnen een minuut, zonder herstart.',
    },
    {
      id: 'sizes',
      kind: 'see',
      title: 'Groottes, downloads en het jaararchief',
      body: 'Groottes, de verwachte groei en alle downloads staan op [Geavanceerd → Data](#/advanced/data), samen met het jaararchief van bevroren maanden.',
    },
    {
      id: 'archive-switch',
      kind: 'do',
      title: 'Het jaararchief',
      body: 'Elke afgelopen maand wordt bevroren in een eigen zip, los van de bewaartermijn, in de gegevensmap. **Jaararchief** hier zet dat aan of uit (standaard aan; alleen beheerders). Downloads, losse maanden en verwijderen staan bij [Geavanceerd → Data](#/advanced/data).',
    },
    {
      id: 'paths',
      kind: 'know',
      title: 'Waar de gegevens staan',
      body: 'Alles wat ovenbird bewaart staat in één **Gegevensmap** (`OVENBIRD_DATA_DIR`): de instellingendatabase, de geschiedenis, de logboeken, het jaararchief en een regelmatige momentopname voor back-ups. Maak een back-up van die map. Op deze pagina is ze alleen-lezen omdat de installatie haar bepaalt; de installatievelden op deze pagina tonen ook de map van de webinterface, het startbestand voor de configuratie, het logniveau en de verklaring over de veiligheidsband, elk met zijn variabele. De help over installatievelden legt ze uit.',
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
      id: 'space',
      q: 'De database is nog groot nadat ik de bewaartermijn verkortte.',
      a: 'Het bestand krimpt pas als het opnieuw wordt opgebouwd. Kies **Ruimte nu vrijmaken** bij [Geavanceerd → Data](#/advanced/data); het vraagt ongeveer twee keer de database aan vrije schijfruimte.',
    },
    {
      id: 'backup',
      q: 'Hoe maak ik een back-up van mijn instellingen en geschiedenis?',
      a: 'Instellingen: **Instellingen exporteren** onder de versies op deze pagina geeft een bestand zonder wachtwoorden of tokens. Geschiedenis: **Volledig archief** bij [Geavanceerd → Data](#/advanced/data) (beheerders), of een kopie van de gegevensmap.',
    },
    {
      id: 'privacy',
      q: 'Is de historie privé?',
      a: 'Ze blijft op je installatie. Ze bevat kamer- en watertemperaturen en de beslissingen van de regeling, die over weken laten zien wanneer het huis bewoond, verwarmd of leeg is. Deel een export met zorg.',
    },
  ],
  related: ['settings/versions', 'system/data', 'settings/installation', 'settings'],
  aliases: ['back-up', 'backup', 'bewaartermijn', 'export', 'archief'],
};
