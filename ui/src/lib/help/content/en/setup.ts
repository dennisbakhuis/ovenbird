import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'setup',
  title: 'Setup guide',
  lead: 'Eight short steps to get ovenbird ready, and the road from watching to taking over the pump. Nothing is blocked: work through the steps in any order.',
  art: 'welcome',
  sections: [
    {
      id: 'guide',
      kind: 'see',
      title: 'The eight steps',
      body: 'Each step has a state: **Done** (ovenbird sees it is in order), **To do**, **Optional** or **Skipped**. The first, third, fourth and fifth steps are needed before ovenbird takes over: the connection to the heat pump, a room thermometer that reports fresh values, the heating type and the heating curve. Home Assistant, weather, notifications and comfort are optional; **Skip** one you do not want and it counts as done.\n\nThe button of a step opens the exact setting. A link **Back to the setup guide** brings you back. The heating curve is done once you changed it; if it is fine as it is, tick **My heating curve is fine**.',
      target: 'setup.guide',
    },
    {
      id: 'step-connect',
      kind: 'do',
      title: 'Step 1: Connect to the heat pump',
      body: '**Required.** ovenbird reads the pump through HeishaMon over MQTT. The step is **Done** when HeishaMon answers. Open [Connections](#/settings/connections) and enter the address of your MQTT broker (host, port, user name and password if it needs them) and the HeishaMon **base topic**, usually `panasonic_heat_pump`. Press **Test connection** before you save: it tells you whether the broker works and whether HeishaMon data arrives under that topic.',
    },
    {
      id: 'step-ha',
      kind: 'do',
      title: 'Step 2: Home Assistant',
      body: '**Optional.** Done when the connection to Home Assistant is up. With it you can use Home Assistant sensors, such as a room thermometer, and see ovenbird there. Open [Connections](#/settings/connections), enter the address and a long-lived access token of a non-admin user, test and save. ovenbird only reads from Home Assistant. Skip the step if you do not use it.',
    },
    {
      id: 'step-room',
      kind: 'do',
      title: 'Step 3: Room thermometer',
      body: '**Required.** Done when a sensor is chosen and its value is fresh. Open [Sensors](#/settings/sensors) and pick the thermometer in the room that matters most, usually the living room. Without a fresh value ovenbird runs on the heating curve alone and cannot correct for the room. See the help on sensors.',
    },
    {
      id: 'step-emitter',
      kind: 'do',
      title: 'Step 4: Heating type',
      body: '**Required.** Say how the house is heated: floor heating, radiators or a mix. That sets sensible water temperatures (a preset curve and limits). Open [Heating](#/settings/heating). The step is done once you chose one, or the installation fixes it.',
    },
    {
      id: 'step-curve',
      kind: 'do',
      title: 'Step 5: Heating curve',
      body: '**Required.** Look at the curve that turns the outside temperature into a water temperature. Change it, or tick **My heating curve is fine** when the preset suits your house; the step is then done (it is remembered on this device). Open [Heating](#/settings/heating).',
    },
    {
      id: 'step-weather',
      kind: 'do',
      title: 'Step 6: Weather',
      body: '**Optional.** Done when the forecast is on and a location is set. It lets ovenbird look ahead and fills the weather page; it is for your information and does not change the control. Open [My house](#/settings/house).',
    },
    {
      id: 'step-notify',
      kind: 'do',
      title: 'Step 7: Notifications',
      body: '**Optional, but recommended before you take over.** Add a channel for alerts (ntfy, Telegram or a Home Assistant notify service) and send a test. The step is done when a channel exists and a test arrived. Open [Alerts](#/settings/alerts). Add the watchdog ping there too.',
    },
    {
      id: 'step-comfort',
      kind: 'do',
      title: 'Step 8: Comfort and quiet hours',
      body: '**Optional.** Done when you set the room temperature you want, or quiet hours (when the pump should be quiet). Open [Comfort](#/settings/comfort) and [Quiet hours](#/settings/quiet).',
    },
    {
      id: 'phases',
      kind: 'see',
      title: 'Watching, trial run, in control',
      body: 'The track under the steps shows where ovenbird is. In **Watching** it reads the pump and decides, but sends nothing. In the **Trial run** it controls the pump and you compare the first week with before. When the trial is done, **ovenbird is in control**. The checklist below holds what is still needed before go-live; the details are in [Advanced → Go-live](#/advanced/golive).',
      target: 'setup.phases',
    },
    {
      id: 'status',
      kind: 'know',
      title: 'Where the guide shows up',
      body: 'While ovenbird is not in Auto and a required step is open, [Status](#/status) shows a card **Setup n/8: continue**. Once everything required is done, or ovenbird is in Auto, the card goes away. The guide stays here for later.',
    },
  ],
  related: [
    'switching',
    'system/trial',
    'status',
    'settings/sensors',
    'settings/mqtt',
    'settings/notify',
  ],
  aliases: ['first run', 'onboarding', 'wizard', 'getting started'],
};
