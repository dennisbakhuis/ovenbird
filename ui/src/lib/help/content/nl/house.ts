import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'house',
  title: 'Huis',
  lead: 'Hoeveel warmte je huis bij het huidige weer verliest, hoeveel warmte de warmtepomp er bij een bepaalde aanvoertemperatuur in brengt, en wat je van het huis weet.',
  art: 'home',
  sections: [
    {
      id: 'loss-now',
      kind: 'see',
      title: 'Kaart: Warmteverlies nu',
      body: 'Hoeveel warmte het huis nu verliest, als getal in kW met een marge (“waarschijnlijk 2,8 tot 2,9 kW”). Het wordt uitgerekend uit het gemeten warmteverlies (zie **Hoe het warmteverlies is gemeten**) en het temperatuurverschil tussen kamer en buiten: de kamer zoals gemeten (of je comfortdoel als er geen meting is) en de buitentemperatuur waarop ovenbird regelt.\n\nEronder: **Komende nacht**, uit de laagste voorspelde temperatuur van vannacht (geen getal zonder recente voorspelling), en **Ontwerpdag**, bij -10 °C buiten met de kamer op je comfortdoel. **doorgetrokken** betekent kouder dan elke tot nu toe gemeten dag, dus de lijn is doorgetrokken en het getal is minder zeker. Zolang het nog verzamelt, toont de kaart hoeveel van de benodigde dagen er zijn.',
      target: 'house.loss-now',
    },
    {
      id: 'loss-fit',
      kind: 'see',
      title: 'Kaart: Hoe het warmteverlies is gemeten',
      body: 'Een spreidingsdiagram van de warmte die de warmtepomp gaf tegen hoeveel warmer de kamer was dan buiten. Elk punt is het gemiddelde van **twee opeenvolgende dagen**, zodat warmte die de ene dag in de vloer wordt opgeslagen en de volgende dag teruggegeven wordt, grotendeels wegvalt. De getrokken lijn geeft het **warmteverlies in W per kelvin** en de **balanstemperatuur**: boven die buitentemperatuur heeft het huis geen verwarming nodig.\n\nEen dag telt alleen als minstens 80 % ervan gegevens heeft, er echt verwarmd moest worden, en geen houtkachel- of afwezigheidsperiode hem (of de 12 uur ervoor) raakte. **Overgeslagen dagen** zegt hoeveel er zijn afgevallen en waarom. Punten zijn **gebruikt**, **uitschieter** (voorbij 3,5 standaardafwijkingen: een open raam, een vakantie, een kachel) of **bijna in balans** (zo weinig verwarming dat een deel van de dag geen nodig had).\n\nStatus: **verzamelen** tot 10 kwalificerende dagen, **voorlopig** onder 30 dagen of bij een smal temperatuurbereik (een getal met een brede marge), daarna betrouwbaar. De zon wordt niet gemodelleerd, dus het getal leest hoog in de herfst en laag in een zonnige koude winter. Het beschrijft het huis zoals de kamersensor het ziet.',
      target: 'house.loss-fit',
    },
    {
      id: 'by-weather',
      kind: 'see',
      title: 'Kaart: Warmteproductie per buitentemperatuur',
      body: 'Per band van 2 K van het daggemiddelde van de buitentemperatuur, koudste eerst: de warmte die de pomp leverde, de elektriciteit die hij gebruikte en de resulterende [[cop|COP]]. Alleen volledige dagen tellen (minstens 80 % van de gegevens over de warmte in de waterkring, geen houtkachel). Lichtere balken rusten op minder dan 3 dagen. Deze COP is de in de waterkring gemeten warmte gedeeld door het eigen elektriciteitscijfer van de pomp, dus hij kan afwijken van de COP elders in de app, die de eigen warmteschatting van de pomp gebruikt.',
      target: 'house.by-weather',
    },
    {
      id: 'heat-pump',
      kind: 'see',
      title: 'Kaart: Warmte van de warmtepomp',
      body: 'De warmte die de pomp **nu** levert en zijn **gemiddelde over 24 uur** (met het deel van de dag waarvoor gegevens zijn), en een schatting van wat hij zou leveren bij een watertemperatuur die je met de schuif kiest. Naast het warmteverlies nu zegt het of dat een **overschot**, een **tekort** (de kamer koelt langzaam af) of **balans** geeft, en bij welke aanvoertemperatuur het huis in balans is.\n\nDe schatting komt uit hoeveel warmte de pomp per graad verschil tussen het water en de kamer heeft gegeven, gemeten in uren met draaiende compressor zonder ontdooicyclus of houtkachel. Ze blijft **verzamelen** tot 24 uur op 3 dagen zijn gezien, en is voorlopig onder 100 uur of 7 dagen. Het is een **stationaire toestand**: waar het huis zich bij die watertemperatuur instelt. Vloerverwarming heeft uren nodig om daar te komen, dus het is niet wat het volgende uur brengt.',
      target: 'house.heat-pump',
    },
    {
      id: 'basics',
      kind: 'know',
      title: 'Hoe je deze pagina leest',
      body: 'ovenbird meet uit de geschiedenis van de warmtepomp hoeveel warmte je huis verliest per graad verschil tussen de kamer en buiten. Daaruit volgt het warmteverlies nu, vannacht en op een ontwerpdag van -10 °C, en de warmte die de pomp bij een gekozen aanvoertemperatuur levert. Elke kaart hieronder heeft een eigen onderdeel in deze help. De cijfers worden hooguit eens per uur opnieuw berekend. Het zijn schattingen: de zon is niet meegerekend, en de warmte van de pomp is de eindsituatie, waar vloerverwarming uren voor nodig heeft. Niets hiervan verandert hoe de warmtepomp wordt geregeld.',
      target: 'house.basics',
    },
    {
      id: 'inputs',
      kind: 'do',
      title: 'Vertel wat je van het huis weet',
      body: 'Bouwperiode, vloeroppervlak, aantal bewoners, volume en ramen zijn **beginpunten** voor de schatting. Vul in wat je weet en laat leeg wat je niet weet: een leeg veld is beter dan een gok.\n\nWijzigingen gaan via de balk onderaan, net als elke andere instelling.',
      steps: [
        'Volg op de kaart **Wat je van het huis weet** de link naar Instellingen → Mijn huis.',
        'Vul een paar velden in.',
        'Kies **Controleren en toepassen** in de balk onderaan.',
      ],
      target: 'house.inputs',
    },
  ],
  questions: [
    {
      id: 'collecting',
      q: 'Waarom staat er dat het nog verzamelt?',
      a: 'Voor het warmteverlies zijn minstens 10 dagen nodig met echte verwarming en een kamertemperatuur; dagen met een houtkachel, afwezigheid of te weinig gegevens tellen niet. Tot dan toont de kaart hoeveel dagen er zijn. De berekening gebruikt de laatste 365 dagen.',
    },
    {
      id: 'area',
      q: 'Waar vul ik het vloeroppervlak in?',
      a: 'Bij [Instellingen → Mijn huis](#/settings/house); de kaart **Wat je van het huis weet** op deze pagina linkt erheen. Gebruik het verwarmde vloeroppervlak in m², binnen de muren gemeten.',
    },
    {
      id: 'controls',
      q: 'Gebruikt ovenbird dit om de warmtepomp te regelen?',
      a: 'Nee. De gegevens worden alleen bewaard. Stooklijn, ruimtecorrectie en grenzen gebruiken ze niet.',
    },
  ],
  related: ['settings/house', 'settings/curve', 'pump'],
  aliases: [
    'warmteverlies',
    'huisgegevens',
    'vloeroppervlak',
    'bouwperiode',
    'build period',
    'heat loss',
  ],
};
