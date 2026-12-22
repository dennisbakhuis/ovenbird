import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/notify',
  title: 'Meldingen',
  lead: 'Waar ovenbird een alarm naartoe stuurt naast deze app: Telegram en een meldingsdienst van Home Assistant. ntfy stel je in bij de add-on-opties of de omgeving en blijft werken naast deze kanalen.',
  art: 'settings',
  sections: [
    {
      id: 'telegram',
      kind: 'do',
      title: 'Alarmen naar Telegram sturen',
      body: 'ovenbird gebruikt een Telegram-bot van jezelf. Het token en het chat-ID horen bij elkaar: het een zonder het ander wordt geweigerd.',
      steps: [
        'Open in Telegram een chat met **BotFather** en stuur `/newbot`. Beantwoord zijn vragen.',
        'BotFather antwoordt met het **bottoken**. Plak het bij **Bottoken**.',
        'Open je nieuwe bot en stuur hem een willekeurig bericht.',
        'Het **Chat-ID** is het nummer van die chat. Open na je bericht in een browser `https://api.telegram.org/bot<token>/getUpdates`, met jouw token in plaats van `<token>`, en zoek naar "chat" en "id". Voeg bij een groep de bot eerst aan de groep toe; het nummer begint dan met een minteken.',
        'Druk op **Opslaan** en stuur daarna een test vanaf de pagina [Geavanceerd → Gezondheid](#/advanced/health).',
      ],
      target: 'settings/notify.telegram',
    },
    {
      id: 'token',
      kind: 'know',
      title: 'Het token blijft geheim',
      body: 'Het bottoken wordt op de ovenbird-server bewaard en nooit meer getoond: de pagina zegt alleen dat er een is opgeslagen. Exports, diagnose en het auditlog laten het weg. Om het te wijzigen plak je een nieuw token en sla je op. **Telegram verwijderen** wist het token en het chat-ID.',
    },
    {
      id: 'home-assistant',
      kind: 'do',
      title: 'Alarmen via Home Assistant sturen',
      body: 'ovenbird vraagt Home Assistant om het bericht te sturen, bijvoorbeeld naar de Home Assistant-app op je telefoon. Vul de naam van de meldingsdienst in, zoals `notify.mobile_app_phone`. Je vindt hem in Home Assistant onder **Ontwikkelaarstools**, dan **Acties**: zoek op "notify".\n\nEen meldingsentiteit werkt ook. Nieuwere integraties zoals Telegram geven één entiteit per ontvanger, bijvoorbeeld `notify.telegram_naam`; die vind je onder **Instellingen**, dan **Entiteiten**. ovenbird vraagt Home Assistant bij elk bericht welke van de twee de naam is.\n\nDit kanaal heeft ook de verbinding met Home Assistant nodig. Zonder die verbinding wordt de dienst wel bewaard, maar niet gebruikt, en dat staat op de pagina. Stel de verbinding in bij [Verbindingen](#/settings/connections).',
      target: 'settings/notify.home-assistant',
    },
    {
      id: 'what',
      kind: 'know',
      title: 'Wat er wordt gestuurd',
      body: '**Laagste ernst om te sturen** houdt kleinigheden van je telefoon: waarschuwing is een goed begin. **Ook gebeurtenissen sturen** voegt korte berichten toe waar je niets mee hoeft te doen, zoals de houtkachel die start. **Taal van de berichten** is de taal op je telefoon, niet de taal van deze app.\n\nDeze drie zijn gewone instellingen: wijzig ze en pas ze toe zoals andere instellingen. Telegram en Home Assistant sla je meteen op met hun eigen **Opslaan**.',
      target: 'settings/notify.what',
    },
    {
      id: 'test',
      kind: 'see',
      title: 'Controleren of het aankomt',
      body: 'Open [Geavanceerd → Gezondheid](#/advanced/health) en druk op **Test sturen** bij de kaart Meldingen. De test gaat naar elk kanaal en de kaart toont per kanaal de uitkomst. Een kanaal dat mislukt, toont de reden.',
    },
    {
      id: 'locked',
      kind: 'know',
      title: 'Ingesteld door de installatie',
      body: 'Komt een waarde uit een omgevingsvariabele of het opties-bestand, dan is ze hier vergrendeld en wint ze van een opgeslagen waarde. De pagina toont de variabele.',
    },
    {
      id: 'board',
      kind: 'know',
      title: 'Alarmen van het HeishaMon-bord',
      body: 'Standaard aan. **Alarmen van het HeishaMon-bord** bewaakt de statistieken van het bord dat met de pomp praat. Het geeft een waarschuwing als het aandeel mislukte metingen boven **Meeste mislukte metingen** (5 %) komt, als het bord vaker met MQTT herverbindt dan **Meeste herverbindingen per uur** (6), als het vrije geheugen onder **Laagste vrije heap** (6000 bytes, drie metingen achter elkaar) blijft of als het wifi-signaal onder **Zwakste wifi-signaal** (25 %) zakt. Een herstart van het bord wordt altijd gemeld. De alarmen verdwijnen als de waarden herstellen of als het bord stil blijft, en staan onder [Status](#/status).\n\nZet **Alarmen van het HeishaMon-bord** uit als je geen van deze alarmen wilt. De waarden blijven zichtbaar op Status.',
    },
  ],
  questions: [
    {
      id: 'chat-id',
      q: 'Ik weet mijn chat-ID niet.',
      a: 'Stuur je bot eerst een bericht. Open dan in een browser `https://api.telegram.org/bot<token>/getUpdates`, met jouw token in plaats van `<token>`. Het getal achter "chat" en "id" is het chat-ID.',
    },
    {
      id: 'nothing-arrives',
      q: 'De test mislukt of er komt niets aan.',
      a: 'Kijk bij Geavanceerd → Gezondheid: de kaart Meldingen noemt het kanaal dat mislukte en waarom. Controleer bij Telegram het token en of je je bot eerst een bericht stuurde. Controleer bij Home Assistant de naam van de dienst en of ovenbird met Home Assistant is verbonden.',
    },
  ],
  related: ['settings', 'settings/ha', 'system'],
};
