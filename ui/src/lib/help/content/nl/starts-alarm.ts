import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'starts-alarm',
  title: 'Startenalarm',
  lead: 'Geeft een alarm als de compressor te vaak start. Hij kijkt alleen mee en verandert nooit iets aan de verwarming.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Aanzetten en de grenzen instellen',
      body: 'Zet bij [Instellingen → Alarmen & meldingen](#/settings/alerts) het **Startenalarm** aan. Het staat standaard aan. **Meeste starts per uur** (standaard 4) en **Meeste starts per dag** (standaard 30) zijn de grenzen: bij meer starts gaat het alarm af als de uurgrens twee uren achter elkaar wordt overschreden, of de daggrens binnen 24 uur. Een herstart na het ontdooien telt niet mee.',
      target: 'starts-alarm.switch',
    },
    {
      id: 'why',
      kind: 'know',
      title: 'Waarom starts ertoe doen',
      body: 'Elke start kost rendement en geeft slijtage. Veel starts in korte tijd is [[short-cycling|pendelen]]: de pomp start, stopt te vroeg en start weer. Het alarm staat op [Status](#/status) en gaat net als elke waarschuwing naar je meldingskanalen.',
    },
  ],
  questions: [
    {
      id: 'what-now',
      q: 'Het alarm ging af. Wat kan ik doen?',
      a: 'Controleer of **Pendelbeveiliging** en **Zachte start** aan staan bij [Pompbescherming](#/settings/protection), of de stooklijn niet te laag staat en of de kamersensor werkt. Blijft het gebeuren, vraag je installateur om advies.',
    },
  ],
  related: ['settings/behaviour', 'settings/notify', 'status'],
  aliases: ['pendelen', 'starts per uur', 'compressorstarts'],
};
