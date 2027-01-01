# Changelog

## 0.12.1 - 2027-01-01

- New, off by default: raise late, release in steps. After a start or a defrost the minimum-run protection lifts the water later and brings it back down one degree at a time, so the pump slows down by itself instead of stopping when the protection ends. A room hovering at its target does not make it go up and down, and a toggling outside reading does not keep the protection on.
- New: the daily insight separates the compressor starts after a defrost from the others (Energy, wear), and the MCP server has read tools for the configuration, the command journal, run statistics, weather and shadow divergence.
- Fixed: the daily insight no longer fails for a period longer than the command journal is kept.

## 0.12.0 - 2026-12-30

- New, off by default: a room trend term. Underfloor heating answers hours late, so the room correction can also look at how fast the room warms or cools.
- New, off by default: the floor stop. At the pump's minimum speed a lower setpoint stops the compressor, so ovenbird lowers it there only when it means to stop (Off, Shadow or On).
- Fixed: after a restart ovenbird no longer refuses for up to 5 minutes while it waits for HeishaMon's next full update; unchanged values from before the restart count at their real age, and nothing is sent until HeishaMon confirms them.
- Simulator: calibrated against a pump whose minimum speed rises in cold weather.

## 0.11.1 - 2026-12-26

- Fixed: the slow start no longer stops the compressor right after a start. It now waits two minutes before lowering the water, stays within 1 K of the outlet, and restores the water at once when the compressor stops.

## 0.11.0 - 2026-12-24

- New: the house curve, learned from your house and the forecast and proposed nightly, as advice only: it is shown next to every decision; driving the water (mode On) stays locked until a later evaluation passes.
- Fixed: after Shadow beside another controller, the first night no longer starts with a stale room correction.

## 0.10.1 - 2026-12-23

- The API reference on Advanced → Access & API loads again.

## 0.10.0 - 2026-12-23

- Advanced → Access & API: create and revoke API keys, browse the API, and set up an AI
  assistant (MCP) with a key of its own.
- ntfy and the watchdog ping can now be set in Settings → Alerts, each with a test button.
- More downloads (capture, CSV, diagnostics zip) and installation settings always visible.
- Help is complete, with a short "?" on every card.

## 0.9.3 - 2026-12-23

- Failed logins from one IPv6 network count together, and many failed admin logins from
  different addresses are logged as a warning.
- The audit log's daily limit counts per token, so your own actions stay logged.

## 0.9.2 - 2026-12-23

- Security fixes from a second audit: bounded HeishaMon, Home Assistant and weather input,
  limits on exports and live connections, and a safer power and safety-hold path.
- The Shadow page no longer reloads its data many times a second; replies are compressed and
  the app's files are cached, so pages load faster.
- Clearer energy charts, a filter for long sensor lists, and larger links on Home.

## 0.9.1 - 2026-12-22

- The published version with the 0.9.0 changes below (0.9.0 was not published).

- Knows when the pump is switched off at the wall panel and then sends nothing.
- Optional: switch the pump off for a wood stove or the summer, and time schedules.
- Records everything the HeishaMon publishes, with a daily table, and shows degree days and
  COP per month, year and season, grid and solar figures and a HeishaMon health card.
- Pro mode for more pump settings, board alarms, and options borrowed from HeishaMoNR.
- A read-only token for a job that pulls the data. See docs/upgrading-0.9.md.

## 0.8.7 - 2026-12-16

- The published version with the 0.8.5 changes below (0.8.5 and 0.8.6 were not published).

## 0.8.5 - 2026-12-16

