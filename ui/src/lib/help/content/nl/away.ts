import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'away',
  title: 'Afwezig',
  lead: 'Verlaagt het kamerdoel zolang je weg bent en zorgt dat het huis weer warm is als je terugkomt.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'De afwezig-knop aanzetten',
      body: 'De schakelaar **Afwezig** bij [Instellingen → Comfort & afwezig](#/settings/comfort) toont de afwezig-bediening op Thuis. Uit verbergt hem. **Kamerdoel tijdens afwezigheid** is de temperatuur die ondertussen wordt aangehouden, tussen 10 en 20 °C en lager dan je comforttemperatuur. **Weer warm voor je terugkomt** is hoe lang voor je terugkomst het huis terug naar de comforttemperatuur gaat: vloerverwarming is traag, dus reken op uren. Standaard is dat 6 uur. Zet je de afwezig-functie uit, dan vervalt een lopende afwezigheid.',
      target: 'away.switch',
    },
    {
      id: 'use',
      kind: 'do',
      title: 'Afwezig instellen vanaf Thuis',
      body: 'Tik op **Afwezig**, stel het doel in en de dag en tijd dat je terug bent, en kies **Afwezig instellen**. Zolang het loopt staat op de kaart **Afwezig tot …**; **Het huis warmt op voor je thuiskomst** is de periode voordat comfort weer begint. **Ik ben terug** beëindigt het meteen.\n\nKies een moment dat meer dan **Weer warm voor je terugkomt** (standaard 6 uur) verderop ligt, en binnen 60 dagen. Het afwezig-doel moet lager zijn dan de comforttemperatuur.',
      steps: [
        'Tik op Thuis op **Afwezig**.',
        'Stel het kamerdoel in en de datum en tijd dat je terug bent.',
        'Kies **Afwezig instellen**.',
      ],
    },
    {
      id: 'effects',
      kind: 'know',
      title: 'Wat afwezig verandert',
      body: 'Afwezig beëindigt een lopende [boost](#/settings/comfort?field=control_boost_enabled) en blokkeert een nieuwe. De zonnige dagverschuiving blijft erbuiten, en de zomerstand pauzeert het afwezig-doel zolang hij de verwarming uit houdt.',
    },
  ],
  questions: [
    {
      id: 'late',
      q: 'Ik kom eerder terug dan gepland.',
      a: 'Tik op Thuis op **Ik ben terug**. Het huis begint meteen op te warmen, maar vloerverwarming heeft tijd nodig.',
    },
  ],
  related: ['boost', 'summer', 'home', 'settings/room'],
  aliases: ['vakantie', 'weg', 'afwezigheid'],
};
