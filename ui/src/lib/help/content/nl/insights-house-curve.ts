import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'insights/house-curve',
  title: 'Huiscurve',
  lead: 'De huiscurve rekent de watertemperatuur uit het weer, de warmte die je huis verliest en hoe je vloer die warmte afgeeft. Deze pagina toont elk onderdeel, zodat je ziet waarom ze vraagt wat ze vraagt.',
  art: 'setpoint',
  sections: [
    {
      id: 'status',
      kind: 'see',
      title: 'Stand en status',
      body: 'De pil toont de **stand**: **Uit** (de stookcurve beslist, zoals eerder), **Alleen adviseren** (de huiscurve wordt berekend en getoond, maar niet gebruikt) of **Aan** (de goedgekeurde huiscurve bepaalt de watertemperatuur, binnen haar grenzen en de veiligheidsgrenzen).\n\nDe status zegt waar de huiscurve staat: **gegevens verzamelen** (nog te weinig dagen), **kandidaat wacht** (een voorstel wacht op jouw goedkeuring), **goedgekeurd** of **terugvaloptie in gebruik** (er ontbrak iets, bijvoorbeeld een verse voorspelling, dus de stookcurve of de gemeten buitentemperatuur wordt gebruikt). De redenen staan onder de status.\n\nStand en goedkeuring staan in [Instellingen → Verwarming](#/settings/heating).',
      target: 'insights/house-curve.status',
    },
    {
      id: 'now',
      kind: 'see',
      title: 'De instelling nu, onderdeel voor onderdeel',
      body: 'De zin bovenaan leest de tabel in gewone woorden: "je huis verliest 300 W per graad; bij 4 °C buiten en 21 °C gewenst is dat 4,4 kW en vraagt de huiscurve 30 °C water."\n\nDe rijen, van boven naar beneden:\n\n- **Kamerwens**: wat je wilt.\n- **Verwachte buitentemperatuur**: de temperatuur waarmee de regelaar rekent en waar die vandaan komt: een mix van voorspelling en meting, of alleen de meting als de voorspelling oud is. De afwijking van de voorspelling is hoeveel lager je eigen sensor meet dan de weerdienst.\n- **Benodigde warmte**: het warmteverlies bij die temperatuur, min wat de zon geeft.\n- **Vloer** en **Extra door aan/uit**: het water boven de kamer dat die warmte nodig heeft.\n- **Huiscurve**: het resultaat, naast wat de stookcurve zou geven.\n- **Grens**: de huiscurve mag hoogstens een paar kelvin van de stookcurve afwijken en blijft altijd binnen de veiligheidsgrenzen.\n- **Kamercorrectie**: wat de kamerterugkoppeling erbij doet of eraf haalt. Ze blijft bevroren zolang ovenbird niet regelt en begint op nul als ovenbird het overneemt van Shadow, of van een pauze of blokkade van zes uur of langer. Het deel dat de kamercorrectie kan toevoegen is beperkt tot 1,5 K zolang de huiscurve in gebruik is.\n- **Instelling**: wat naar de pomp is gestuurd.\n\nIn de stand Alleen adviseren staat er een regel met wat de huiscurve had gevraagd.',
      target: 'insights/house-curve.now',
    },
    {
      id: 'loss',
      kind: 'see',
      title: 'Warmteverlies over de buitentemperatuur',
      body: 'Elk punt is één dag: de gemiddelde warmte van de warmtepomp tegen de gemiddelde buitentemperatuur. De rode lijn is het warmteverlies dat de huiscurve gebruikt, met een band voor de onzekerheid.\n\n- Een **gevulde stip** is een dag die ovenbird regelde, een **ring** een dag in Shadow en een **blauwe stip** een dag waarop een andere regelaar regelde. Ze beschrijven allemaal het huis en tellen dus allemaal mee.\n- Een **grijs kruisje** is een weggelaten dag, met de reden in de tooltip: houtkachel, afwezig, een grote andere warmtevraag of een gat in de gegevens.\n- De ring rond **vandaag** toont waar vandaag op de lijn ligt.\n- De verticale stippellijnen markeren de temperaturen die de huiscurve heeft gezien; daarbuiten is de lijn gestippeld, omdat het daar een extrapolatie is.\n\nDe waarden verschillen van [Huis](#/insights/house): de huiscurve houdt rekening met de zon. Zonder zon lijkt het verlies te hoog en de gratis warmte veel te hoog, omdat zonnige dagen eruitzien als dagen met veel gratis warmte.',
      target: 'insights/house-curve.loss',
    },
    {
      id: 'floor',
      kind: 'see',
      title: 'De vloer, in twee delen',
      body: 'Hoeveel warmer dan de kamer het water moet zijn voor een bepaald vermogen:\n\n- **Vast deel**: de warmte gedeeld door de vloerwaarde **K_s**. K_s is de afgiftewaarde K bij de huidige waterstroom.\n- **Extra door aan/uit**: bij lage belasting slaat de pomp aan en uit, waardoor de gemiddelde warmte lager is dan de watertemperatuur doet vermoeden. Het extra water compenseert dat en loopt uit richting de warmte bij volle belasting.\n\nDe badges zeggen waar elke waarde vandaan komt: **algemene beginwaarde** (nog niet op dit huis berekend), **geleerd terwijl een andere regelaar regelde** of **geleerd uit het eigen regelen van ovenbird**. Beginwaarden worden vervangen zodra ovenbird eigen dagen verzamelt.',
      target: 'insights/house-curve.floor',
    },
    {
      id: 'water',
      kind: 'see',
      title: 'Benodigd water over de buitentemperatuur',
      body: 'Drie curves voor jouw kamerwens:\n\n- de **ingestelde** curve, zoals jij hem hebt gezet;\n- de **huiscurve in gebruik**, met de goedgekeurde waarden;\n- de **kandidaat**, het nieuwe voorstel, met een band voor de onzekerheid.\n\nDe ring markeert nu. Gestippelde stukken liggen buiten de temperaturen waarvan de huiscurve heeft geleerd. De huiscurve blijft binnen een paar kelvin van de ingestelde curve, zodat een foute waarde niet kan ontsporen.',
      target: 'insights/house-curve.water',
    },
    {
      id: 'forecast',
      kind: 'see',
      title: 'De komende 48 uur',
      body: 'Vier panelen delen één tijdas:\n\n- **Buiten**: de voorspelling, de meting in het verleden en de temperatuur die de curve gebruikt.\n- **Zon**: de verwachte straling.\n- **Correctie**: hoe ver de huiscurve van de ingestelde curve ligt, en de voorspelvoorsprong.\n- **Water-instelling**: de verwachte instelling per uur, met over de afgelopen uren de instellingen die echt zijn verstuurd.\n\nDe regelaar kijkt vooruit omdat een vloer langzaam reageert: de warmte is uren eerder nodig dan het weer omslaat.',
      target: 'insights/house-curve.forecast',
    },
  ],
  questions: [
    {
      id: 'change',
      q: 'Verandert deze pagina iets?',
      a: 'Nee, ze toont alleen. De huiscurve stelt elke nacht een kandidaat voor; jij keurt die goed in [Instellingen → Verwarming](#/settings/heating) en je kunt altijd terugdraaien.',
    },
    {
      id: 'shadow',
      q: 'Waarom tellen dagen in Shadow mee?',
      a: 'Ze beschrijven het huis (hoeveel warmte het op een koude dag nodig had), niet de regelaar. Een andere regelaar hield de kamer warm, dus de warmte die daarvoor nodig was is echt.',
    },
    {
      id: 'differs',
      q: 'De huiscurve wijkt af van de stookcurve. Wie heeft gelijk?',
      a: 'Geen van beide: de stookcurve is een vaste lijn die jij koos, de huiscurve is wat dit huis nodig had op de dagen die ze heeft gezien. In de stand Alleen adviseren kun je beide een paar dagen vergelijken voordat je haar laat beslissen.',
    },
  ],
  related: ['settings/house-curve', 'house', 'setpoint', 'weather'],
};
