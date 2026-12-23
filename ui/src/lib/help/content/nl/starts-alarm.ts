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
      id: 'counting',
      kind: 'know',
      title: 'Hoe starts worden geteld',
      body: 'Een start wordt geteld als de compressor van stilstand naar draaien gaat (op of boven zijn laagste draaifrequentie). De herstart na een [[defrost|ontdooicyclus]] telt niet: de pomp pakt de onderbroken run weer op, dus een run telt één keer hoeveel ontdooicycli hij ook heeft. Een compressor die al draait als ovenbird start is geen start. De starttijden van de laatste 24 uur worden bewaard, dus een herstart van ovenbird zet de tellers niet op nul.\n\n**Per uur** kijkt naar de laatste 60 minuten en de 60 minuten daarvoor: het alarm gaat pas af als **beide** uren boven de grens zitten, zodat één drukker uur het niet activeert. **Per dag** kijkt naar de laatste 24 uur. De standaardwaarden zijn 4 per uur en 30 per dag.',
    },
    {
      id: 'reading',
      kind: 'see',
      title: 'Wat het alarm toont',
      body: 'Op [Status](#/status) noemt het alarm de aantallen en de grens die is overschreden, met advies. Het is een **waarschuwing**, die naar je meldingskanalen gaat als haar ernst boven je laagste te sturen ernst ligt ([Alarmen & meldingen](#/settings/alerts)), en ze verdwijnt als de starts weer binnen de grenzen zijn. Het let alleen op: het verandert nooit de verwarming en stopt de pomp niet. De pagina [Pomp](#/insights/pump) toont de starts per dag en de looptijden, en [Geavanceerd → Overstap](#/advanced/golive) het aandeel korte runs.',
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
      id: 'normal',
      q: 'Hoeveel starts zijn normaal?',
      a: 'Dat hangt af van het weer en het huis. In mild weer kan de pomp vaker starten en stoppen; bij kou draait hij langer. Meerdere starts per uur uren achtereen is niet normaal: dat is [[short-cycling|korte cycli]]. De standaardwaarden (4 per uur, 30 per dag) zijn een voorzichtig beginpunt; wijzig ze alleen als je je huis kent.',
    },
    {
      id: 'what-now',
      q: 'Het alarm ging af. Wat kan ik doen?',
      a: 'Controleer of **Pendelbeveiliging** en **Zachte start** aan staan bij [Pompbescherming](#/settings/protection), of de stooklijn niet te laag staat en of de kamersensor werkt. Blijft het gebeuren, vraag je installateur om advies.',
    },
  ],
  related: ['settings/behaviour', 'settings/notify', 'status'],
  aliases: ['pendelen', 'starts per uur', 'compressorstarts'],
};
