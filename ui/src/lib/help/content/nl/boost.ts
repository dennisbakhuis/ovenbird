import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'boost',
  title: 'Boost',
  lead: 'Een snelle, tijdelijke aanpassing van het kamerdoel vanaf Thuis: warmer voor bezoek, koeler op een hete middag. Hij stopt vanzelf.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'De boost-knop aanzetten',
      body: 'De schakelaar **Boost** bij [Instellingen → Comfort & afwezig](#/settings/comfort) toont de boost-bediening op Thuis. Uit verbergt hem. **Standaard boost** en **Standaardduur boost** gelden als je een boost start zonder te kiezen.',
      target: 'boost.switch',
    },
    {
      id: 'use',
      kind: 'do',
      title: 'Een boost starten',
      body: 'Tik op Thuis op **Boost**, kies hoeveel (−1, +0,5, +1 of +1,5 K) en hoe lang (1, 2 of 4 uur) en kies **Start**. Zolang hij loopt toont de kaart het doel, de resterende tijd en **Boost stoppen**.',
      steps: [
        'Tik op Thuis op **Boost**.',
        'Kies hoeveel warmer of koeler en hoe lang.',
        'Kies **Start**.',
      ],
    },
    {
      id: 'pauses',
      kind: 'know',
      title: 'Wat een boost pauzeert of beëindigt',
      body: 'Afwezig en het met de hand starten van de [[wood-stove|houtkachelmodus]] beëindigen een lopende boost; zolang Afwezig aan staat kan er geen boost starten. Een automatische kachelperiode en de [zomerstand](#/settings/comfort?field=control_summer_enabled) pauzeren hem; de klok loopt door, dus hij kan voorbij zijn als die voorbij zijn. Zet je de boost-functie uit, dan vervalt een lopende boost.',
    },
  ],
  questions: [
    {
      id: 'saved',
      q: 'Verandert een boost mijn comforttemperatuur?',
      a: 'Nee. De comforttemperatuur blijft zoals hij was; de boost telt er een tijdje iets bij op. Daarna is het doel weer je comforttemperatuur.',
    },
  ],
  related: ['away', 'summer', 'home', 'settings/room'],
  aliases: ['warmer', 'koeler', 'tijdelijk', 'verschuiving'],
};
