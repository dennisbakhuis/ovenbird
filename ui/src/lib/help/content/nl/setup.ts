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
      id: 'step-connect',
      kind: 'do',
      title: 'Stap 1: Verbinden met de warmtepomp',
      body: '**Verplicht.** ovenbird leest de pomp via HeishaMon over MQTT. De stap is **Klaar** zodra HeishaMon antwoordt. Open [Verbindingen](#/settings/connections) en vul het adres van je MQTT-broker in (host, poort, gebruikersnaam en wachtwoord als het nodig is) en het **basistopic** van HeishaMon, meestal `panasonic_heat_pump`. Kies **Verbinding testen** voordat je opslaat: het zegt of de broker werkt en of er HeishaMon-gegevens onder dat topic binnenkomen.',
    },
    {
      id: 'step-ha',
      kind: 'do',
      title: 'Stap 2: Home Assistant',
      body: '**Optioneel.** Klaar als de verbinding met Home Assistant er is. Daarmee kun je sensoren van Home Assistant gebruiken, zoals een kamerthermometer, en ovenbird daar zien. Open [Verbindingen](#/settings/connections), vul het adres en een langlevend toegangstoken van een niet-beheerder in, test en sla op. ovenbird leest alleen uit Home Assistant. Sla de stap over als je het niet gebruikt.',
    },
    {
      id: 'step-room',
      kind: 'do',
      title: 'Stap 3: Kamerthermometer',
      body: '**Verplicht.** Klaar als er een sensor is gekozen en zijn waarde vers is. Open [Sensoren](#/settings/sensors) en kies de thermometer in de kamer die het meest telt, meestal de woonkamer. Zonder verse waarde draait ovenbird alleen op de stooklijn en kan hij niet voor de kamer corrigeren. Zie de help over sensoren.',
    },
    {
      id: 'step-emitter',
      kind: 'do',
      title: 'Stap 4: Soort verwarming',
      body: '**Verplicht.** Geef aan hoe het huis wordt verwarmd: vloerverwarming, radiatoren of een mix. Dat stelt verstandige watertemperaturen in (een voorgestelde stooklijn en grenzen). Open [Verwarming](#/settings/heating). De stap is klaar zodra je er een koos, of de installatie hem vastlegt.',
    },
    {
      id: 'step-curve',
      kind: 'do',
      title: 'Stap 5: Stooklijn',
      body: '**Verplicht.** Bekijk de lijn die de buitentemperatuur omzet in een watertemperatuur. Pas hem aan, of vink **Mijn stooklijn is goed** aan als de voorgestelde bij je huis past; de stap is dan klaar (het wordt op dit apparaat onthouden). Open [Verwarming](#/settings/heating).',
    },
    {
      id: 'step-weather',
      kind: 'do',
      title: 'Stap 6: Weer',
      body: '**Optioneel.** Klaar als de voorspelling aan staat en er een locatie is ingesteld. Zo kan ovenbird vooruitkijken en vult het de weerpagina; het is ter informatie en verandert niets aan de regeling. Open [Mijn huis](#/settings/house).',
    },
    {
      id: 'step-notify',
      kind: 'do',
      title: 'Stap 7: Meldingen',
      body: '**Optioneel, maar aanbevolen voordat je overneemt.** Voeg een kanaal voor meldingen toe (ntfy, Telegram of een Home Assistant-meldingsdienst) en stuur een test. De stap is klaar als er een kanaal is en een test aankwam. Open [Alarmen & meldingen](#/settings/alerts). Voeg daar ook de waakhondping toe.',
    },
    {
      id: 'step-comfort',
      kind: 'do',
      title: 'Stap 8: Comfort en stille uren',
      body: '**Optioneel.** Klaar als je de gewenste kamertemperatuur instelde, of stille uren (wanneer de pomp stil moet zijn). Open [Comfort & afwezig](#/settings/comfort) en [Stille uren](#/settings/quiet).',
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
  related: [
    'switching',
    'system/trial',
    'status',
    'settings/sensors',
    'settings/mqtt',
    'settings/notify',
  ],
  aliases: ['eerste keer', 'installeren', 'beginnen'],
};
