import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/trial',
  title: 'Geavanceerd: overstap',
  lead: 'Wat er nog nodig is voordat ovenbird het overneemt van je oude regeling, hoe de proef zich verhoudt tot daarvoor, en hoe je de regeling teruggeeft.',
  art: 'system',
  sections: [
    {
      id: 'checklist',
      kind: 'see',
      title: 'Checklist voor de overstap',
      body: 'Elk punt wordt uit actuele gegevens berekend als je de pagina opent: dagen in [[shadow|Schaduw]], de [[divergence|afwijking]] met de andere regeling, de vangnetregel op de HeishaMon, meldingen, geoefend teruggeven, open alarmen, de kamerwaarde en de pompstand bij de overstap. **Klaar**, **Nakijken** of **Ontbreekt** zegt hoe het ervoor staat; de pijl opent de pagina met de gegevens. Een nieuwere service splitst de lijst: **Voor de overstap** is wat klaar betekent; **In de eerste proefweek** (de vangnetregel aan het werk gezien, een echte oefening) kan pas als ovenbird regelt. Correcties van de vangnetregel worden herkend uit waarden via MQTT, die elk apparaat op de broker kan sturen; daarom kijkt een beheerder ze onder dat punt na en bevestigt ze als bewijs (of wist ze).',
      target: 'system/trial.checklist',
    },
    {
      id: 'criteria',
      kind: 'see',
      title: 'Proef tegenover daarvoor',
      body: 'De proefperiode (vanaf de overstap, hooguit 30 dagen) naast even lang daarvoor. De kamer mag gemiddeld hooguit een halve graad verschillen, het aandeel runs korter dan 20 minuten mag niet groeien, de pomp mag geen storingen melden en de schrijfacties blijven binnen het dagbudget. Rijen met **Info** zijn alleen ter vergelijking. De regel eronder zegt of het wel een proef is: zonder overstap vergelijken de cijfers de andere regeling met zichzelf, en de criteria worden pas na 7 dagen proef beoordeeld.',
      target: 'system/trial.criteria',
    },
    {
      id: 'runs',
      kind: 'see',
      title: 'Runlengtes',
      body: 'Hoe lang de compressor telkens draaide in de laatste 7 dagen. Korte runs (korter dan 20 minuten, in oranje) slijten de pomp en kosten rendement; zie [[short-cycling|pendelen]]. Een run die door ontbrekende gegevens is afgekapt, telt niet mee.',
      target: 'system/trial.runs',
    },
    {
      id: 'release',
      kind: 'do',
      title: 'Regeling teruggeven',
      body: '[[release-control|Regeling teruggeven]] geeft de pomp terug: ovenbird zet zichzelf uit en zet de watertemperatuur, pompsnelheid en het fluisterniveau terug die hij bij de overstap aantrof, controleert ze en blijft uitgezet. Verder wordt niets aangeraakt.',
      steps: [
        'Kies **Oefenen** voor een oefening, of **Regeling nu teruggeven** om echt over te dragen.',
        'Typ bij echt teruggeven het getoonde woord om te bevestigen.',
        'Kijk hoe elke instelling terugkomt en hoe de tijd zich verhoudt tot het doel van 5 minuten.',
        'Volg de volgende stappen om je vorige regeling weer aan te zetten.',
      ],
      target: 'system/trial.release',
    },
    {
      id: 'check-shadow_days',
      kind: 'do',
      title: 'Controle: Dagen in Schaduw',
      body: '**Wat het meet:** hoe lang ovenbird in [[shadow|Schaduw]] heeft gestaan volgens zijn beslissingslogboek: het telt de tijd tussen beslissingen, maar hooguit twee intervallen per keer, dus een periode waarin de service stil stond telt niet. **Klaar** vanaf 14 dagen, **Nakijken** vanaf de eerste dag, **Ontbreekt** zolang er geen schaduwtijd is.\n\n**Waarom het ertoe doet:** twee weken omvatten verschillend weer en een heel weekpatroon, zodat de vergelijking met je oude regeling niet op één gelukkige dag rust.\n\n**Zo word je Klaar:** laat ovenbird in Schaduw draaien en wacht. Een herstart kost nauwelijks tijd, maar een lange stop telt niet.',
    },
    {
      id: 'check-divergence',
      kind: 'do',
      title: 'Controle: Verschil met de andere regeling',
      body: '**Wat het meet:** de laatste 14 dagen [[divergence|verschil]]: hoe ver het setpoint dat ovenbird zou sturen afligt van wat de pomp echt gebruikt. **Ontbreekt** zonder vergelijkingsgegevens; **Nakijken** als de vergelijking minder dan 80 % van die 14 dagen dekt, of als er episodes van 120 minuten of langer zijn die niemand als verklaard markeerde; **Klaar** als de dekking genoeg is en elke lange episode verklaard is (of er geen zijn).\n\n**Waarom het ertoe doet:** een lang verschil betekent dat ovenbird anders zou doen dan wat je nu draait. Je moet weten waarom voordat hij overneemt.\n\n**Zo word je Klaar:** open [Schaduw](#/advanced/shadow), bekijk elke lange episode en markeer hem als verklaard zodra je de oorzaak kent (bijvoorbeeld een boost, een afwezigheidsperiode of een bewust verschil). Is de dekking laag, zorg dan dat ovenbird de schrijfacties van de oude regeling de hele periode zag.',
    },
    {
      id: 'check-envelope_rule',
      kind: 'do',
      title: 'Controle: Vangnetregel op de HeishaMon',
      body: '**Wat het meet:** of je hebt verklaard dat de vangnetregel aan de pompkant is geïnstalleerd (de installatie-instelling `OVENBIRD_ENVELOPE_RULE_INSTALLED`). **Klaar** zodra hij verklaard is, **Ontbreekt** zolang niet. Het installeert niets en controleert de regel zelf niet; dat is de volgende, aparte controle.\n\n**Waarom het ertoe doet:** de regel op de HeishaMon houdt het setpoint zelf binnen een veilige band, ook als ovenbird stopt, zodat een gecrashte ovenbird de pomp niet met een wild setpoint kan laten zitten.\n\n**Zo word je Klaar:** installeer de regel op de HeishaMon (zie de installatiegids), verklaar hem dan geïnstalleerd in de omgeving en start ovenbird opnieuw. Het bewijs dat hij werkt volgt in de eerste proefweek.',
    },
    {
      id: 'check-notifications',
      kind: 'do',
      title: 'Controle: Meldingen',
      body: '**Wat het meet:** of een alarm je zou bereiken. **Ontbreekt** zonder kanaal (ntfy, Telegram of een Home Assistant-meldingsdienst) of als meldingen falen; **Nakijken** als er nog geen test is gestuurd, of als er een waakhondping is ingesteld die nog niet is geslaagd, faalde of wordt achtergehouden; **Klaar** als meldingen aankomen en de waakhondping, als die er is, leeft. Een waakhondping is optioneel: zonder is de controle Klaar zodra meldingen aankomen.\n\n**Waarom het ertoe doet:** zodra ovenbird regelt hoor je van een koude kamer of een pompfout alleen via een melding als er geen pagina openstaat.\n\n**Zo word je Klaar:** stel een kanaal in bij [Alarmen & meldingen](#/settings/alerts), kies **Test sturen** en zie het bericht aankomen. Voeg ook een [[watchdog-ping|waakhondping]] toe.',
    },
    {
      id: 'check-release_plan',
      kind: 'do',
      title: 'Controle: Teruggeven gepland',
      body: '**Wat het meet:** of een oefening (een droge, of een echte) elke instelling die hij moet teruggeven heeft gepland, vanuit een complete momentopname van de pomp, zonder weigering. **Ontbreekt** zonder oefening; **Nakijken** als de laatste iets niet kon plannen; **Klaar** als er een slaagde.\n\n**Waarom het ertoe doet:** de weg terug moet werken voordat je hem nodig hebt. Een plan dat nu faalt zou ook falen op de dag dat je eruit wilt.\n\n**Zo word je Klaar:** kies in [Overstap](#/advanced/golive) in Schaduw **Pompstand nu vastleggen** en dan **Oefenen zonder versturen**: ovenbird toont wat een teruggave zou sturen en stuurt niets.',
    },
    {
      id: 'check-alarms',
      kind: 'do',
      title: 'Controle: Open alarmen',
      body: '**Wat het meet:** de actieve alarmen. Een kritiek alarm maakt het **Ontbreekt**, waarschuwingen maken het **Nakijken**, geen enkel alarm maakt het **Klaar**.\n\n**Waarom het ertoe doet:** overnemen terwijl er een alarm openstaat mengt een bestaand probleem met de wisseling van regeling.\n\n**Zo word je Klaar:** open [Status](#/status), lees elk alarm met zijn advies en los de oorzaak op. Een alarm verdwijnt vanzelf als de situatie voorbij is; sommige kun je afhandelen.',
    },
    {
      id: 'check-room',
      kind: 'do',
      title: 'Controle: Kamerwaarde',
      body: '**Wat het meet:** de kamertemperatuur waarop ovenbird regelt. **Ontbreekt** als er geen kamersensor is of zijn waarde niet vers is; **Nakijken** als de controlesensor hem niet vertrouwt, of als de sensor langer stil of onveranderd is geweest dan als normaal is ingesteld, zodat zijn koelende werking is verminderd; **Klaar** als hij vers en vertrouwd is.\n\n**Waarom het ertoe doet:** de [[room-feedback|ruimtecorrectie]] stuurt de watertemperatuur op deze waarde. Een foute of bevroren kamerwaarde zou het huis verkeerd sturen.\n\n**Zo word je Klaar:** kies een sensor bij [Instellingen → Sensoren](#/settings/sensors), controleer dat hij meldt (zie zijn statuslabels), en stel, als hij alleen bij wijziging meldt, zijn type en normale stilte goed in.',
    },
    {
      id: 'check-pump_snapshot',
      kind: 'do',
      title: 'Controle: Pompstand bij de overstap',
      body: '**Wat het meet:** of er een geladen, complete en recente momentopname van de pompinstellingen bestaat: de watertemperatuur, het pompvermogen en het stilteniveau die de pomp nu heeft en die ovenbird bij een teruggave terugschrijft. **Nakijken** als er geen is, als hij al door een teruggave is gebruikt, als sommige waarden onbekend waren, of als hij te oud is (7 dagen voor een met de hand genomen, 30 dagen voor die van de overstap); **Klaar** als hij goed is.\n\n**Waarom het ertoe doet:** teruggeven betekent precies herstellen wat je oude regeling had ingesteld. Zonder momentopname weet ovenbird niet wat hij moet herstellen.\n\n**Zo word je Klaar:** kies in Schaduw **Pompstand nu vastleggen** op [Overstap](#/advanced/golive). ovenbird legt er ook zelf een vast op het moment dat hij voor het eerst live gaat in Automatisch, voordat hij iets stuurt.',
    },
    {
      id: 'check-envelope_proof',
      kind: 'do',
      title: 'Controle: Vangnetregel aan het werk gezien',
      body: '**Wat het meet:** (eerste proefweek) of de vangnetregel de pomp zag corrigeren terwijl ovenbird de enige regeling was, en een beheerder het bevestigde. **Nakijken** als er nog geen correcties zijn gezien, of er correcties zijn vastgelegd die je niet bevestigde; **Klaar** als bevestigd. De correcties worden herkend uit metingen over MQTT, die elk apparaat op de broker kan sturen, dus ovenbird heeft jouw bevestiging nodig.\n\n**Waarom het ertoe doet:** de regel geïnstalleerd verklaren is een belofte. Dit is het bewijs dat hij werkt als ovenbird er niet is.\n\n**Zo word je Klaar:** stop, terwijl ovenbird regelt, de service bij nachtelijke belasting en laat de regel het setpoint corrigeren. Open dan de controle, bekijk de vastgelegde correcties en bevestig ze.',
    },
    {
      id: 'check-rollback_rehearsal',
      kind: 'do',
      title: 'Controle: Teruggeven geoefend',
      body: '**Wat het meet:** (eerste proefweek) of een echte, geoefende teruggave binnen 5 minuten alles herstelde. **Ontbreekt** zonder oefening; **Nakijken** als de laatste niet alles herstelde of langer dan 5 minuten duurde; **Klaar** als het lukte, met de duur.\n\n**Waarom het ertoe doet:** dit is het bewijs dat je de regeling snel kunt teruggeven. Een oefening is een echte teruggave die als oefening wordt vastgelegd.\n\n**Zo word je Klaar:** kies, zodra ovenbird regelt, **Oefenen** onder Regeling teruggeven, kijk hoe elke instelling terugkomt en kies dan **Aanzetten** om ovenbird weer te laten doorgaan.',
    },
    {
      id: 'safe',
      kind: 'know',
      title: 'Er gebeurt niets vanzelf',
      body: 'De pagina start nooit zelf een teruggave, en alleen een beheerder kan er een starten. Een oefening is een echte teruggave die als oefening wordt vastgelegd: daarna blijft ovenbird uitgezet tot je **Aanzetten** kiest.',
    },
  ],
  questions: [
    {
      id: 'rehearse',
      q: 'Waarom zou ik het teruggeven oefenen?',
      a: 'Voor de overstap moet vaststaan dat je de regeling binnen 5 minuten kunt teruggeven. Een oefening legt vast hoe lang het duurde en of elke waarde terugkwam; het punt op de checklist wordt **Klaar** als dat lukte.',
    },
    {
      id: 'no-snapshot',
      q: 'Er staat dat er geen pompstand is vastgelegd. Wat nu?',
      a: 'ovenbird legt hem vast op het moment dat hij voor het eerst live gaat in Automatisch, voordat hij iets stuurt. In Schaduw kan een beheerder **Pompstand nu vastleggen** en dan **Oefenen zonder versturen**: een plan van wat teruggeven zou versturen, zonder iets te versturen of uit te zetten. Dat is het checklistpunt Teruggeven gepland.',
    },
    {
      id: 'after-release',
      q: 'Wie regelt de pomp na het teruggeven?',
      a: 'Niemand, tot je je oude regeling weer aanzet. De pomp houdt de waarden die ovenbird heeft teruggezet. Controleer de eerste schrijfactie ervan bij [Schaduw](#/advanced/shadow).',
    },
  ],
  related: ['system/shadow', 'system', 'status'],
};
