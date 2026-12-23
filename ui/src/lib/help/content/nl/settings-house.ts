import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/house',
  title: 'Huis',
  lead: 'Gegevens over je huis: bouwperiode, verwarmd vloeroppervlak, volume, ramen en bewoners. Ze zijn de beginpunten voor de schatting van het warmteverlies bij [Inzichten → Huis](#/insights/house).',
  art: 'settings',
  sections: [
    {
      id: 'area',
      kind: 'do',
      title: 'Vloeroppervlak invullen',
      body: 'Vul het verwarmde vloeroppervlak in m² in: de ruimtes die de warmtepomp verwarmt. Een ruwe schatting is goed genoeg.',
      steps: [
        'Typ de oppervlakte in **Verwarmd vloeroppervlak**.',
        'Kies **Bekijken en toepassen** in de balk onderaan.',
      ],
      target: 'settings/house.area',
    },
    {
      id: 'switch',
      kind: 'do',
      title: 'Het warmteverlies verzamelen',
      body: 'Staat standaard aan. Met **Schatting van het warmteverlies verzamelen** uit berekent ovenbird niets voor de pagina [Huis](#/insights/house) en zegt de pagina dat. De schatting wordt berekend uit de geschiedenis en je kamersensor, dus ze heeft een [kamersensor](#/settings/sensors) en enkele weken stookweer nodig voor ze een getal toont.',
      target: 'settings/house.switch',
    },
    {
      id: 'effect',
      kind: 'know',
      title: 'Wat het verandert',
      body: 'Niets aan de regeling: stooklijn, ruimtecorrectie en grenzen blijven zoals ze zijn. De gegevens worden bewaard en staan bij [Inzichten → Huis](#/insights/house).',
    },
    {
      id: 'facts',
      kind: 'know',
      title: 'Gegevens over het huis',
      body: 'Bouwperiode, bewoners, volume, raamoppervlak en richting zijn **beginpunten**. Alles is optioneel, en een veld leeg laten is beter dan gokken.',
      target: 'settings/house.facts',
    },
    {
      id: 'build-period',
      kind: 'do',
      title: 'Bouwperiode',
      body: 'Kies wanneer het huis is gebouwd: vóór 1945, 1945–1974, 1975–1991, 1992–2005, 2006–2014 of 2015 en later. Oudere huizen verliezen meestal meer warmte. Laat het leeg als je het niet zeker weet.',
    },
    {
      id: 'volume-windows',
      kind: 'do',
      title: 'Inhoud, ramen en bewoners',
      body: '**Verwarmde inhoud** is grofweg het vloeroppervlak maal de kamerhoogte, in m³. **Raamoppervlak** is het totale glas in m², en **Hoofdoriëntatie ramen** de kant waar het meeste glas op uitkomt (noord, oost, zuid, west, of gemengd als het over meer kanten verdeeld is): samen zeggen ze grofweg hoeveel zon er binnenkomt. **Bewoners** is hoeveel mensen er in het huis wonen; mensen geven ook warmte af. Alles zijn beginwaarden en alles is optioneel.',
    },
    {
      id: 'weather-link',
      kind: 'see',
      title: 'Weer en pompfuncties',
      body: 'Deze sectie bevat ook de **weersvoorspelling** (een locatie en waar die vandaan komt; ze is ter informatie en verandert niets aan de regeling) en de **pompfuncties**, waaronder **Pro-modus voor pompinstellingen** (die de extra pompinstellingen en eenmalige acties op de pomppagina toestaat). Zie de help over de weersinstellingen en over de pomp.',
    },
    {
      id: 'degree-days',
      kind: 'know',
      title: 'Graaddagen',
      body: '**Basistemperatuur graaddagen** (18 °C) is de buitentemperatuur waaronder een dag als stookdag telt. **Gewogen graaddagen (Nederlands)** laat de zomermaanden minder en de wintermaanden meer meetellen, zoals de Nederlandse graaddagentabellen. Beide veranderen alleen de cijfers onder Inzichten, niet de regeling.',
    },
  ],
  questions: [
    {
      id: 'which',
      q: 'Welke oppervlakte gebruik ik?',
      a: 'Het verwarmde vloeroppervlak: elke verdieping die de verwarming bereikt, binnen de muren gemeten. Laat een onverwarmde zolder, garage of schuur weg.',
    },
  ],
  related: ['house', 'settings/weather', 'pump', 'settings'],
};
