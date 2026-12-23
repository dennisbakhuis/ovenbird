import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/notify',
  title: 'Notifications',
  lead: 'Where ovenbird sends an alarm besides this app: ntfy, Telegram and a Home Assistant notify service, in any combination. The watchdog ping tells you when ovenbird itself stops.',
  art: 'settings',
  sections: [
    {
      id: 'intro',
      kind: 'see',
      title: 'How alerts reach you',
      body: 'When ovenbird raises an alarm (a cold room, a pump error, a start count that is too high, a board that keeps disconnecting), it shows it on [Status](#/status) and sends it to every channel you set up here: **ntfy**, **Telegram** and a **Home Assistant notify service**, in any combination. You hear about a problem when no page is open. The **watchdog ping** at the bottom is different: it tells you when ovenbird itself stops, which no alert can. Set up a channel, then press **Send test** on it to see that a message arrives.\n\nOnly an administrator can change the channels. The alarm that watches the number of compressor starts has its own help, under related topics.',
      target: 'settings/notify.intro',
    },
    {
      id: 'ntfy',
      kind: 'do',
      title: 'Send alarms to ntfy',
      body: 'ntfy is a free push service: ovenbird posts the alarm to a topic, and the ntfy app on your phone shows it. The server and the topic always go together. The topic is a secret: anyone who knows it can read the messages.',
      steps: [
        'Install the **ntfy** app on your phone.',
        'Think of a topic name nobody can guess, for example `ovenbird-` followed by random letters and digits, and subscribe to it in the app.',
        'Enter the server (`https://ntfy.sh`, or your own) and the topic. An **Access token** is only needed for a server that asks for a login.',
        'Press **Save**, then **Send test**. The test appears on your phone.',
      ],
      target: 'settings/notify.ntfy',
    },
    {
      id: 'telegram',
      kind: 'do',
      title: 'Send alarms to Telegram',
      body: 'ovenbird uses a Telegram bot of your own. The token and the chat ID always go together: one without the other is refused.',
      steps: [
        'In Telegram, open a chat with **BotFather** and send `/newbot`. Answer its questions.',
        'BotFather replies with the **bot token**. Paste it into **Bot token**.',
        'Open your new bot and send it any message.',
        'The **Chat ID** is the number of that chat. After your message, open `https://api.telegram.org/bot<token>/getUpdates` in a browser, with your token in place of `<token>`, and look for "chat" and "id". For a group, add the bot to the group first; its number starts with a minus sign.',
        'Press **Save**, then send a test from the [Advanced → Health](#/advanced/health) page.',
      ],
      target: 'settings/notify.telegram',
    },
    {
      id: 'token',
      kind: 'know',
      title: 'Secrets stay secret',
      body: 'The bot token, the ntfy topic and token and the watchdog address are stored on the ovenbird server and never shown again: the page only says that one is stored. Exports, diagnostics and the audit log leave them out. To change one, paste a new value and save. **Remove** deletes the channel.',
    },
    {
      id: 'home-assistant',
      kind: 'do',
      title: 'Send alarms through Home Assistant',
      body: 'ovenbird asks Home Assistant to send the message, for example to the Home Assistant app on your phone. Enter the name of the notify service, such as `notify.mobile_app_phone`. You find it in Home Assistant under **Developer tools**, then **Actions**: search for "notify".\n\nA notify entity works too. Newer integrations such as Telegram give one entity per recipient, for example `notify.telegram_name`; you find those under **Settings**, then **Entities**. ovenbird asks Home Assistant which of the two the name is each time it sends.\n\nThis channel needs the connection to Home Assistant as well. Without it the service is stored but not used, and the page says so. Set the connection in [Connections](#/settings/connections).',
      target: 'settings/notify.home-assistant',
    },
    {
      id: 'watchdog',
      kind: 'do',
      title: 'Know when ovenbird itself stops',
      body: 'Alarms cannot tell you that ovenbird has stopped: then it sends nothing at all. The [[watchdog-ping|watchdog ping]] turns that silence into a warning. While ovenbird is healthy it calls one address every few minutes (1 to 60, 5 by default); whoever owns that address warns you when the calls stop. While ovenbird is unhealthy it holds the calls back on purpose. The ping is optional and recommended. The topic Watchdog ping (under related topics) explains what it does and does not cover and has the Home Assistant recipe.',
      steps: [
        'Create a check at healthchecks.io, or in Home Assistant an automation with a **webhook** trigger that warns you when no call arrived for 15 minutes.',
        'Paste its address under **Watchdog address**. For a Home Assistant webhook on your home network (`http://…`), switch on **Allow plain http**.',
        'Press **Save**, then **Send test ping**. The other side should see the call.',
      ],
      target: 'settings/notify.watchdog',
    },
    {
      id: 'what',
      kind: 'know',
      title: 'What is sent',
      body: '**Lowest severity to send** keeps small things off your phone: warning is a good start. **Also send events** adds short notes that need no action, such as the wood stove starting. **Language of the messages** is the language on your phone, not the language of this app.\n\nThese three are ordinary settings: change them, then apply them like other settings. Telegram and Home Assistant are saved at once with their own **Save**.',
      target: 'settings/notify.what',
    },
    {
      id: 'test',
      kind: 'see',
      title: 'Check that it arrives',
      body: 'Each channel has its own **Send test** button, and the watchdog a **Send test ping**. **Send test** on the Notifications card, here and on [Advanced → Health](#/advanced/health), sends one test to every channel and shows the result for each one. A channel that fails shows the reason.',
    },
    {
      id: 'locked',
      kind: 'know',
      title: 'Set by the installation',
      body: 'When a value comes from an environment variable or the options file, it is locked here and wins over a saved one. The page shows the variable.',
    },
    {
      id: 'board',
      kind: 'know',
      title: 'HeishaMon board alarms',
      body: 'On by default. **HeishaMon board alarms** watches the statistics of the board that talks to the pump. It raises a warning when the share of failed reads is above **Most failed reads** (5 %), when the board reconnects to MQTT more often than **Most reconnects per hour** (6), when free memory stays below **Lowest free heap** (6000 bytes, three readings in a row) or when the Wi-Fi signal is below **Weakest Wi-Fi signal** (25 %). A restart of the board is always reported. The alarms clear when the readings recover or when the board stays silent, and they are listed under [Status](#/status).\n\nSwitch **HeishaMon board alarms** off to get none of these. The values stay visible on Status.',
    },
  ],
  questions: [
    {
      id: 'chat-id',
      q: 'I do not know my chat ID.',
      a: 'Send your bot a message first. Then open `https://api.telegram.org/bot<token>/getUpdates` in a browser, with your token in place of `<token>`. The number after "chat" and "id" is the chat ID.',
    },
    {
      id: 'nothing-arrives',
      q: 'The test fails or nothing arrives.',
      a: 'Look at Advanced → Health: the Notifications card names the channel that failed and why. For Telegram, check the token and that you sent your bot a message first. For Home Assistant, check the service name and that ovenbird is connected to Home Assistant.',
    },
  ],
  related: ['settings/watchdog', 'starts-alarm', 'settings', 'settings/ha', 'system'],
};
