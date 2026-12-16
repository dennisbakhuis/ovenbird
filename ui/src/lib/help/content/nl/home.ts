import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'home',
  title: 'Thuis',
  lead: 'Hoe warm het huis is, wat de warmtepomp nu doet, en waarom ovenbird om deze watertemperatuur vraagt.',
  art: 'home',
  sections: [
    {
      id: 'verdict',
      kind: 'see',
      title: 'In één oogopslag',
      body: 'De bovenste kaart zegt in één regel hoe het huis is: **Het huis is op temperatuur**, **Aan het opwarmen**, **Warmer dan het doel**, **Aandacht nodig: …**, **Houtkachel brandt, verwarming teruggeschakeld** of **Geen kamertemperatuur**. Hij volgt de [[alarm|alarmen]] (waarschuwing of kritiek), een [[hold|blokkade]], of ovenbird stuurt, het vertrouwen in de kamerwaarde en de [[wood-stove|houtkachelmodus]]. [Status](#/status) toont de alarmen en blokkades. Daaronder, uit de [[forecast|weersverwachting]]: "Vannacht: buiten tot −1 °C. De verwarming gaat door."\n\nHet grote getal is de kamer zoals je [[room-sensor|kamersensor]] die meet, met een pijl voor de trend; de balk toont de [[comfort-band|comfortband]]. De regel eronder zegt hoeveel ovenbird de waarde vertrouwt ([[cooling-authority|vertrouwen in de kamerwaarde]]). **Doel 21,0 °C** is een knop die **Comforttemperatuur** opent.\n\nWat het huis tijdelijk verandert staat als regels in dezelfde kaart: **Zomerstand**, **Afwezig tot …**, een lopende **Boost** en **ovenbird staat op pauze**, en de houtkachelbalk met **Stoppen**.',
      target: 'home.verdict',
    },
    {
      id: 'actions',
      kind: 'do',
      title: 'Snelle acties',
      body: 'Een rij knoppen onder de bovenste kaart: **Comfort − / +** (0,5 K per tik, daarna een korte controle of een snelle opslag met **Ongedaan maken**), **Boost**, **Afwezig**, **Kachel** en **Pauzeer**.\n\nEen functie die uitstaat blijft in de rij, grijs, met **Zet aan**; die link opent de schakelaar in de instellingen. **Pauzeer** vraagt eerst om bevestiging; tijdens de pauze staat op dezelfde knop **Hervat**, dat ook eerst vraagt.',
      steps: [
        'Tik op **Comfort −** of **+**; het venster opent op het nieuwe doel.',
        'Kies **Opslaan**. Bij een snelle opslag geldt de wijziging meteen en biedt de melding **Ongedaan maken**.',
      ],
      target: 'home.actions',
    },
    {
      id: 'boost',
      kind: 'do',
      title: 'Boost',
      body: 'Tijdelijk een warmer (of koeler) kamerdoel, voor 1, 2 of 4 uur. Tik op **Boost**, kies hoeveel (−1, +0,5, +1 of +1,5 K) en hoe lang, en kies **Start**. Zolang hij loopt toont de kaart het doel, de resterende tijd en **Boost stoppen**; de knop draagt de afwijking.\n\nAfwezig beëindigt een lopende boost, en zolang afwezig is ingesteld kan een boost niet starten. De houtkachelmodus en de zomerstand pauzeren de boost; zijn klok loopt door. Zet boost aan bij [Instellingen → Comfort & afwezig](#/settings/comfort?field=control_boost_enabled).',
      steps: ['Tik op **Boost**.', 'Kies hoeveel warmer en hoe lang.', 'Kies **Start**.'],
    },
    {
      id: 'away',
      kind: 'do',
      title: 'Afwezig',
      body: 'Verlaagt het kamerdoel zolang je afwezig bent en warmt het huis op vóór je terugkomt. Tik op **Afwezig**, stel het doel en de dag en tijd van je terugkomst in, en kies **Afwezig instellen**. Zolang afwezig loopt zegt de kaart **Afwezig tot …**; **Het huis warmt op voor je thuiskomst** is het stuk voordat het comfort weer begint. **Ik ben terug** beëindigt het meteen.\n\nKies een moment dat verder weg ligt dan de opwarmtijd, en binnen 60 dagen. Zet afwezig aan bij [Instellingen → Comfort & afwezig](#/settings/comfort?field=control_away_enabled).',
      steps: [
        'Tik op **Afwezig**.',
        'Stel het kamerdoel en de datum en tijd van je terugkomst in.',
        'Kies **Afwezig instellen**.',
      ],
    },
    {
      id: 'summer',
      kind: 'know',
      title: 'Zomermodus',
      body: 'De zomerstand houdt de ruimteverwarming uit als het langzame gemiddelde van de buitentemperatuur hoog genoeg is (standaard 18 °C, met een marge voor het terugschakelen). Thuis zegt dan **Zomerstand: geen ruimteverwarming** met dat gemiddelde, of **eerst het buitengemiddelde verzamelen** in de eerste dagen. Boost en afwezig pauzeren zolang hij actief is.\n\nHij staat uit tot je hem aanzet bij [Instellingen → Comfort & afwezig](#/settings/comfort?field=control_summer_enabled).',
    },
    {
      id: 'forecast',
      kind: 'see',
      title: 'Komende 24 uur',
      body: 'Eén strook met een uur per cel: het uur, een hemelicoon (zon, half bewolkt, bewolkt, nacht) en de temperatuur, ingekleurd van koud naar warm binnen de strook. **Toon als tabel** geeft temperatuur, zonneschijn en bewolking per uur. **Weer** opent de volledige verwachting.\n\nZonder de [[forecast|weersverwachting]] staat er een hint met een link naar [Instellingen → Mijn huis](#/settings/house?field=weather_enabled).',
      target: 'home.forecast',
    },
    {
      id: 'chart',
      kind: 'see',
      title: 'Temperaturen',
      body: 'Drie panelen op één tijdlijn: de kamer tegen de comfortband, het water (aanvoertemperatuur, aanvoer en retour) en de buitentemperatuur. Elk paneel heeft een eigen schaal, zodat kleine veranderingen in de kamer zichtbaar blijven naast grote sprongen in het water.\n\nOver alle panelen gearceerd: een lopende **Boost**, **Afwezig** en, gestippeld, de **Stille uren**; de legenda boven de grafiek noemt wat er te zien is. Kies bovenaan **6 u**, **24 u** of **7 d**. Ga over de grafiek om een moment af te lezen, of gebruik **Toon als tabel**.',
      target: 'home.chart',
    },
    {
      id: 'energy',
      kind: 'see',
      title: 'Energie vandaag',
      body: '**Energie vandaag** is de stroom sinds middernacht, met de geleverde warmte eronder en hetzelfde tijdstip gisteren ernaast. De zeven kleine balken zijn de laatste 7 dagen. **Inzichten** opent [Inzichten → Energie](#/insights) met de week, de maand, de COP en de slijtage van de pomp.\n\n"Vandaag" begint om middernacht in de tijdzone van de service, dezelfde dag als de dagcijfers; staat de service in een andere zone dan jij, dan noemt een regel die.',
      target: 'home.energy',
    },
    {
      id: 'pump',
      kind: 'see',
      title: 'Warmtepomp',
      body: 'Rechtsboven staat wat de pomp doet: Verwarmen, Stand-by, Ontdooien, Warm water, Uit of HeishaMon offline, met het toerental van de [[compressor]] in Hz en een maantje als de [[quiet-mode|fluistermodus]] aan staat. Bij een herkend model noemt het [[defrost|ontdooien]] ook de ontdooimodus, zoals **Ontdooien · modus 2**.\n\nDe kaart is ingeklapt: **Details** toont stroom erin, warmte eruit en de [[cop|COP]], het water ([[inlet|retour]] → [[outlet|aanvoer]], [[delta-t|ΔT]], [[flow|debiet]]) en de laatste 24 uur als vier banen: compressor, [[defrost|ontdooien]], [[dhw|warm water]] en stille modus. **Inzichten → Warmtepomp** heeft de rest. Wat ovenbird vraagt en wat de pomp gebruikt staat bij [Inzichten → Waarom](#/insights/why).',
      without: {
        hotWater: {
          body: 'Rechtsboven staat wat de pomp doet: Verwarmen, Stand-by, Ontdooien, Pomp elders bezig, Uit of HeishaMon offline, met het toerental van de [[compressor]] in Hz en een maantje als de [[quiet-mode|fluistermodus]] aan staat. Bij een herkend model noemt het [[defrost|ontdooien]] ook de ontdooimodus, zoals **Ontdooien · modus 2**.\n\nDe kaart is ingeklapt: **Details** toont stroom erin, warmte eruit en de [[cop|COP]], het water ([[inlet|retour]] → [[outlet|aanvoer]], [[delta-t|ΔT]], [[flow|debiet]]) en de laatste 24 uur. Drie banen laten zien wanneer de compressor draaide, wanneer de pomp [[defrost|ontdooide]] en wanneer ze in de stille modus stond; een vierde toont wanneer de pomp elders bezig was. **Inzichten → Warmtepomp** heeft de rest. Wat ovenbird vraagt en wat de pomp gebruikt staat bij [Inzichten → Waarom](#/insights/why).',
        },
      },
      target: 'home.pump',
    },
  ],
  questions: [
    {
      id: 'reports-differ',
      q: 'Waar zie ik wat ovenbird vraagt en wat de pomp gebruikt?',
      a: 'Bij [Inzichten → Waarom](#/insights/why). ovenbird stuurt een hele graad en controleert daarna wat de pomp terugmeldt. Een minuut of twee na een wijziging kunnen die verschillen, terwijl de opdracht via [[heishamon|HeishaMon]] onderweg is. Zolang ovenbird niet stuurt (Schaduw, uitgezet of een blokkade) kan het langer verschillen: de pomp houdt haar eigen waarde.',
    },
    {
      id: 'idle-cold',
      q: 'De kamer is onder het doel. Waarom staat de pomp dan stand-by?',
      a: 'ovenbird bepaalt de watertemperatuur; de pomp beslist zelf wanneer ze start en stopt, op basis van hoe ver het water van die waarde af zit. Een vloer of radiatoren vol warm water blijven nog een tijd verwarmen, dus even stand-by is normaal en spaart starts. Blijft de kamer te koud, dan verhoogt de [[room-feedback|ruimtecorrectie]] de aanvoertemperatuur stap voor stap.',
    },
    {
      id: 'incomplete',
      q: 'Wat betekent "Onvolledige gegevens" onder Energie vandaag?',
      a: 'Voor minder dan 80 % van vandaag zijn er metingen, bijvoorbeeld na een herstart of een gat bij HeishaMon. De cijfers zijn wat er gemeten is, dus energie en COP kunnen te laag of scheef zijn.',
    },
    {
      id: 'no-forecast',
      q: 'Waarom zie ik geen verwachtingsstrook?',
      a: 'De weersverwachting staat uit. Die is opt-in, omdat ze je afgeronde locatie naar een weerdienst stuurt. Je zet haar aan bij [Instellingen → Mijn huis](#/settings/house?field=weather_enabled).',
    },
    {
      id: 'stove-banner',
      q: 'Wat betekent "Houtkachel: verwarming 3 K teruggeschakeld"?',
      a: 'De [[wood-stove|houtkachelmodus]] staat aan: een kachel verwarmt de kamer met de sensor, dus verlaagt ovenbird de stooklijn met 3 K in plaats van elke kamer af te koelen. De tweede regel zegt of een referentieruimte de rest van het huis bewaakt. Kijkt ovenbird alleen mee, is hij uitgezet of wacht hij, dan zegt de balk wat hij zou doen en dat er niets naar de pomp gaat. **Stoppen** beëindigt hem; de automatische herkenning wacht dan tot de kamer is afgekoeld. Zie [Houtkachel](#/settings/stove).',
    },
  ],
  related: ['setpoint', 'pump', 'weather', 'activity'],
};