- Fixes unreadable buttons in the installed app (such as the setup card's continue button) and
  restores the buttons' intended weight and size.
- Dark theme: readable alarm badge and red buttons; a readable electric power value.

## 0.8.4 - 2026-12-16

- A light/dark/automatic switch in the top bar.
- Fixes an unreadable button on the Setup guide and a Why row that opened Replay.
- Accessibility fixes, a clearer heading scale and Dutch texts loaded only when used.

## 0.8.3 - 2026-12-16

- The comfort card on Home is white (light) or the normal card colour (dark), as in the
  clear water style.

## 0.8.2 - 2026-12-16

- The first published version with the 0.8.0 changes below (0.8.0 and 0.8.1 were not
  published).

## 0.8.0 - 2026-12-16

- Changed: the UI is reorganised into five areas (Home, Insights, Status, Settings,
  Advanced), with settings in 11 task-based sections, search, a setup guide and plainer
  names in English and Dutch. Old links keep working.
- Changed: a lighter, more colourful look with a softer dark theme.
- Added: quick save with undo for the comfort target and other everyday settings, a Status
  page with one card per problem and what you can do about it, and an Energy tab.

## 0.7.0 - 2026-12-15

- Security: a hardening release after a security audit. Failed-login lockout cannot be
  evicted by a flood of usernames; a service without an admin password checks the Host
  header; request bodies, history, trial and decision-series queries, WebSocket connections,
  notification sends and replays are bounded; the Supervisor token never goes to another
  host; malformed peer input no longer stops the service.
- Changed: recorded envelope rule corrections need an admin's confirmation before the
  go-live checklist turns ok. A new replay is refused while one still runs.
- Changed: an admin password shorter than 12 characters is reported on the System page.
- Changed: the config store moves to schema 3; to go back to 0.6.x restore the backup taken
  before the upgrade.

## 0.6.6 - 2026-12-12

- Added: an on/off switch for ovenbird (System → Mode, and the Home Assistant integration's
  Control switch). Switching on no longer needs an administrator.
- Added: the first start in Auto comes up switched off and sends nothing until you switch
  it on (also after upgrading an installation that already runs in Auto).

## 0.6.5 - 2026-12-11

- Changed: quiet mode around a compressor start (still off by default) now sets the quiet
  level as soon as a run ends, so the next start is already quiet. Two new settings: switch
  that off, and an outside temperature below which no quiet mode is used around a start
  (−5 °C). The start level now defaults to 3.
- Documentation: switch on HeishaMon's "Installer settings" topic group; newer firmware
  leaves it off, and ovenbird needs its `Max_Pump_Duty`.
- Fixed: after switching the yearly archive in System → Data, Settings → Data showed the
  old value for up to 15 seconds.

## 0.6.4 - 2026-12-09

- Added: the Home Assistant notification channel also accepts a notify entity such as
  `notify.telegram_name`, the form the Telegram integration uses. Enter it in the same
  field as a notify service.

## 0.6.3 - 2026-12-09

- Added: the Safety net card on the System page shows the envelope rule for the HeishaMon
  as text with a copy button, made from your current limits. The documentation explains
  what the rule does and how to install it.
- Added: Settings, Room has "Normal silence" and "Silence that is not normal" for a room
  sensor that only reports on change, so a steady room no longer causes a warning.
- Added: alarms can also go to Telegram and to a Home Assistant notify service (such as
  the companion app on your phone), next to ntfy, set up in the app.

## 0.6.2 - 2026-12-06

- Fixed: a tab left open for hours could show a racing clock when you came back to it, as
  if a simulation was running. Nothing was wrong on the server.

## 0.6.1 - 2026-11-29

- Fixed: after an upgrade the first page load could show empty charts or missing styles
  behind a reverse proxy with a rate limit. The page now loads far fewer files and retries
  a refused read. Stored history was never affected.

## 0.6.0 - 2026-11-28

- Removed: the house model, its weekly learner, the model plan and the What if views. The
  image shrinks from about 356 to about 146 MB. Stored settings of the model are ignored;
  files in the data directory's `models/` folder stay and can be deleted by hand.
- New House page: heat loss, balance temperature and the heat from the heat pump, from
  the daily figures (needs about 10 heating days).
- New and off by default: sun day shift, summer switch, quiet after a compressor start.
  The sun day shift is experimental: it records only (`shadow`) unless you tick that you
  want to try it, which makes `On` available. In the simulator it made houses with large
  sun-facing windows too warm. Boost and away are on the Home page. Settings has a
  Features section.
- The version is shown next to the logo (on the phone at the top of More).
- New warning for too many compressor starts.
- Fixed: "Live connection lost" no longer shows on every page load.
- Set the time zone (`control_timezone`) for the day shift and the quiet windows.

## 0.5.0 - 2026-11-27

- New House page with the learned house model: facts, limits, learning settings, three trust
  checks, what-if and heat balance. The model is refitted weekly at night inside the app
  (low priority, off with `house_learn_enabled`); the image grows from 146 to about 356 MB.
- Model plan: off by default, `shadow` computes a bounded room-target shift without effect.
- Deice mode shown during a defrost; Home Assistant's copies of the heat pump are grouped
  in the sensor pickers. Settings is an icon in the top bar.

## 0.4.1 - 2026-11-26

- Fixed: the Home Assistant connection never subscribed to the sensors, so the room
  temperature stayed empty.
- Low water flow during a defrost has its own warning, aware of the heat pump's deice
  mode, and can be logged only (Settings → Monitors → No flow during defrost).

## 0.4.0 - 2026-11-25

- First public release of ovenbird as a Home Assistant app: ingress web UI, shadow mode by
  default, the MQTT broker set in the app options, Home Assistant sensors chosen in the
  app, Replay of stored decisions, data export and a yearly archive. Pre-alpha.
