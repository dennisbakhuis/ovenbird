import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'insights',
  title: 'Inzichten',
  lead: 'Wat het huis en de warmtepomp deden: eerst de energiecijfers, daarna een tabblad voor de warmtepomp, het weer, het huis en de redenering achter de watertemperatuur.',
  art: 'pump',
  sections: [
    {
      id: 'tabs',
      kind: 'see',
      title: 'De vijf tabbladen',
      body: '- **Energie**: stroom, warmte en rendement, dag voor dag (dit onderwerp).\n- **Warmtepomp**: de waterkring en de pompinstellingen die je zelf kunt wijzigen.\n- **Weer**: de buitentemperatuur en de verwachting.\n- **Huis**: wat ovenbird heeft geleerd over warmteverlies en verwarmen.\n- **Waarom**: hoe de watertemperatuur van dit moment is opgebouwd.\n\nDe uitleg volgt het tabblad waar je bent.',
      target: 'insights.tabs',
    },
    {
      id: 'energy',
      kind: 'see',
      title: 'Energie: vandaag, week, maand',
      body: 'Bovenaan het tabblad Energie wisselen **Vandaag**, **Week** en **Maand** de periode. Je ziet de stroom voor ruimteverwarming, de geleverde warmte, het rendement ([[cop|COP]]) en daarnaast de stroom van warmwaterruns, met de verdeling tussen die twee als zin. De service meldt ontdooien alleen als tijd, niet als energie, dus een ontdooiaandeel in kWh zie je niet.',
      without: {
        hotWater: {
          body: 'Bovenaan het tabblad Energie wisselen **Vandaag**, **Week** en **Maand** de periode. Je ziet de stroom voor ruimteverwarming, de geleverde warmte en het rendement ([[cop|COP]]), plus de stroom van de runs waarin de pomp elders bezig was. De service meldt ontdooien alleen als tijd, niet als energie, dus een ontdooiaandeel in kWh zie je niet.',
        },
      },
      target: 'insights.energy',
    },
    {
      id: 'daily',
      kind: 'see',
      title: 'Cijfers per dag',
      body: 'Eén balk per dag voor de laatste **7 dagen** (Vandaag en Week) of **30 dagen** (Maand): elektriciteit, geleverde warmte, COP, stroom voor warm water, en hoeveel de kamer onder de [[comfort-band|comfortband]] zat (in [[degree-hours|graaduren]]).\n\nDe lichte balk is vandaag, nog bezig. Een lege balk betekent geen gegevens die dag. De cijfers komen uit de eigen schattingen van de pomp voor stroom en warmte.\n\nStarts, looptijd en ontdooiingen staan in de ingeklapte kaart **Slijtage van de pomp** eronder: een paar lange runs slijten de pomp minder dan veel korte (zie [[short-cycling|pendelen]]).',
      without: {
        hotWater: {
          body: 'Eén balk per dag voor de laatste **7 dagen** (Vandaag en Week) of **30 dagen** (Maand): elektriciteit, geleverde warmte, COP, de stroom van runs waarin de pomp elders bezig was, en hoeveel de kamer onder de [[comfort-band|comfortband]] zat (in [[degree-hours|graaduren]]).\n\nDe lichte balk is vandaag, nog bezig. Een lege balk betekent geen gegevens die dag. De cijfers komen uit de eigen schattingen van de pomp voor stroom en warmte.\n\nStarts, looptijd en ontdooiingen staan in de ingeklapte kaart **Slijtage van de pomp** eronder: een paar lange runs slijten de pomp minder dan veel korte (zie [[short-cycling|pendelen]]).',
        },
      },
      target: 'insights.daily',
    },
    {
      id: 'periods',
      kind: 'see',
      title: 'Maanden, jaren en seizoenen',
      body: 'Onder de dagelijkse grafieken laat de keuze **Maanden / Jaren / Seizoenen** dezelfde cijfers per periode zien: [[cop|COP]] en warmte en elektriciteit in kWh, de **graaddagen** tegenover hun **normaalwaarde** (het langjarig gemiddelde van 1991 tot 2020), een spreidingsgrafiek van de warmte per dag tegenover de graaddagen met een trendlijn, en een tabel. Een stookseizoen loopt van augustus tot juli en de COP daarvan is de **seizoens-COP (SCOP)**. In de weergave Seizoenen vergelijken twee lijnen de graaddagen en warmte tot nu toe met het vorige seizoen.\n\nEen graaddag is hoeveel het daggemiddelde buiten onder de basis van 18 °C ligt (aan te passen, met de Nederlandse weging, bij de huisinstellingen). Dagen van voor de start van ovenbird gebruiken de temperatuur uit het weerarchief van Open-Meteo; daarvoor moet de weersverwachting aan staan. Net- en zonnecijfers verschijnen als je die signalen in de instellingen hebt gekozen.',
      target: 'insights.periods',
    },
  ],
  questions: [
    {
      id: 'missing',
      q: 'Het tabblad Energie zegt dat de cijfers niet beschikbaar zijn.',
      a: 'Deze service heeft nog geen energiecijfers, bijvoorbeeld omdat de geschiedenisopslag uit staat. De andere tabbladen werken gewoon.',
    },
    {
      id: 'where',
      q: 'Waar zijn de pagina’s Pomp, Huis en Setpoint gebleven?',
      a: 'Het zijn nu tabbladen van Inzichten: [Warmtepomp](#/insights/pump), [Huis](#/insights/house) en [Waarom](#/insights/why).',
    },
  ],
  related: ['pump', 'weather', 'house', 'setpoint'],
  aliases: ['energie', 'stroom', 'kwh', 'cop', 'per dag'],
};
