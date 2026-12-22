import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/quiet',
  title: 'Stille modus',
  lead: 'Plan wanneer de buitenunit in stille modus draait, bijvoorbeeld ’s nachts. Stiller betekent ook minder verwarmingsvermogen zolang het tijdvak duurt.',
  art: 'settings',
  sections: [
    {
      id: 'windows',
      kind: 'do',
      title: 'Tijdvakken stille modus',
      body: 'De balk toont de dag van 0 tot 24 uur met je tijdvakken in kleur. Elk tijdvak heeft een begin, een eind en een niveau van 1 tot 3; een hoger niveau is stiller. Een tijdvak dat eindigt voordat het begint, loopt door na middernacht, zoals 22:00 tot 07:00.',
      steps: [
        '**Tijdvak toevoegen** voegt een regel toe, tot vier stuks.',
        '**Van**, **Tot** en **Niveau** stellen hem in.',
        'Het kruisje verwijdert een tijdvak.',
      ],
      target: 'settings/quiet.windows',
    },
    {
      id: 'timezone',
      kind: 'do',
      title: 'Tijdzone',
      body: 'De tijden van de tijdvakken gelden in deze tijdzone. Kies de jouwe uit de lijst, bijvoorbeeld Europe/Amsterdam, zodat 22:00 ook 22:00 op jouw klok is. Onder de balk zie je hoe laat het daar nu is, zoals "Nu 18:27 in Europe/Amsterdam".\n\nWijkt de zone af van die van je browser, dan zegt een waarschuwing dat, met een knop **Gebruik** en de zone van je browser om daarop over te stappen.',
      target: 'settings/quiet.timezone',
    },
    {
      id: 'cost',
      kind: 'know',
      title: 'Wat stille modus kost',
      body: '[[quiet-mode|Stille modus]] begrenst de buitenunit zodat die minder geluid maakt. Op een koude nacht levert de pomp dan misschien minder warmte dan de stooklijn vraagt, en kan het huis iets afkoelen. Kies het laagste niveau dat stil genoeg is.',
    },
    {
      id: 'start',
      kind: 'know',
      title: 'Stil rond een start',
      body: 'Veel warmtepompen laten de compressor de eerste minuten van een run hard draaien, wat de watertemperatuur ook vraagt, en komen pas daarna tot rust. **Stil rond een start** (bij Instellingen → Stille uren) remt dat piekje af met de stille modus.\n\nMet **Instellen vóór de start** aan zet ovenbird het niveau zodra een run stopt, zodat de volgende start al stil is; na de **Stille minuten na een start** gaat hij terug naar je normale niveau (dat van een tijdvak, of uit). Zonder dit volgt de stille modus de start een minuut of meer later.\n\nOnder **Niet onder buitentemperatuur** (standaard −5 °C) wordt hij niet gebruikt, zodat een start in een koude nacht vol vermogen krijgt. Tijdens warm water staat hij uit, en bij ontdooien blijft het niveau zoals het was. Vergelijk de compressorfrequentie in de eerste tien minuten van een run met en zonder op [Signalen](#/advanced/signals).',
      without: {
        hotWater: {
          body: 'Veel warmtepompen laten de compressor de eerste minuten van een run hard draaien, wat de watertemperatuur ook vraagt, en komen pas daarna tot rust. **Stil rond een start** (bij Instellingen → Stille uren) remt dat piekje af met de stille modus.\n\nMet **Instellen vóór de start** aan zet ovenbird het niveau zodra een run stopt, zodat de volgende start al stil is; na de **Stille minuten na een start** gaat hij terug naar je normale niveau (dat van een tijdvak, of uit). Zonder dit volgt de stille modus de start een minuut of meer later.\n\nOnder **Niet onder buitentemperatuur** (standaard −5 °C) wordt hij niet gebruikt, zodat een start in een koude nacht vol vermogen krijgt. Bij ontdooien blijft het niveau zoals het was. Vergelijk de compressorfrequentie in de eerste tien minuten van een run met en zonder op [Signalen](#/advanced/signals).',
        },
      },
    },
    {
      id: 'who',
      kind: 'know',
      title: 'Wie de stille modus instelt',
      body: 'Met minstens één tijdvak, of met stil rond een start aan, stelt ovenbird de stille modus op de pomp in: het niveau van het tijdvak binnen een tijdvak, het startniveau rond een start, anders uit. Verander je hem dan op de afstandsbediening van Panasonic, dan kan dat tellen als [[foreign-writer|vreemde schrijver]] en een blokkade starten.\n\nZonder tijdvakken en met stil rond een start uit komt ovenbird niet aan de stille modus.',
    },
    {
      id: 'defrost',
      kind: 'know',
      title: 'Stilteniveau tijdens ontdooien',
      body: 'Onder **Stil rond een start** bepaalt **Stilteniveau tijdens ontdooien** wat er gebeurt terwijl de pomp ontdooit. **Niveau houden** (standaard) laat de stille modus zoals hij is. **Gepland niveau (zoals HeishaMoNR)** zet het niveau dat de tijdvakken of de startregel vragen, ook tijdens het ontdooien.',
    },
  ],
  questions: [
    {
      id: 'loud',
      q: 'Waarom is de pomp niet stil tijdens een tijdvak?',
      a: 'Kijk eerst naar de tijdzone. Stille modus maakt de unit zachter, niet geluidloos; niveau 3 is het stilst. Het signaal **Stille modus** bij [Signalen](#/advanced/signals) toont wat de pomp meldt.',
    },
    {
      id: 'stop',
      q: 'Hoe stop ik het schema?',
      a: 'Verwijder alle tijdvakken en pas toe. Doe dat buiten een tijdvak, als ovenbird de stille modus al heeft uitgezet: daarna stelt hij de stille modus helemaal niet meer in.',
    },
  ],
  related: ['pump', 'settings/behaviour'],
};
