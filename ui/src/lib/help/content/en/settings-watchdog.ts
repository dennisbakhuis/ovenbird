import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/watchdog',
  title: 'Watchdog ping',
  lead: 'The one alert that works when ovenbird itself has stopped: while it is healthy it calls an address every few minutes, and whoever owns that address warns you when the calls stop.',
  art: 'settings',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'What it is, and what it is not',
      body: 'Alarms tell you when ovenbird sees a problem. They cannot tell you that ovenbird has stopped, hangs, lost the pump or stopped writing its history: then it sends nothing at all. The [[watchdog-ping|watchdog ping]] turns that silence into a warning. It is an HTTP call that ovenbird makes every few minutes **only while it is healthy**; a service outside ovenbird raises the alarm when the calls stop.\n\nIt is not an alert channel: ovenbird sends no message itself. And it does not look at your heating (a cold room does not stop the ping), only at whether ovenbird is alive and able to control. It is optional and recommended.',
      target: 'settings/watchdog.what',
    },
    {
      id: 'healthy',
      kind: 'know',
      title: 'When ovenbird stops pinging',
      body: 'The ping is held back on purpose while ovenbird is not healthy: a component keeps crashing, MQTT is disconnected, HeishaMon is not alive, the history is not being written, or the control loop has not ticked recently. So the warning also comes when the service runs but cannot control. Advanced → Health shows the ping as healthy after the first successful call, as failing when a call fails and as held back with the reason.',
    },
    {
      id: 'setup',
      kind: 'do',
      title: 'Set it up',
      body: 'In [Settings → Alerts](#/settings/alerts), under **Watchdog ping**:',
      steps: [
        'Create the receiving side (see the next two sections) and copy its address.',
        'Paste the address under **Watchdog address**. It is stored on the ovenbird server and never shown again.',
        'For an address that starts with `http://`, switch on **Allow plain http**.',
        'Optionally set **Time between pings**: 1 to 60 minutes, 5 is a good choice.',
        'Press **Save**, then **Send test ping**. The receiving side should see the call.',
      ],
      target: 'settings/watchdog.setup',
    },
    {
      id: 'interval',
      kind: 'know',
      title: 'Interval and the warning time',
      body: '**Time between pings** is 1 to 60 minutes, 5 by default. Let the receiving side warn after about three missed pings (15 minutes at the default): one missed call is a hiccup, three is an outage. A shorter interval notices sooner but makes more calls.',
    },
    {
      id: 'plain-http',
      kind: 'know',
      title: 'Plain http and the address rules',
      body: 'An `https://` address is accepted as it is. An `http://` address needs **Allow plain http**: it is fine for a Home Assistant webhook on your own network, but not for an address on the internet, since the ping and the address would travel unprotected. The address may not contain a user name or password, and ovenbird does not follow redirects: use the final address. Because the address often is the only secret (a webhook id), ovenbird never shows it again, in the app, in exports, diagnostics or logs; it only shows the host.',
    },
    {
      id: 'healthchecks',
      kind: 'do',
      title: 'Option 1: an outside service',
      body: 'A service such as healthchecks.io gives you an address to call and warns you (by email, phone or chat) when it stops being called. It is the most complete choice, because it also notices when your whole network or the machine ovenbird runs on is down. Create a check with a period of 5 minutes and a grace time of about 10 minutes, and paste its address.',
    },
    {
      id: 'ha-webhook',
      kind: 'do',
      title: 'Option 2: a Home Assistant webhook',
      body: 'Without an outside service, one Home Assistant automation does the job. Build it like this:',
      steps: [
        'Create an automation in **restart** mode, so every call starts it over.',
        'Add a trigger of type **Webhook**: choose a long random webhook id, allow only the GET method and switch on **Only accessible from the local network**.',
        'Add a second trigger **Home Assistant start**, so the count also begins after Home Assistant restarts and an ovenbird that was already down is still noticed.',
        'As action, first **wait 15 minutes**, then send a notification with the notify service of your choice. The message only goes out when no call arrived for 15 minutes (three missed pings).',
        'In ovenbird, paste `http://<home-assistant>:8123/api/webhook/<your-webhook-id>` as **Watchdog address**, switch on **Allow plain http**, save and send a test ping.',
      ],
      target: 'settings/watchdog.ha-webhook',
    },
    {
      id: 'limits',
      kind: 'know',
      title: 'What it cannot cover',
      body: 'When ovenbird and Home Assistant run on the same machine and that machine goes down, neither can warn you; use an outside service if that matters. The ping also says nothing about the heat pump itself being healthy, only that ovenbird is alive and in a state to control it.',
    },
    {
      id: 'locked',
      kind: 'know',
      title: 'Set by the installation',
      body: 'The ping can also be set in the environment: `OVENBIRD_NOTIFY_DEADMAN_URL`, `OVENBIRD_NOTIFY_DEADMAN_INTERVAL_S` and `OVENBIRD_NOTIFY_DEADMAN_ALLOW_HTTP`. A field that is set there is locked in the app and wins over a saved value.',
    },
  ],
  questions: [
    {
      id: 'no-ping',
      q: 'The test ping fails.',
      a: 'The message says why. Typical causes: an `http://` address without **Allow plain http**, a typo in the address or webhook id, a redirect (use the final address), or Home Assistant that cannot be reached from ovenbird. Check the receiving side as well.',
    },
    {
      id: 'false-alarm',
      q: 'I get a warning while ovenbird seems fine.',
      a: 'Check [Advanced → Health](#/advanced/health): the ping is held back while ovenbird is not healthy, for example when the connection to the broker or HeishaMon is down, and the page names the reason.',
    },
  ],
  related: ['settings/notify', 'system', 'system/trial'],
  aliases: ['dead-man', 'deadman', 'ping', 'healthchecks', 'heartbeat', 'webhook', 'uptime'],
};
