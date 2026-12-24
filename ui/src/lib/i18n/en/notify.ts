/**
 * Notification channels: the Settings → Alerts & notifications section (ntfy, Telegram, the Home
 * Assistant notify service, the watchdog ping, what to send) and the per-channel rows of the
 * Notifications card.
 */
export const notify = {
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
  'cfg.notify_ntfy_url.label': 'ntfy server',
  'cfg.notify_ntfy_url.help':
    'The address of the ntfy server: https://ntfy.sh for the public one, or your own server.',
  'cfg.notify_ntfy_topic.label': 'Topic',
  'cfg.notify_ntfy_topic.help':
    'The topic your phone subscribes to: 1 to 64 letters, digits, - or _. Anyone who knows it can read the messages, so pick a long name nobody can guess. It is stored on the ovenbird server and never shown again.',
  'cfg.notify_ntfy_token.label': 'Access token',
  'cfg.notify_ntfy_token.help':
    'Only for a server that needs a login, such as a protected topic on your own server. Leave it empty for ntfy.sh. It is stored on the ovenbird server and never shown again.',
  'cfg.notify_deadman_url.label': 'Watchdog address',
  'cfg.notify_deadman_url.help':
    'The address ovenbird calls while it is healthy: a check at healthchecks.io or a webhook in Home Assistant. It is stored on the ovenbird server and never shown again.',
  'cfg.notify_deadman_interval_s.label': 'Time between pings',
  'cfg.notify_deadman_interval_s.help':
    'How often ovenbird calls the address, from 1 to 60 minutes. 5 minutes is a good choice. Let the other side warn you after about three missed calls.',
  'cfg.notify_deadman_allow_http.label': 'Allow plain http',
  'cfg.notify_deadman_allow_http.help':
    'Allow an address that starts with http:// instead of https://, such as a Home Assistant webhook on your home network. Leave it off for an address on the internet.',
  'cfg.notify_min_severity.label': 'Lowest severity to send',
  'cfg.notify_min_severity.help':
    'Alarms below this level are not sent. Warning is a good start: you hear about real problems, not about small things.',
  'cfg.notify_min_severity.opt.info': 'Info (everything)',
  'cfg.notify_min_severity.opt.warning': 'Warning',
  'cfg.notify_min_severity.opt.critical': 'Critical only',
  'cfg.notify_events.label': 'Also send events',
  'cfg.notify_events.help':
    'Events are short notes that need no action: a hold, the wood stove starting or stopping, control switched off, switched on or released. Off sends alarms only.',
  'cfg.notify_house_curve_proposal.label': 'Tell me when a new house curve is proposed',
  'cfg.notify_house_curve_proposal.help':
    'Sends one message when the learner has a new house curve that you can review and approve. Nothing changes until you approve it.',
  'cfg.notify_language.label': 'Language of the messages',
  'cfg.notify_language.help':
    'The language of the messages on your phone. It does not change the language of this app.',
  'cfg.notify_language.opt.en': 'English',
  'cfg.notify_language.opt.nl': 'Nederlands',

  notifyIntro:
    'ovenbird can send an alarm to your phone, so you hear about a problem when no page is open. Set up one or more channels below, then press Send test on a channel to see that it arrives. The watchdog ping at the bottom tells you when ovenbird itself stops.',
  notifyStatusOptional: 'Optional',
  notifyOptional: 'Optional',
  notifySecretStored: 'A value is stored. Leave this empty to keep it.',
  notifyNtfyTitle: 'ntfy',
  notifyNtfyIntro:
    'ovenbird posts the alarm to a topic on an ntfy server; the free ntfy app on your phone shows it.',
  notifyNtfyTopicPlaceholder: 'a-long-name-nobody-guesses',
  notifyNtfyHelp: 'How do I set up ntfy?',
  notifyNtfyStep1: 'Install the ntfy app on your phone (Android or iPhone).',
  notifyNtfyStep2:
    'Think of a topic name nobody can guess, for example ovenbird- followed by random letters and digits.',
  notifyNtfyStep3:
    'In the app, subscribe to that topic on ntfy.sh, or on your own server if you run one.',
  notifyNtfyStep4:
    'Enter the server and the topic here, press Save and then Send test. The test should appear on your phone.',
  notifyRemoveNtfy: 'Remove ntfy',
  notifySavedNtfy: 'Saved. ovenbird sends alarms to ntfy now. Press Send test to check it.',
  notifyRemovedNtfy: 'ntfy is removed.',
  notifyProblem_ntfy_url: 'An ntfy server is an address like https://ntfy.sh, without ? or #.',
  notifyProblem_ntfy_credentials:
    'Do not put a user name or password in the address; use the access token.',
  notifyProblem_ntfy_topic: 'A topic has 1 to 64 letters, digits, - or _.',
  notifyDeadmanTitle: 'Watchdog ping',
  notifyDeadmanIntro:
    'ovenbird calls an address every few minutes while it is healthy; when the calls stop, the other side warns you.',
  notifyDeadmanWhyTitle: 'Why a watchdog ping?',
  notifyDeadmanWhy1:
    'Alarms tell you when ovenbird sees a problem. They cannot tell you that ovenbird itself has stopped, hangs, lost the pump or stopped writing its history: then it sends nothing at all.',
  notifyDeadmanWhy2:
    'The watchdog turns that silence into a warning. Create a check at healthchecks.io, or a webhook automation in Home Assistant that warns you when no call arrived for 15 minutes, and paste its address here.',
  notifyDeadmanWhy3:
    'While ovenbird is unhealthy it holds the pings back on purpose, so the warning also comes when the service runs but cannot control. It is optional and recommended.',
  notifyDeadmanPlaceholder: 'https://hc-ping.com/…',
  notifyDeadmanStored:
    'An address is stored. It is never shown again; leave this empty to keep it.',
  notifyRemoveDeadman: 'Remove watchdog',
  notifySavedDeadman:
    'Saved. ovenbird pings the new address now. Press Send test ping to check it.',
  notifyRemovedDeadman: 'The watchdog ping is removed.',
  notifyProblem_deadman_url:
    'The address must start with https:// (or http://) and have no spaces.',
  notifyProblem_deadman_credentials: 'Do not put a user name or password in the address.',
  notifyProblem_deadman_http:
    'This address starts with http://. Switch on Allow plain http, or use https://.',
  notifySendPing: 'Send test ping',
  notifyPingOk: 'Ping sent; the address answered.',
  notifyPingBad: 'Ping failed: {error}',
  notifyTestSaveFirst: 'Nothing to test yet: save this first.',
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
  notifySavedTelegram: 'Saved. ovenbird sends alarms to Telegram now. Press Send test to check it.',
  notifyRemovedTelegram: 'Telegram is removed.',
  notifySavedService: 'Saved. The service is stored. Press Send test to check it.',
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
  notifyNoChannel: 'Set up ntfy, Telegram or Home Assistant in Settings.',
  notifySettingsLink: 'Open notification settings',
} as const;
