import type { notify as en } from '$lib/i18n/en/notify';

export const notify: Record<keyof typeof en, string> = {
  group_notify: 'Meldingen',
  'cfg.notify_telegram_token.label': 'Bottoken',
  'cfg.notify_telegram_token.help':
    'Het token dat BotFather je gaf toen je de bot maakte. Het wordt bewaard op de ovenbird-server en daarna nooit meer getoond.',
  'cfg.notify_telegram_chat_id.label': 'Chat-ID',
  'cfg.notify_telegram_chat_id.help':
    'Het nummer van de chat tussen jou en de bot. Bij een groep begint het met een minteken. Een kanaalnaam die met @ begint werkt ook.',
  'cfg.notify_ha_service.label': 'Meldingsdienst',
  'cfg.notify_ha_service.help':
    'De meldingsdienst of meldingsentiteit van Home Assistant die het bericht stuurt, bijvoorbeeld notify.mobile_app_phone.',
  'cfg.notify_ntfy_url.label': 'ntfy-server',
  'cfg.notify_ntfy_url.help':
    'Het adres van de ntfy-server: https://ntfy.sh voor de openbare server, of je eigen server.',
  'cfg.notify_ntfy_topic.label': 'Onderwerp',
  'cfg.notify_ntfy_topic.help':
    'Het onderwerp (topic) waar je telefoon zich op abonneert: 1 tot 64 letters, cijfers, - of _. Wie het kent, kan de berichten lezen, dus kies een lange naam die niemand raadt. Het wordt bewaard op de ovenbird-server en daarna nooit meer getoond.',
  'cfg.notify_ntfy_token.label': 'Toegangstoken',
  'cfg.notify_ntfy_token.help':
    'Alleen nodig voor een server waarop je moet inloggen, zoals een beschermd onderwerp op je eigen server. Laat het leeg voor ntfy.sh. Het wordt bewaard op de ovenbird-server en daarna nooit meer getoond.',
  'cfg.notify_deadman_url.label': 'Waakhondadres',
  'cfg.notify_deadman_url.help':
    'Het adres dat ovenbird aanroept zolang alles goed gaat: een check bij healthchecks.io of een webhook in Home Assistant. Het wordt bewaard op de ovenbird-server en daarna nooit meer getoond.',
  'cfg.notify_deadman_interval_s.label': 'Tijd tussen de pings',
  'cfg.notify_deadman_interval_s.help':
    'Hoe vaak ovenbird het adres aanroept, van 1 tot 60 minuten. 5 minuten is een goede keuze. Laat de andere kant je waarschuwen na ongeveer drie gemiste aanroepen.',
  'cfg.notify_deadman_allow_http.label': 'Gewoon http toestaan',
  'cfg.notify_deadman_allow_http.help':
    'Sta een adres toe dat met http:// begint in plaats van https://, zoals een Home Assistant-webhook in je thuisnetwerk. Laat het uit voor een adres op internet.',
  'cfg.notify_min_severity.label': 'Laagste ernst om te sturen',
  'cfg.notify_min_severity.help':
    'Alarmen onder dit niveau worden niet verstuurd. Waarschuwing is een goed begin: je hoort van echte problemen, niet van kleinigheden.',
  'cfg.notify_min_severity.opt.info': 'Info (alles)',
  'cfg.notify_min_severity.opt.warning': 'Waarschuwing',
  'cfg.notify_min_severity.opt.critical': 'Alleen kritiek',
  'cfg.notify_events.label': 'Ook gebeurtenissen sturen',
  'cfg.notify_events.help':
    'Gebeurtenissen zijn korte berichten waar je niets mee hoeft te doen: een blokkade, de houtkachel die start of stopt, de regeling die wordt uit- of aangezet of wordt vrijgegeven. Uit stuurt alleen alarmen.',
  'cfg.notify_house_curve_proposal.label': 'Meld een nieuw voorgestelde stooklijn van het huis',
  'cfg.notify_house_curve_proposal.help':
    'Stuurt één bericht als het leerproces een nieuwe stooklijn van het huis heeft die je kunt bekijken en goedkeuren. Er verandert niets tot je hem goedkeurt.',
  'cfg.notify_language.label': 'Taal van de berichten',
  'cfg.notify_language.help':
    'De taal van de berichten op je telefoon. De taal van deze app verandert niet.',
  'cfg.notify_language.opt.en': 'English',
  'cfg.notify_language.opt.nl': 'Nederlands',

  notifyIntro:
    'ovenbird kan een alarm naar je telefoon sturen, zodat je van een probleem hoort ook als er geen pagina openstaat. Stel hieronder een of meer kanalen in en druk bij een kanaal op Test sturen om te zien dat het aankomt. De waakhondping onderaan laat je weten wanneer ovenbird zelf stopt.',
  notifyStatusOptional: 'Optioneel',
  notifyOptional: 'Optioneel',
  notifySecretStored: 'Er is een waarde bewaard. Laat dit leeg om die te houden.',
  notifyNtfyTitle: 'ntfy',
  notifyNtfyIntro:
    'ovenbird plaatst het alarm in een onderwerp op een ntfy-server; de gratis ntfy-app op je telefoon laat het zien.',
  notifyNtfyTopicPlaceholder: 'een-lange-naam-die-niemand-raadt',
  notifyNtfyHelp: 'Hoe stel ik ntfy in?',
  notifyNtfyStep1: 'Installeer de ntfy-app op je telefoon (Android of iPhone).',
  notifyNtfyStep2:
    'Bedenk een onderwerpnaam die niemand raadt, bijvoorbeeld ovenbird- gevolgd door willekeurige letters en cijfers.',
  notifyNtfyStep3:
    'Abonneer je in de app op dat onderwerp op ntfy.sh, of op je eigen server als je die hebt.',
  notifyNtfyStep4:
    'Vul hier de server en het onderwerp in, druk op Opslaan en daarna op Test sturen. De test hoort op je telefoon te verschijnen.',
  notifyRemoveNtfy: 'ntfy verwijderen',
  notifySavedNtfy:
    'Opgeslagen. ovenbird stuurt alarmen nu naar ntfy. Druk op Test sturen om het te controleren.',
  notifyRemovedNtfy: 'ntfy is verwijderd.',
  notifyProblem_ntfy_url: 'Een ntfy-server is een adres zoals https://ntfy.sh, zonder ? of #.',
  notifyProblem_ntfy_credentials:
    'Zet geen gebruikersnaam of wachtwoord in het adres; gebruik het toegangstoken.',
  notifyProblem_ntfy_topic: 'Een onderwerp heeft 1 tot 64 letters, cijfers, - of _.',
  notifyDeadmanTitle: 'Waakhondping',
  notifyDeadmanIntro:
    'Zolang alles goed gaat, roept ovenbird om de paar minuten een adres aan; stoppen de aanroepen, dan waarschuwt de andere kant je.',
  notifyDeadmanWhyTitle: 'Waarom een waakhondping?',
  notifyDeadmanWhy1:
    'Alarmen vertellen je wanneer ovenbird een probleem ziet. Ze kunnen je niet vertellen dat ovenbird zelf is gestopt, hangt, de pomp kwijt is of zijn geschiedenis niet meer schrijft: dan stuurt het helemaal niets.',
  notifyDeadmanWhy2:
    'De waakhond maakt van die stilte een waarschuwing. Maak een check aan bij healthchecks.io, of een webhook-automatisering in Home Assistant die je waarschuwt als er 15 minuten geen aanroep binnenkwam, en plak het adres hier.',
  notifyDeadmanWhy3:
    'Zolang ovenbird niet gezond is, houdt het de pings bewust tegen. Zo komt de waarschuwing ook als de dienst wel draait maar niet kan regelen. De ping is optioneel en aan te raden.',
  notifyDeadmanPlaceholder: 'https://hc-ping.com/…',
  notifyDeadmanStored:
    'Er is een adres bewaard. Het wordt nooit meer getoond; laat dit leeg om het te houden.',
  notifyRemoveDeadman: 'Waakhond verwijderen',
  notifySavedDeadman:
    'Opgeslagen. ovenbird pingt nu het nieuwe adres. Druk op Testping sturen om het te controleren.',
  notifyRemovedDeadman: 'De waakhondping is verwijderd.',
  notifyProblem_deadman_url:
    'Het adres moet met https:// (of http://) beginnen en mag geen spaties bevatten.',
  notifyProblem_deadman_credentials: 'Zet geen gebruikersnaam of wachtwoord in het adres.',
  notifyProblem_deadman_http:
    'Dit adres begint met http://. Zet Gewoon http toestaan aan, of gebruik https://.',
  notifySendPing: 'Testping sturen',
  notifyPingOk: 'Ping verstuurd; het adres antwoordde.',
  notifyPingBad: 'Ping mislukt: {error}',
  notifyTestSaveFirst: 'Nog niets te testen: sla dit eerst op.',
  notifyStatusSet: 'Ingesteld',
  notifyStatusNotSet: 'Niet ingesteld',
  notifyStatusNeedsHa: 'Home Assistant nodig',
  notifyTelegramTitle: 'Telegram',
  notifyTelegramIntro: 'ovenbird stuurt het alarm via een Telegram-bot van jezelf.',
  notifyTelegramHelp: 'Waar vind ik het token en het chat-ID?',
  notifyTelegramStep1:
    'Open in Telegram een chat met BotFather en stuur /newbot. Beantwoord zijn vragen.',
  notifyTelegramStep2: 'BotFather antwoordt met het bottoken. Plak het hier.',
  notifyTelegramStep3: 'Open je nieuwe bot en stuur hem een willekeurig bericht, zoals "hallo".',
  notifyTelegramStep4:
    'Het chat-ID is het nummer van die chat. Open na je bericht in een browser https://api.telegram.org/bot<token>/getUpdates, met jouw token in plaats van <token>, en zoek naar "chat" en "id". Voeg bij een groep de bot eerst aan de groep toe; het nummer begint dan met een minteken.',
  notifyTokenStored: 'Er is een token opgeslagen. Laat dit leeg om het te houden.',
  notifyTokenNone: 'Er is geen token opgeslagen.',
  notifyTokenPlaceholder: 'Plak het bottoken',
  notifyChatPlaceholder: '123456789',
  notifyServicePlaceholder: 'notify.mobile_app_phone',
  notifyProblem_token: 'Een bottoken bestaat uit cijfers, een dubbele punt en een lange sleutel.',
  notifyProblem_chat:
    'Een chat-ID is een getal, negatief bij een groep, of een kanaalnaam die met @ begint.',
  notifyProblem_service: 'Een meldingsdienst of -entiteit ziet eruit als notify.mobile_app_phone.',
  notifyLocked:
    'Ingesteld door de installatie ({env}). Wijzig het daar; het kan hier niet worden aangepast.',
  notifyRefused: 'De service weigerde dit:',
  notifySave: 'Opslaan',
  notifySaving: 'Opslaan…',
  notifyRemoveTelegram: 'Telegram verwijderen',
  notifyRemoveService: 'Dienst verwijderen',
  notifySavedTelegram:
    'Opgeslagen. ovenbird stuurt alarmen nu naar Telegram. Druk op Test sturen om het te controleren.',
  notifyRemovedTelegram: 'Telegram is verwijderd.',
  notifySavedService:
    'Opgeslagen. De dienst is bewaard. Druk op Test sturen om het te controleren.',
  notifyRemovedService: 'De dienst is verwijderd.',
  notifyHaTitle: 'Home Assistant',
  notifyHaIntro:
    'ovenbird vraagt Home Assistant om het alarm te sturen, bijvoorbeeld naar de Home Assistant-app op je telefoon.',
  notifyHaServiceHint:
    'Open in Home Assistant Ontwikkelaarstools, dan Acties, en zoek op "notify". Vul de naam van de dienst voor je telefoon in.',
  notifyHaNeedsConnection:
    'ovenbird is nog niet verbonden met Home Assistant, dus er wordt hierlangs niets verstuurd. Stel eerst de verbinding in.',
  notifyHaConnectionLink: 'Open de instellingen van Home Assistant',
  notifyWhatTitle: 'Wat er wordt gestuurd',
  notifyWhatIntro: 'Dit geldt voor elk kanaal.',

  overviewNotifyLine: 'Sturen vanaf: {severity}',

  notifyChannel_ntfy: 'ntfy',
  notifyChannel_telegram: 'Telegram',
  notifyChannel_home_assistant: 'Home Assistant',
  notifyState_working: 'Werkt',
  notifyState_failing: 'Mislukt',
  notifyState_untested: 'Nog niet getest',
  notifyTargetChat: 'chat {target}',
  notifyTargetService: 'dienst {target}',
  notifyChannelLastSent: 'Laatste melding {when}',
  notifyChannelNoAlert: 'Nog geen melding verstuurd',
  notifyChannelFailed: '{n} keer achter elkaar mislukt',
  notifyChannelError: 'Fout: {error}',
  notifyChannelTestOk: 'Test aangekomen',
  notifyChannelTestBad: 'Test mislukt: {error}',
  notifyHaWaiting:
    'De Home Assistant-dienst {service} is opgeslagen, maar ovenbird is niet verbonden met Home Assistant, dus hij wordt niet gebruikt.',
  notifyHaWaitingLink: 'De verbinding instellen',
  notifyNoChannel: 'Stel ntfy, Telegram of Home Assistant in bij Instellingen.',
  notifySettingsLink: 'Open de instellingen voor meldingen',
};
