import type { notify as en } from '$lib/i18n/en/notify';

export const notify: Record<keyof typeof en, string> = {
  section_notify: 'Meldingen',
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
  'cfg.notify_min_severity.label': 'Laagste ernst om te sturen',
  'cfg.notify_min_severity.help':
    'Alarmen onder dit niveau worden niet verstuurd. Waarschuwing is een goed begin: je hoort van echte problemen, niet van kleinigheden.',
  'cfg.notify_min_severity.opt.info': 'Info (alles)',
  'cfg.notify_min_severity.opt.warning': 'Waarschuwing',
  'cfg.notify_min_severity.opt.critical': 'Alleen kritiek',
  'cfg.notify_events.label': 'Ook gebeurtenissen sturen',
  'cfg.notify_events.help':
    'Gebeurtenissen zijn korte berichten waar je niets mee hoeft te doen: een blokkade, de houtkachel die start of stopt, de regeling die wordt uit- of aangezet of wordt vrijgegeven. Uit stuurt alleen alarmen.',
  'cfg.notify_language.label': 'Taal van de berichten',
  'cfg.notify_language.help':
    'De taal van de berichten op je telefoon. De taal van deze app verandert niet.',
  'cfg.notify_language.opt.en': 'English',
  'cfg.notify_language.opt.nl': 'Nederlands',

  notifyIntro:
    'ovenbird kan een alarm naar je telefoon sturen, zodat je van een probleem hoort ook als er geen pagina openstaat. Stel hieronder een of meer kanalen in. Stuur een test vanaf Geavanceerd → Gezondheid om te zien dat het aankomt.',
  notifyNtfyNote:
    'ntfy stel je in bij de add-on-opties of de omgeving, niet hier. Het blijft werken naast de kanalen hieronder.',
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
    'Opgeslagen. ovenbird stuurt alarmen nu naar Telegram. Stuur een test vanaf Geavanceerd → Gezondheid.',
  notifyRemovedTelegram: 'Telegram is verwijderd.',
  notifySavedService:
    'Opgeslagen. De dienst is bewaard. Stuur een test vanaf Geavanceerd → Gezondheid.',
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
  notifyTestHint:
    'Om te zien dat een bericht aankomt, stuur je een test vanaf Geavanceerd → Gezondheid.',
  notifyTestLink: 'Open Systeem',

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
  notifyNoChannel:
    'Stel Telegram of Home Assistant in bij Instellingen. ntfy stel je in bij de add-on-opties of de omgeving.',
  notifySettingsLink: 'Open de instellingen voor meldingen',
};
