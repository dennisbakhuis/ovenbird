import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'pump',
  title: 'Warmtepomp',
  lead: 'De warmtepomp van dichtbij: de waterkring op dit moment, hoe ze vandaag en deze week draaide, en de drie pompinstellingen die je zelf kunt wijzigen.',
  art: 'pump',
  sections: [
    {
      id: 'loop',
      kind: 'see',
      title: 'Waterkring',
      body: 'Links staat de buitenunit: wat ze doet, het toerental van de [[compressor]] in Hz, stroom erin, warmte eruit en de [[cop|COP]]. Het water vertrekt op de [[outlet|aanvoertemperatuur]], geeft zijn warmte af in je vloer of radiatoren en komt terug op de [[inlet|retourtemperatuur]].\n\nIn het midden: het [[flow|debiet]], de [[delta-t|ΔT]] naast de ingestelde waarde, en het [[pump-duty|pompvermogen]] tegen zijn maximum.\n\nTijdens het [[defrost|ontdooien]] van een herkend model noemt een regel onder het schema de ontdooimodus: bij modus 1 blijft de waterpomp draaien, bij modus 2 staat ze bewust stil.',
      target: 'pump.loop',
    },
    {
      id: 'day',
      kind: 'see',
      title: 'Laatste 24 uur',
      body: 'De banen laten zien wanneer de compressor draaide, de pomp [[defrost|ontdooide]], [[dhw|warm water]] maakte en in de [[quiet-mode|stille modus]] stond.\n\nDe cijfers eronder tellen vanaf middernacht in de tijdzone van de service (in de kop als die niet de jouwe is), dezelfde dag als op Thuis: starts, gemiddelde en langste looptijd, ontdooiingen, elektriciteit, warmte en COP. Een run die om middernacht al liep, telt vandaag niet als start. Minder, langere runs zijn beter (zie [[short-cycling|pendelen]]).',
      without: {
        hotWater: {
          body: 'De banen laten zien wanneer de compressor draaide, de pomp [[defrost|ontdooide]] en in de [[quiet-mode|stille modus]] stond. Was de pomp elders bezig, dan staat daar ook een baan voor.\n\nDe cijfers eronder tellen vanaf middernacht in de tijdzone van de service (in de kop als die niet de jouwe is), dezelfde dag als op Thuis: starts, gemiddelde en langste looptijd, ontdooiingen, elektriciteit, warmte en COP. Een run die om middernacht al liep, telt vandaag niet als start. Minder, langere runs zijn beter (zie [[short-cycling|pendelen]]).',
        },
      },
      target: 'pump.day',
    },
    {
      id: 'flow',
      kind: 'see',
      title: 'Watertemperaturen en debiet',
      body: 'Drie panelen over de laatste 24 uur: ΔT met de ingestelde waarde, debiet, en pompvermogen met zijn maximum. Gearceerde stukken zijn ontdooicycli.\n\nBij ontdooien draait de pomp om om het ijs te smelten: aanvoer en retour wisselen van rol en ze kiest haar eigen pompvermogen, vaak boven het maximum. Daarom schieten ΔT en pompvermogen daar buiten hun normale bereik.',
      target: 'pump.flow',
    },
    {
      id: 'cop',
      kind: 'see',
      title: 'COP tegen buitentemperatuur',
      body: 'Elk punt is één uur uit de laatste 7 dagen waarin de pomp stroom gebruikte: de buitentemperatuur tegen de COP van dat uur. De gestippelde lijn is de trend.\n\nVerwacht dat de punten naar rechts stijgen: hoe warmer het buiten is, hoe makkelijker de pomp warmte uit de lucht haalt. Punten die laag liggen zijn vaak uren met een ontdooicyclus. **Toon als tabel** geeft elk uur.',
      target: 'pump.cop',
    },
    {
      id: 'settings',
      kind: 'do',
      title: 'Een pompinstelling wijzigen',
      body: 'Je kunt drie instellingen wijzigen: **Delta-T bij verwarmen** (3–10 K), **Doorstromingsmodus van de pomp** ([[flow-mode|Delta-T of Maximaal debiet]]) en **Verwarming uit boven buitentemperatuur** (zie [[heating-off-temperature|verwarming uit]]). ovenbird controleert daarna of de pomp de nieuwe waarde heeft overgenomen.',
      steps: [
        'Kies **Wijzigen** naast de instelling.',
        'Vul de nieuwe waarde in bij **Nieuwe waarde**.',
        'Typ de waarde nog een keer ter bevestiging en kies **Naar de pomp sturen**.',
      ],
      target: 'pump.settings',
    },
    {
      id: 'when-not',
      kind: 'know',
      title: 'Als een wijziging geweigerd wordt',
      body: 'Alleen een beheerder kan pompinstellingen wijzigen, en alleen als ovenbird op [[auto-mode|Automatisch]] staat. Een wijziging wordt geweigerd tijdens ontdooien, warm water maken of een [[hold|blokkade]], of als er al een andere wijziging onderweg is. Elke instelling kan één keer per 10 minuten en zes keer per dag veranderen, om de pomp te sparen.\n\nAlles onder **Alleen-lezen details** hoort bij ovenbird, de pomp zelf of de installateur. Je ziet het hier wel, maar wijzigt het niet.',
      without: {
        hotWater: {
          body: 'Alleen een beheerder kan pompinstellingen wijzigen, en alleen als ovenbird op [[auto-mode|Automatisch]] staat. Een wijziging wordt geweigerd tijdens ontdooien, als de pomp elders bezig is, tijdens een [[hold|blokkade]] of als er al een andere wijziging onderweg is. Elke instelling kan één keer per 10 minuten en zes keer per dag veranderen, om de pomp te sparen.\n\nAlles onder **Alleen-lezen details** hoort bij ovenbird, de pomp zelf of de installateur. Je ziet het hier wel, maar wijzigt het niet.',
        },
      },
    },
    {
      id: 'pro',
      kind: 'know',
      title: 'Pro-modus: meer eigen instellingen van de pomp',
      body: 'Met de **pro-modus** aan (Instellingen → Pompbescherming, alleen voor beheerders) en de expertweergave aan staat op deze kaart een blok **Pro-instellingen**. Daarmee wijzig je nog zeven eigen instellingen van de pomp: de prioriteit van de stille modus, de krachtige modus (30, 60 of 90 minuten), de vakantiemodus, en de buitentemperatuur, vertraging en start- en stopdelta van de bijverwarming (de laatste drie alleen bij de J-serie en later). Die veranderen hoe de pomp zelf werkt, buiten de regeling van ovenbird om.\n\nDaar staan ook twee eenmalige acties. **Ontdooien forceren** start nu een ontdooiing; dat werkt alleen terwijl de compressor draait, en telt als gelukt als de pomp binnen 10 minuten meldt dat hij ontdooit. **Pompfout resetten** wist de fout die de pomp meldt; dat telt als gelukt als de pomp binnen 5 minuten geen fout meer meldt. Een reset herstart de besturing van de pomp; komt de pomp uitgeschakeld terug, dan behandelt ovenbird dat als uitgezet op het bedieningspaneel en laat hem uit, dus zet hem dan aan op het bedieningspaneel. Bij beide vraagt ovenbird eerst om bevestiging. Een actie gaat één keer naar de pomp en nooit nog een keer, ook niet als het versturen mislukt leek. Een wijziging of actie die niet binnen 2 minuten weg kan, bijvoorbeeld omdat de verbinding met de pomp weg is, vervalt: vraag het opnieuw als de verbinding terug is.\n\nDezelfde regels gelden als voor de andere instellingen: een wijziging wordt getoetst aan het toegestane bereik en de huidige waarde, geweigerd tijdens ontdooien, warm water maken of een [[hold|blokkade]], daarna op de pomp gecontroleerd, gespreid en meegeteld voor de daglimiet, en vastgelegd in het activiteitenlog.',
      without: {
        hotWater: {
          body: 'Met de **pro-modus** aan (Instellingen → Pompbescherming, alleen voor beheerders) en de expertweergave aan staat op deze kaart een blok **Pro-instellingen**. Daarmee wijzig je nog zeven eigen instellingen van de pomp: de prioriteit van de stille modus, de krachtige modus (30, 60 of 90 minuten), de vakantiemodus, en de buitentemperatuur, vertraging en start- en stopdelta van de bijverwarming (de laatste drie alleen bij de J-serie en later). Die veranderen hoe de pomp zelf werkt, buiten de regeling van ovenbird om.\n\nDaar staan ook twee eenmalige acties. **Ontdooien forceren** start nu een ontdooiing; dat werkt alleen terwijl de compressor draait, en telt als gelukt als de pomp binnen 10 minuten meldt dat hij ontdooit. **Pompfout resetten** wist de fout die de pomp meldt; dat telt als gelukt als de pomp binnen 5 minuten geen fout meer meldt. Een reset herstart de besturing van de pomp; komt de pomp uitgeschakeld terug, dan behandelt ovenbird dat als uitgezet op het bedieningspaneel en laat hem uit, dus zet hem dan aan op het bedieningspaneel. Bij beide vraagt ovenbird eerst om bevestiging. Een actie gaat één keer naar de pomp en nooit nog een keer, ook niet als het versturen mislukt leek. Een wijziging of actie die niet binnen 2 minuten weg kan, bijvoorbeeld omdat de verbinding met de pomp weg is, vervalt: vraag het opnieuw als de verbinding terug is.\n\nDezelfde regels gelden als voor de andere instellingen: een wijziging wordt getoetst aan het toegestane bereik en de huidige waarde, geweigerd tijdens ontdooien, als de pomp elders bezig is of tijdens een [[hold|blokkade]], daarna op de pomp gecontroleerd, gespreid en meegeteld voor de daglimiet, en vastgelegd in het activiteitenlog.',
        },
      },
    },
    {
      id: 'pro-quiet-mode-priority',
      target: 'pump.pro-quiet-mode-priority',
      kind: 'know',
      title: 'Pro: Prioriteit stille modus',
      body: '**Wat het doet:** bepaalt waaraan de [[quiet-mode|stille modus]] toegeeft. **Geluid** (0) houdt de pomp stil, ook als hij daardoor minder verwarmt; **Capaciteit** (1) laat hem luider worden als hij het vermogen nodig heeft.\n\n**Bereik:** 0 of 1.\n\n**Risico:** Geluid kan het huis op een koude dag kouder laten, Capaciteit maakt de pomp luider op de uren die je stil wilde hebben. Het verandert het eigen gedrag van de pomp, buiten ovenbirds regeling om. De stille uren zelf stel je in bij [Stille uren](#/settings/quiet).',
    },
    {
      id: 'pro-powerful-mode-time',
      target: 'pump.pro-powerful-mode-time',
      kind: 'know',
      title: 'Pro: Krachtige modus',
      body: '**Wat het doet:** laat de pomp 30, 60 of 90 minuten op extra vermogen draaien; daarna schakelt de pomp zelf terug, dus een latere melding van 0 is geen wijziging van een ander.\n\n**Bereik:** 0 (uit) of 1 tot 3, in stappen van 30 minuten.\n\n**Risico:** het kost meer elektriciteit per eenheid warmte en kan luid zijn. Gebruik het voor een korte warmtestoot, niet als werkwijze; voor een warmer huis gebruik je de boost op Thuis.',
    },
    {
      id: 'pro-holiday-mode',
      target: 'pump.pro-holiday-mode',
      kind: 'know',
      title: 'Pro: Vakantiemodus',
      body: '**Wat het doet:** zet de eigen vakantiemodus van de pomp aan of uit, met de vakantietemperaturen die op de afstandsbediening van de pomp zijn ingesteld. ovenbird blijft zijn eigen setpoints sturen.\n\n**Bereik:** uit of aan. De pomp meldt gepland en actief beide als aan.\n\n**Risico:** de pomp houdt het huis op zijn vakantietemperatuur tot hij wordt uitgezet, en ovenbird beëindigt het niet voor je. Voor weggaan is de eigen afwezigheidsperiode van ovenbird de veiligere keuze, omdat die vanzelf eindigt op het tijdstip dat je instelde.',
    },
    {
      id: 'pro-heater-on-outdoor',
      target: 'pump.pro-heater-on-outdoor',
      kind: 'know',
      title: 'Pro: Bijverwarming aan onder buitentemperatuur',
      body: '**Wat het doet:** onder deze buitentemperatuur mag de pomp zijn elektrische bijverwarming inschakelen.\n\n**Bereik:** −15 tot 20 °C.\n\n**Risico:** stel je hem hoger in, dan kan de dure elektrische verwarming vaker draaien, wat veel kost. Stel je hem lager in, dan kan een erg koude dag het huis kouder laten, met alleen de pomp.',
    },
    {
      id: 'pro-heater-delay-time',
      target: 'pump.pro-heater-delay-time',
      kind: 'know',
      title: 'Pro: Vertraging bijverwarming',
      body: '**Wat het doet:** hoe lang de pomp wacht voordat hij de bijverwarming inschakelt. Alleen bij pompen van de J-serie en later.\n\n**Bereik:** 0 tot 60 minuten.\n\n**Risico:** een korte vertraging laat de elektrische verwarming eerder starten en meer kosten; een lange vertraging laat het huis afkoelen voordat er hulp komt.',
    },
    {
      id: 'pro-heater-start-delta',
      target: 'pump.pro-heater-start-delta',
      kind: 'know',
      title: 'Pro: Startdelta bijverwarming',
      body: '**Wat het doet:** hoe ver het water onder zijn doel mag zakken voordat de bijverwarming start. Alleen bij pompen van de J-serie en later.\n\n**Bereik:** −10 tot −2 K.\n\n**Risico:** een waarde dicht bij −2 start de elektrische verwarming bij een klein tekort, wat veel kost; een waarde bij −10 laat het water ver doorzakken voordat hij helpt.',
    },
    {
      id: 'pro-heater-stop-delta',
      target: 'pump.pro-heater-stop-delta',
      kind: 'know',
      title: 'Pro: Stopdelta bijverwarming',
      body: '**Wat het doet:** hoe dicht bij zijn doel het water moet komen voordat de bijverwarming weer stopt. Alleen bij pompen van de J-serie en later.\n\n**Bereik:** −8 tot 0 K.\n\n**Risico:** een stopdelta ver onder nul kan de elektrische verwarming langer laten draaien dan nodig, wat veel kost.',
    },
    {
      id: 'pro-force-defrost',
      target: 'pump.pro-force-defrost',
      kind: 'do',
      title: 'Pro-actie: Ontdooien forceren',
      body: '**Wat het doet:** de pomp start nu een ontdooicyclus, ook als de buitenunit geen ijs heeft. De verwarming stopt enkele minuten terwijl de pomp warmte uit het water haalt. Het werkt alleen terwijl de compressor draait, en telt als gelukt als de pomp binnen 10 minuten een ontdooicyclus meldt. Het wordt één keer gestuurd en nooit herhaald, ook niet als het leek te mislukken.\n\n**Risico:** je verliest een tijd warmte en het water koelt af. Gebruik het alleen als je ijs op de buitenunit ziet dat de pomp niet zelf wegwerkt, en niet als routine.',
      steps: [
        'Kies **Uitvoeren…** naast **Ontdooien forceren**.',
        'Vink **Ik begrijp dat dit direct op de pomp werkt** aan en bevestig.',
        'Kijk naar de ontdooibaan op deze pagina; de actie telt als gelukt als de pomp een ontdooicyclus meldt.',
      ],
    },
    {
      id: 'pro-error-reset',
      target: 'pump.pro-error-reset',
      kind: 'do',
      title: 'Pro-actie: Pompfout resetten',
      body: '**Wat het doet:** wist de fout die de pomp meldt. HeishaMon beschrijft dit commando als een foutreset die de regelaar van de pomp herstart. Het telt als gelukt als de pomp binnen 5 minuten geen fout meldt. Het wordt één keer gestuurd en nooit herhaald.\n\n**Risico:** de oorzaak blijft: is die er nog, dan komt de fout terug en is een installateur nodig, dus noteer eerst de foutcode. Na de herstart kan de pomp uitgeschakeld terugkomen; ovenbird behandelt dat als uit aan het paneel en laat hem uit, dus zet hem aan het paneel aan (zie de help over pomp aan/uit en het bedieningspaneel).',
      steps: [
        'Noteer de fout die op deze pagina staat.',
        'Kies **Uitvoeren…** naast **Pompfout resetten**, vink het vakje aan en bevestig.',
        'Blijft de pomp daarna uit, zet hem dan aan het bedieningspaneel aan.',
      ],
    },
  ],
  questions: [
    {
      id: 'duty-defrost',
      q: 'Waarom springt het pompvermogen bij ontdooien boven het maximum?',
      a: 'Tijdens het ontdooien stuurt de pomp haar circulatiepomp zelf aan en negeert ze het maximum. ovenbird weet dat: het stuurt tijdens ontdooien geen opdracht voor het pompvermogen en gaat daarna verder waar het was.',
    },
    {
      id: 'delta-small',
      q: 'Moet ik de delta-T kleiner of groter maken?',
      a: 'Een kleinere delta-T geeft meer debiet en water dat warmer terugkomt; een grotere minder debiet en meer afkoeling per liter. Er is geen enkele juiste waarde. Verander hem 1 K per keer en kijk een paar dagen naar de kamer, de starts en de COP voor je de volgende stap zet.',
    },
    {
      id: 'idle-delta',
      q: 'Waarom is de ΔT bijna nul als de pomp stand-by staat?',
      a: 'Met de compressor uit komt er geen warmte bij, dus het water gaat er ongeveer even warm uit als het terugkwam. De circulatiepomp kan op een laag pompvermogen blijven draaien.',
    },
    {
      id: 'no-change-button',
      q: 'Waarom kan ik niets wijzigen?',
      a: 'Bovenaan de kaart staat een regel die zegt waarom, bijvoorbeeld [[shadow|Schaduw]], een blokkade of ontdooien. Ben je niet als beheerder aangemeld, dan zie je de instellingen wel maar kun je ze niet wijzigen.',
    },
  ],
  related: [
    'insights',
    'home',
    'pump-power',
    'settings/pump-duty',
    'settings/quiet',
    'status/commands',
  ],
};
