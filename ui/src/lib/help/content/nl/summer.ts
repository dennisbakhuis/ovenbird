import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'summer',
  title: 'Zomerstand',
  lead: 'Vraagt geen ruimteverwarming meer als het een tijd warm is buiten, en zet hem weer aan als het afkoelt. De pomp zelf wordt alleen uitgezet als je dat vraagt.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Aanzetten',
      body: 'Hij staat uit tot je hem aanzet bij [Instellingen → Comfort & afwezig](#/settings/comfort). **Verwarming uit boven** is de buitentemperatuur (standaard 18 °C) van het trage gemiddelde. **Weer aan onder de grens met** voegt een marge toe zodat hij niet heen en weer schakelt, en **Middelingstijd** bepaalt hoe traag het gemiddelde het weer volgt: een dag of meer betekent dat één warme middag de verwarming niet stopt.',
      target: 'summer.switch',
    },
    {
      id: 'home',
      kind: 'see',
      title: 'Wat je op Thuis ziet',
      body: 'Thuis zegt **Zomerstand: geen ruimteverwarming** met het gemiddelde van de buitentemperatuur, of **Zomerstand: de gemiddelde buitentemperatuur wordt nog opgebouwd** gedurende één middelingstijd (standaard een dag) nadat je hem aanzet.',
    },
    {
      id: 'effects',
      kind: 'know',
      title: 'Wat hij met andere dingen doet',
      body: 'Zolang de zomerstand geen ruimteverwarming vraagt, pauzeren de boost en het afwezig-doel. In de aanvoertemperatuur zie je hem als de term **Zomerstand**: ovenbird vraagt het water op zijn minimum.',
    },
    {
      id: 'power',
      kind: 'know',
      title: 'De pomp ook uitzetten',
      body: 'Standaard uit. Met **Pomp uitzetten in de zomer** aan zet ovenbird de pomp ook uit zolang de zomerschakelaar de verwarming uit houdt, en weer aan als hij eindigt. Hij gebruikt de kortste tijden uit de houtkachelinstellingen. Het bedieningspaneel gaat altijd voor: staat de pomp daar uit, dan doet ovenbird niets, en zet je haar daar aan, dan laat ovenbird haar aan tot de zomerperiode voorbij is. De pomp houdt zelf vorstbeveiliging zolang ze stroom heeft.',
    },
  ],
  questions: [
    {
      id: 'cold-day',
      q: 'Een koude dag in de zomer: blijft het huis dan koud?',
      a: 'Het gemiddelde is met opzet traag. Koelen de dagen af, dan zakt het gemiddelde met de marge onder de grens en komt de verwarming terug. Moet dat sneller, verhoog dan **Verwarming uit boven** of verkort de **Middelingstijd**.',
    },
  ],
  related: ['boost', 'away', 'pump', 'pump-power', 'settings/room'],
  aliases: ['zomermodus', 'verwarming uit', 'summer switch'],
};
