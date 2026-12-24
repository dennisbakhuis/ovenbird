import type { GlossaryEntry } from '$lib/help/types';

export const glossary: GlossaryEntry[] = [
  {
    id: 'room-feedback',
    term: 'Room correction',
    short:
      'How ovenbird adjusts the water temperature when the room is warmer or colder than your comfort target.',
    body: 'Too cold: it adds a little to the heating curve; too warm: it takes a little off, within a limit (3 K by default). One part reacts at once; another part, the integrator, builds up slowly over hours to remove a lasting difference. Without a trusted room value it pauses, and a warming correction fades out over 24 hours. While ovenbird is not in control (Shadow, paused, released, off, a command hold) the integrator is frozen, because the room then says nothing about ovenbird’s setpoint; when ovenbird takes control again after Shadow it starts at zero. Its settings are part of [Heating](#/settings/heating?field=control_feedback_enabled). Node-RED calls it RTC.',
    related: ['comfort-band', 'room-sensor', 'heating-curve'],
    aliases: ['RTC', 'room temperature correction', 'room feedback', 'kamercorrectie'],
  },
  {
    id: 'comfort-band',
    term: 'Comfort band',
    short:
      'The range around your comfort target in which the room counts as comfortable: half a degree either side.',
    body: 'Drawn as the green part of the room bar. Room correction still aims at the target itself.',
    related: ['room-feedback'],
  },
  {
    id: 'room-sensor',
    term: 'Room sensor',
    short: 'The thermometer that tells ovenbird how warm the room is.',
    body: 'A **periodic** sensor reports on a schedule. An **on change** sensor only reports when the value moves; ovenbird then holds its last value while the device shows other signs of life, such as its humidity. A held value can be checked against a second sensor and slowly loses its power to cool the water, so a dead sensor cannot leave the house cold.',
    related: ['room-feedback', 'stale', 'signal'],
  },
  {
    id: 'stale',
    term: 'Stale',
    short: 'A value too old to trust. ovenbird does not control on stale values.',
    body: 'Every signal has a maximum age. For the room sensor it depends on its type: a few report intervals for a periodic sensor, the silence limit for an on-change sensor.',
    related: ['signal', 'room-sensor'],
  },
  {
    id: 'hold',
    term: 'Hold',
    short:
      'A period in which ovenbird waits: it sends no commands to the pump, while it keeps deciding.',
    body: 'It starts when someone else changes a pump setting or a command is not confirmed. The pump keeps its own value meanwhile. By default the first lasts 1 hour and the second 4 hours; the third within 12 hours waits until an administrator releases it. The screen says "ovenbird is waiting until 18:25". See [Holds](#/status/holds).',
    related: ['foreign-writer', 'alarm'],
  },
  {
    id: 'foreign-writer',
    term: 'Foreign writer',
    short:
      'Anything other than ovenbird that changes a pump setting: the Panasonic remote, Node-RED or another app.',
    body: 'ovenbird notices because the pump reports another value than the one it sent. It raises an alarm and holds rather than fight over the pump. In Shadow another controller is expected, so it raises nothing.',
    related: ['hold'],
  },
  {
    id: 'wood-stove',
    term: 'Wood-stove mode',
    short:
      'While a wood stove heats the room with the sensor, ovenbird lowers the heating curve by a fixed back-off instead of cooling the whole house.',
    body: 'It starts by itself when the room gets 1.5 K above the comfort temperature or rises fast, or by hand with **Stove on…** on Home. Room correction pauses and keeps its value; the pump keeps running, so the other rooms stay warm. It ends when the room has cooled again, after 8 hours at the latest. See [Wood stove](#/settings/stove).',
    related: ['room-feedback', 'heating-curve', 'room-sensor'],
    aliases: ['stove', 'fireplace', 'kachel', 'houtkachel', 'open haard'],
  },
  {
    id: 'auto-mode',
    term: 'Auto',
    short:
      'The mode in which ovenbird reads the pump, decides every minute and sends the water setpoint.',
    body: 'Only possible when the installation allows it. **Switch off** on [Status](#/status) stops sending until you switch it on.',
    related: ['shadow', 'decision'],
  },
  {
    id: 'shadow',
    term: 'Shadow',
    short: 'ovenbird reads and decides every minute, but never sends anything to the pump.',
    body: 'Used to watch ovenbird before it takes over, while it is switched off, and after the settings store was lost. The pump keeps heating on its own settings.',
    related: ['auto-mode', 'decision'],
    aliases: ['shadow mode', 'watch only', 'reads and decides'],
  },
  {
    id: 'envelope',
    term: 'Safety envelope',
    short:
      'A band around the emitter’s preset heating curve that every curve and every setpoint must stay within.',
    body: 'By default 6 K below and 5 K above the preset curve, together with the minimum and maximum water temperature. ovenbird clamps every setpoint to it, and the curve editor draws it in green. A matching rule on HeishaMon itself, to keep the pump inside the band when ovenbird is down, is planned but not part of this version: if ovenbird stops, the pump keeps the last setpoint it received.',
    related: ['emitter', 'heating-curve', 'setpoint'],
    aliases: ['fallback', 'safety', 'safety band'],
  },
  {
    id: 'emitter',
    term: 'Heating type',
    short: 'How heat leaves the water into your rooms: floor heating, radiators or both.',
    body: 'Also called the emitter. The choice sets the preset curve, the safety limits and the tuning. See [Heating](#/settings/heating?field=control_emitter).',
    related: ['preset', 'envelope'],
    aliases: ['emitter', 'radiators', 'floor heating'],
  },
  {
    id: 'preset',
    term: 'Preset',
    short: 'The starting values that come with a heating type.',
    body: 'A setting you have not changed follows the preset, and moves with it when you switch heating type. A value you set yourself is kept.',
    related: ['emitter'],
  },
  {
    id: 'config-version',
    term: 'Configuration version',
    short: 'The number of a saved set of settings. Every apply or rollback makes a new one.',
    body: 'The mode sheet behind the mode chip shows the version in use, for example Settings v12. [Data & backup](#/settings/data) lists them all.',
    related: ['draft', 'audit'],
  },
  {
    id: 'control-state',
    term: 'Who controls the pump',
    short:
      'One sentence in the status bar: ovenbird controls the pump, only watches, waits, is switched off, may not send, or is off.',
    body: 'It follows what ovenbird actually does, not only the mode: in Auto during a [[hold]] it says "ovenbird is waiting". Whenever ovenbird does not send, a line under the status bar shows **would send** (ovenbird’s value) next to **pump has** (what the pump runs on). The mode chip is green only while ovenbird sends.',
    related: ['auto-mode', 'shadow', 'hold'],
  },
  {
    id: 'cooling-authority',
    term: 'Trust in the room value',
    short:
      'How much ovenbird still lets the room value lower the water temperature, from 100 % to 0 %. Technical name: cooling authority.',
    body: 'A sensor that reports only on change can hold one value for a long time. The longer it is unchanged, the less ovenbird trusts it to cool the house down; at 0 % it ignores it for cooling. A room value the cross-check sensor disagrees with is not trusted at all.',
    related: ['room-sensor', 'room-feedback'],
  },
  {
    id: 'simulation',
    term: 'Simulation',
    short:
      'An installation that runs against a simulated heat pump, often on a faster clock. The top bar shows SIMULATION.',
    body: 'Nothing reaches a real pump. When the service clock differs from your device by more than 5 minutes, the service’s date and time show under the status bar, so the times on the page make sense.',
    related: ['heishamon'],
  },
  {
    id: 'draft',
    term: 'Unsaved changes',
    short:
      'Changes to the settings that you have not applied yet. They stay in this browser until you apply or discard them.',
    related: ['preview', 'config-version'],
    aliases: ['draft', 'pending changes'],
  },
  {
    id: 'preview',
    term: 'Preview',
    short:
      'The check before applying: the effect right now, and a replay of the last 24 hours with your settings.',
    body: 'The replay feeds the recorded inputs to the controller with your settings. It is open loop: the house did what it did under the old settings, so the replay shows how the setpoint would have differed, not how warm it would have been. A replay check first reproduces the recorded decisions; when that fails, the result is only an indication.',
    related: ['draft', 'decision'],
  },
  {
    id: 'audit',
    term: 'Audit trail',
    short:
      'The record of who did what: settings applied, switching off and on, released holds, pump settings and refused requests.',
    body: 'Rows are only added, never changed. See [Audit](#/status/audit).',
    related: ['config-version'],
  },
  {
    id: 'alarm',
    term: 'Alarm',
    short: 'A message from ovenbird’s checks that something is wrong or unusual.',
    body: 'Three levels: **critical** (a safety limit; ovenbird then only lowers the water temperature), **warning** (needs a look) and **info**. An alarm clears by itself when its cause is gone. See [Status](#/status). ovenbird sends no notifications yet: alarms show only in the app.',
    related: ['hold'],
    aliases: ['fault', 'error', 'notification', 'storing'],
  },
  {
    id: 'signal',
    term: 'Signal',
    short:
      'One live value ovenbird receives, such as the outside temperature or the room humidity, with its age.',
    body: 'All signals are on [Signals](#/advanced/signals).',
    related: ['stale', 'heishamon'],
  },
  {
    id: 'heishamon',
    term: 'HeishaMon',
    short:
      'The small board on the Panasonic heat pump that reports its values and passes on commands, over MQTT.',
    related: ['mqtt', 'signal'],
  },
  {
    id: 'mqtt',
    term: 'MQTT',
    short:
      'The messaging system that HeishaMon and ovenbird use to exchange values and commands, through a broker.',
    related: ['heishamon'],
  },
  {
    id: 'ha-link',
    term: 'Home Assistant link',
    short:
      'ovenbird’s read-only connection to Home Assistant, for the room sensor and other values.',
    body: 'When it is down for 5 minutes an alarm is raised, and room values from Home Assistant are trusted for a shorter time.',
    related: ['room-sensor', 'signal'],
  },
  {
    id: 'decision',
    term: 'Decision',
    short:
      'What ovenbird works out every minute: the water setpoint, the parts it is made of, and why.',
    body: 'Each decision is stored with its inputs, so [Insights → Why](#/insights/why) can show why the temperature is what it is.',
    related: ['setpoint', 'auto-mode', 'shadow'],
  },
  {
    id: 'divergence',
    term: 'Divergence',
    short:
      'The difference between the water temperature ovenbird would set and the one the pump actually runs on.',
    body: "While ovenbird only watches next to another controller, such as Node-RED, it compares the two every minute. A difference above 1 K that lasts is an **episode**; each one shows ovenbird's reason, so you can judge whether it is explained. See [Shadow](#/advanced/shadow).",
    related: ['shadow', 'release-control'],
    aliases: ['shadow', 'shadow mode', 'afwijking', 'comparison', 'baseline'],
  },
  {
    id: 'release-control',
    term: 'Release control',
    short:
      'Handing the pump back: ovenbird stops, restores the pump settings it found at go-live and stays switched off.',
    body: "At go-live ovenbird records the pump's water temperature, pump duty and quiet level. Release control writes back every value that differs, checks each one and then stays switched off, so the pump runs on its own settings again or another controller can take over. A **rehearsal** does the same as a drill. The target is under 5 minutes. See [Go-live](#/advanced/golive).",
    related: ['divergence', 'shadow', 'auto-mode'],
    aliases: ['hand back', 'rollback', 'release', 'teruggeven', 'fallback'],
  },
  {
    id: 'quick-save',
    term: 'Quick save',
    short: 'A setting that saves by itself a moment after you change it, with an Undo.',
    body: 'Used for everyday settings such as the comfort temperature, boost and away defaults, quiet windows and alert preferences. Each quick save is still a [[config-version|version]] you can roll back. When it cannot save straight away, it waits as an [[draft|unsaved change]]. See [Settings](#/settings).',
    related: ['draft', 'config-version'],
    aliases: ['undo', 'saves straight away'],
  },
  {
    id: 'expert-view',
    term: 'Expert view',
    short:
      'A switch on this device that shows the Advanced pages and the technical details of each setting.',
    body: 'It adds the [Advanced](#/advanced) pages, the Commands and Audit tabs of Status, and under each setting its config key and default. It is kept on this device only and is off by default. Switch it on under [Settings → This device](#/settings/app).',
    related: ['shadow'],
    aliases: ['expert', 'advanced pages'],
  },
  {
    id: 'go-live',
    term: 'Go-live',
    short: 'The moment ovenbird takes over from your other controller, and the checks before it.',
    body: 'The checklist, the comparison of the first weeks with before and the hand-back live under [Advanced → Go-live](#/advanced/golive). Before it, ovenbird watches in [[shadow|Shadow]].',
    related: ['shadow', 'release-control', 'auto-mode'],
    aliases: ['trial', 'take over', 'overstap'],
  },
  {
    id: 'weather-compensation',
    term: 'Weather compensation',
    short: 'The water temperature follows the outside temperature along the heating curve.',
    body: 'Also called weather-dependent control (WAR). On by default; switch it off in [Settings → Heating](#/settings/heating?field=control_curve) to use one fixed water temperature. Room correction is a separate switch.',
    related: ['heating-curve', 'room-feedback'],
    aliases: ['WAR', 'weather-dependent control', 'weersafhankelijke regeling'],
  },
  {
    id: 'api-key',
    term: 'API key',
    short:
      'A long secret that lets a script or an AI assistant use ovenbird without the administrator password.',
    body: 'Made under [Advanced → Access & API](#/advanced/access/keys), with a name, a role (read or operate) and an optional expiry. It starts with `ovb_`, is shown once and can be revoked at once. Never administrator.',
    related: ['bearer-token', 'role', 'mcp'],
    aliases: ['token', 'ovb_', 'secret key'],
  },
  {
    id: 'bearer-token',
    term: 'Bearer token',
    short:
      'A secret sent in the Authorization header of a request: `Authorization: Bearer <secret>`.',
    body: 'Whoever holds it is let in with its role, so treat it like a password. ovenbird accepts API keys and the two tokens from the environment this way.',
    related: ['api-key', 'role'],
    aliases: ['authorization header', 'bearer'],
  },
  {
    id: 'mcp',
    term: 'MCP',
    short: 'Model Context Protocol: the common way an AI assistant such as Claude uses tools.',
    body: 'ovenbird’s MCP program turns its API into tools an assistant can call, with a key of its own. See [AI assistant (MCP)](#/advanced/access/mcp).',
    related: ['api-key', 'openapi'],
    aliases: ['model context protocol', 'ai assistant', 'claude'],
  },
  {
    id: 'openapi',
    term: 'OpenAPI',
    short:
      'A standard machine-readable description of an API: every endpoint, its parameters and its answers.',
    body: 'ovenbird serves its own at `api/v1/openapi.json`; the [API tab](#/advanced/access/api) builds its reference from it. Client generators and assistants can read it.',
    related: ['api-key', 'mcp'],
    aliases: ['swagger', 'openapi.json', 'api reference'],
  },
  {
    id: 'watchdog-ping',
    term: 'Watchdog ping',
    short:
      'A call ovenbird makes every few minutes while it is healthy, so an outside service can warn you when the calls stop.',
    body: 'Also called a dead-man ping. It is the only alert that works when ovenbird itself has stopped. Set it in [Settings → Alerts & notifications](#/settings/alerts).',
    related: ['alarm'],
    aliases: ['dead-man', 'deadman', 'heartbeat', 'healthchecks'],
  },
  {
    id: 'role',
    term: 'Role',
    short:
      'What a request may do: read (look), operate (also the daily controls) or administrator (everything).',
    body: 'The role comes from how you arrive: the administrator login, Home Assistant, an API key or a token. A key is never administrator. See [Advanced → Access & API](#/advanced/access).',
    related: ['api-key', 'trusted-proxy'],
    aliases: ['read', 'operate', 'admin', 'administrator', 'rights'],
  },
  {
    id: 'trusted-proxy',
    term: 'Trusted proxy',
    short:
      'A reverse proxy in front of ovenbird whose X-Forwarded-For header is believed, so ovenbird sees the real visitor.',
    body: 'Set with `OVENBIRD_TRUSTED_PROXIES`. Only requests from those addresses may name the visitor; from anywhere else the header is ignored. List only proxies you run.',
    related: ['role'],
    aliases: ['reverse proxy', 'x-forwarded-for', 'proxy'],
  },
];
