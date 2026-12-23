import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/watchdog',
  title: 'Waakhondping',
  lead: 'De enige melding die werkt als ovenbird zelf gestopt is: zolang hij gezond is roept hij elke paar minuten een adres aan, en wie dat adres beheert waarschuwt je als de oproepen stoppen.',
  art: 'settings',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'Wat het is, en wat niet',
      body: 'Alarmen vertellen je wanneer ovenbird een probleem ziet. Ze kunnen je niet vertellen dat ovenbird is gestopt, vastloopt, de pomp kwijt is of zijn geschiedenis niet meer schrijft: dan stuurt hij helemaal niets. De [[watchdog-ping|waakhondping]] maakt van die stilte een waarschuwing. Het is een HTTP-oproep die ovenbird elke paar minuten doet **alleen zolang hij gezond is**; een dienst buiten ovenbird slaat alarm als de oproepen stoppen.\n\nHet is geen meldingskanaal: ovenbird stuurt zelf geen bericht. En hij kijkt niet naar je verwarming (een koude kamer stopt de ping niet), alleen of ovenbird leeft en kan regelen. Het is optioneel en aanbevolen.',
      target: 'settings/watchdog.what',
    },
    {
      id: 'healthy',
      kind: 'know',
      title: 'Wanneer ovenbird stopt met pingen',
      body: 'De ping wordt bewust achtergehouden zolang ovenbird niet gezond is: een onderdeel crasht steeds, MQTT is verbroken, de HeishaMon leeft niet, de geschiedenis wordt niet geschreven, of de regelkring heeft de laatste tijd niet getikt. Zo komt de waarschuwing ook als de service draait maar niet kan regelen. Geavanceerd → Gezondheid toont de ping als gezond na de eerste geslaagde oproep, als falend als een oproep mislukt en als achtergehouden met de reden.',
    },
    {
      id: 'setup',
      kind: 'do',
      title: 'Instellen',
      body: 'In [Instellingen → Alarmen & meldingen](#/settings/alerts), onder **Waakhondping**:',
      steps: [
        'Maak de ontvangende kant (zie de volgende twee onderdelen) en kopieer het adres.',
        'Plak het adres bij **Waakhondadres**. Het wordt op de ovenbird-server bewaard en nooit meer getoond.',
        'Zet voor een adres dat met `http://` begint **Gewoon http toestaan** aan.',
        'Stel eventueel **Tijd tussen de pings** in: 1 tot 60 minuten, 5 is een goede keuze.',
        'Kies **Opslaan** en dan **Testping sturen**. De ontvangende kant moet de oproep zien.',
      ],
      target: 'settings/watchdog.setup',
    },
    {
      id: 'interval',
      kind: 'know',
      title: 'Interval en wachttijd voor de waarschuwing',
      body: '**Tijd tussen de pings** is 1 tot 60 minuten, standaard 5. Laat de ontvangende kant waarschuwen na ongeveer drie gemiste pings (15 minuten bij de standaard): één gemiste oproep is een hapering, drie is een storing. Een korter interval merkt het eerder maar doet meer oproepen.',
    },
    {
      id: 'plain-http',
      kind: 'know',
      title: 'Gewoon http en de adresregels',
      body: 'Een `https://`-adres wordt zo geaccepteerd. Een `http://`-adres vraagt **Gewoon http toestaan**: dat is prima voor een Home Assistant-webhook op je eigen netwerk, maar niet voor een adres op internet, omdat de ping en het adres dan onbeschermd reizen. Het adres mag geen gebruikersnaam of wachtwoord bevatten en ovenbird volgt geen doorverwijzingen: gebruik het uiteindelijke adres. Omdat het adres vaak het enige geheim is (een webhook-id) toont ovenbird het nooit meer, niet in de app, exports, diagnostiek of logs; alleen de host.',
    },
    {
      id: 'healthchecks',
      kind: 'do',
      title: 'Optie 1: een externe dienst',
      body: 'Een dienst als healthchecks.io geeft je een adres om aan te roepen en waarschuwt je (per e-mail, telefoon of chat) als het niet meer wordt aangeroepen. Het is de volledigste keuze, omdat hij ook merkt dat je hele netwerk of de machine waarop ovenbird draait uit is. Maak een check met een periode van 5 minuten en een respijttijd van ongeveer 10 minuten, en plak zijn adres.',
    },
    {
      id: 'ha-webhook',
      kind: 'do',
      title: 'Optie 2: een Home Assistant-webhook',
      body: 'Zonder externe dienst doet één Home Assistant-automatisering het werk. Bouw haar zo:',
      steps: [
        'Maak een automatisering in modus **restart**, zodat elke oproep haar opnieuw begint.',
        'Voeg een trigger van het type **Webhook** toe: kies een lange willekeurige webhook-id, sta alleen de GET-methode toe en zet **Alleen toegankelijk vanaf het lokale netwerk** aan.',
        'Voeg een tweede trigger **Home Assistant start** toe, zodat het tellen ook begint nadat Home Assistant zelf herstart en een ovenbird die al uit was toch wordt opgemerkt.',
        'Laat de actie eerst **15 minuten wachten** en dan een melding sturen met de notify-service van je keuze. Het bericht gaat alleen weg als er 15 minuten geen oproep kwam (drie gemiste pings).',
        'Plak in ovenbird `http://<home-assistant>:8123/api/webhook/<jouw-webhook-id>` als **Waakhondadres**, zet **Gewoon http toestaan** aan, sla op en stuur een testping.',
      ],
      target: 'settings/watchdog.ha-webhook',
    },
    {
      id: 'limits',
      kind: 'know',
      title: 'Wat het niet dekt',
      body: 'Draaien ovenbird en Home Assistant op dezelfde machine en valt die uit, dan kan geen van beide je waarschuwen; gebruik een externe dienst als dat ertoe doet. De ping zegt ook niets over de gezondheid van de warmtepomp zelf, alleen dat ovenbird leeft en in staat is hem te regelen.',
    },
    {
      id: 'locked',
      kind: 'know',
      title: 'Ingesteld door de installatie',
      body: 'De ping kan ook in de omgeving worden ingesteld: `OVENBIRD_NOTIFY_DEADMAN_URL`, `OVENBIRD_NOTIFY_DEADMAN_INTERVAL_S` en `OVENBIRD_NOTIFY_DEADMAN_ALLOW_HTTP`. Een veld dat daar is ingesteld staat vast in de app en gaat voor op een opgeslagen waarde.',
    },
  ],
  questions: [
    {
      id: 'no-ping',
      q: 'De testping mislukt.',
      a: 'Het bericht zegt waarom. Gebruikelijke oorzaken: een `http://`-adres zonder **Gewoon http toestaan**, een typfout in het adres of de webhook-id, een doorverwijzing (gebruik het uiteindelijke adres), of een Home Assistant die ovenbird niet kan bereiken. Controleer ook de ontvangende kant.',
    },
    {
      id: 'false-alarm',
      q: 'Ik krijg een waarschuwing terwijl ovenbird in orde lijkt.',
      a: 'Kijk bij [Geavanceerd → Gezondheid](#/advanced/health): de ping wordt achtergehouden zolang ovenbird niet gezond is, bijvoorbeeld als de verbinding met de broker of HeishaMon weg is, en de pagina noemt de reden.',
    },
  ],
  related: ['settings/notify', 'system', 'system/trial'],
  aliases: [
    'watchdog',
    'dead-man',
    'deadman',
    'ping',
    'healthchecks',
    'hartslag',
    'webhook',
    'uptime',
  ],
};
