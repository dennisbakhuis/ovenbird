/**
 * Notification channels: the Settings → Notifications section (Telegram, the Home Assistant notify
 * service, what to send) and the per-channel rows of the Notifications card.
 */
export const notify = {
  section_notify: 'Notifications',
  group_notify: 'Notifications',
  'cfg.notify_telegram_token.label': 'Bot token',
  'cfg.notify_telegram_token.help':
    'The token BotFather gave you when you created the bot. It is stored on the ovenbird server and never shown again.',
  'cfg.notify_telegram_chat_id.label': 'Chat ID',
  'cfg.notify_telegram_chat_id.help':
    'The number of the chat between you and the bot. For a group it starts with a minus sign. A channel name that starts with @ works too.',
  'cfg.notify_ha_service.label': 'Notify service',
  'cfg.notify_ha_service.help':
    'The Home Assistant notify service or notify entity that sends the message, for example notify.mobile_app_phone.',
  'cfg.notify_min_severity.label': 'Lowest severity to send',
  'cfg.notify_min_severity.help':
    'Alarms below this level are not sent. Warning is a good start: you hear about real problems, not about small things.',
  'cfg.notify_min_severity.opt.info': 'Info (everything)',
  'cfg.notify_min_severity.opt.warning': 'Warning',
  'cfg.notify_min_severity.opt.critical': 'Critical only',
  'cfg.notify_events.label': 'Also send events',
  'cfg.notify_events.help':
    'Events are short notes that need no action: a hold, the wood stove starting or stopping, control switched off, switched on or released. Off sends alarms only.',
  'cfg.notify_language.label': 'Language of the messages',
  'cfg.notify_language.help':
    'The language of the messages on your phone. It does not change the language of this app.',
  'cfg.notify_language.opt.en': 'English',
  'cfg.notify_language.opt.nl': 'Nederlands',

  notifyIntro:
    'ovenbird can send an alarm to your phone, so you hear about a problem when no page is open. Set up one or more channels below. Send a test from Advanced → Health to see that it arrives.',
  notifyNtfyNote:
    'ntfy is set up in the add-on options or the environment, not here. It keeps working next to the channels below.',
  notifyStatusSet: 'Set up',
  notifyStatusNotSet: 'Not set up',
  notifyStatusNeedsHa: 'Needs Home Assistant',
  notifyTelegramTitle: 'Telegram',
  notifyTelegramIntro: 'ovenbird sends the alarm through a Telegram bot of your own.',
  notifyTelegramHelp: 'Where do I find the token and the chat ID?',
  notifyTelegramStep1:
    'In Telegram, open a chat with BotFather and send /newbot. Answer its questions.',
  notifyTelegramStep2: 'BotFather replies with the bot token. Paste it here.',
  notifyTelegramStep3: 'Open your new bot and send it any message, such as "hello".',
  notifyTelegramStep4:
    'The chat ID is the number of that chat. After your message, open https://api.telegram.org/bot<token>/getUpdates in a browser, with your token in place of <token>, and look for "chat" and "id". For a group, add the bot to the group first; its number starts with a minus sign.',
  notifyTokenStored: 'A token is stored. Leave this empty to keep it.',
  notifyTokenNone: 'No token is stored.',
  notifyTokenPlaceholder: 'Paste the bot token',
  notifyChatPlaceholder: '123456789',
  notifyServicePlaceholder: 'notify.mobile_app_phone',
  notifyProblem_token: 'A bot token has digits, a colon and a long key.',
  notifyProblem_chat:
    'A chat ID is a number, negative for a group, or a channel name that starts with @.',
  notifyProblem_service: 'A notify service or entity looks like notify.mobile_app_phone.',
  notifyLocked: 'Set by the installation ({env}). Change it there; it cannot be edited here.',
  notifyRefused: 'The service refused this:',
  notifySave: 'Save',
  notifySaving: 'Saving…',
  notifyRemoveTelegram: 'Remove Telegram',
  notifyRemoveService: 'Remove service',
  notifySavedTelegram:
    'Saved. ovenbird sends alarms to Telegram now. Send a test from Advanced → Health.',
  notifyRemovedTelegram: 'Telegram is removed.',
  notifySavedService: 'Saved. The service is stored. Send a test from Advanced → Health.',
  notifyRemovedService: 'The service is removed.',
  notifyHaTitle: 'Home Assistant',
  notifyHaIntro:
    'ovenbird asks Home Assistant to send the alarm, for example to the Home Assistant app on your phone.',
  notifyHaServiceHint:
    'In Home Assistant, open Developer tools, then Actions, and search for "notify". Enter the name of the service for your phone.',
  notifyHaNeedsConnection:
    'ovenbird is not connected to Home Assistant yet, so nothing is sent this way. Set up the connection first.',
  notifyHaConnectionLink: 'Open the Home Assistant settings',
  notifyWhatTitle: 'What to send',
  notifyWhatIntro: 'This applies to every channel.',
  notifyTestHint: 'To see that a message arrives, send a test from Advanced → Health.',
  notifyTestLink: 'Open System',

  overviewNotifyLine: 'Send from: {severity}',

  notifyChannel_ntfy: 'ntfy',
  notifyChannel_telegram: 'Telegram',
  notifyChannel_home_assistant: 'Home Assistant',
  notifyState_working: 'Working',
  notifyState_failing: 'Failing',
  notifyState_untested: 'Not tested yet',
  notifyTargetChat: 'chat {target}',
  notifyTargetService: 'service {target}',
  notifyChannelLastSent: 'Last alert {when}',
  notifyChannelNoAlert: 'No alert sent yet',
  notifyChannelFailed: '{n} sends in a row failed',
  notifyChannelError: 'Error: {error}',
  notifyChannelTestOk: 'Test arrived',
  notifyChannelTestBad: 'Test failed: {error}',
  notifyHaWaiting:
    'The Home Assistant service {service} is stored, but ovenbird is not connected to Home Assistant, so it is not used.',
  notifyHaWaitingLink: 'Set up the connection',
  notifyNoChannel:
    'Set up Telegram or Home Assistant in Settings. ntfy is set in the add-on options or the environment.',
  notifySettingsLink: 'Open notification settings',
} as const;
