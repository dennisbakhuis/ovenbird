# Upgrading to 0.9

0.9.0 adds the features of the HeishaMoNR flow that ovenbird replaces. This page lists what an
existing installation notices. The full list of changes is in the [changelog](../CHANGELOG.md).
General upgrade steps are in [deploy.md](deploy.md#upgrade).

## Before

- Take the copy of the data directory as described under Upgrade in deploy.md. The history
  database migrates forward only (schema 7 to 10). See "Going back to 0.8.7" below before you
  rely on a downgrade.
- Do not hand over control and upgrade in the same step. Upgrade, then check in Shadow.

## Going back to 0.8.7

An older image does not refuse the migrated database, and it does not corrupt it. 0.8.7 on a
schema 10 `history.db` keeps running with the history switched off (it logs that the schema is
too new and retries), so nothing is recorded until the database matches again. 0.8.7 also does
not know the `control_schedule_*` settings: it drops them at the next configuration save. So on
0.8.7 do not save settings. To go back cleanly, stop the container, restore the copy of the data
directory taken before the upgrade (or import the configuration export taken before it), and
start the 0.8.7 image. History recorded since the upgrade is lost with the restore.

## What happens at the first start

- **Schema 7 to 10 of `history.db`.** They add the text sample table, the daily table (7),
  a basis column and removal of the 1 min rollups of record-only signals (8), the weather day
  table and the grid columns of the daily table (9) and the location of the weather days
  (10). On databases of 150 to 400 MB this took about 1 to 1.5 s. The config store is not
  migrated.
- **The daily table fills itself** from the rollups and the monthly archives, in chunks, in
  the minutes after the start. Insights → Energy shows the months, years and seasons as soon
  as it has rows.
- **Recording grows.** Every HeishaMon topic is stored, not only the 56 the controller reads,
  and the board's statistics once a minute. The raw samples are stored on change, so the
  growth depends on how often the extra topics change. The 1 min rollups of the extra topics
  are not kept, which saves most of the rows they would add. Look at Advanced → Data after a
  few days: it shows the size now and the projected size for the chosen retention preset.
  The preset "long" (31 days raw) bounds the raw samples.

## What stays the same

Nothing in the control changes unless an option is switched on:

- the power-off for a wood stove and for the summer, schedules, pro mode and the HeishaMoNR
  control options are off by default;
- the settings, the heating curve and the safety limits are untouched.

One behaviour is always on: a pump that is switched off at the wall panel is recognised. ovenbird
then sends nothing, freezes its integrator and raises the info alarm `pump_off_panel`, instead
of sending to an unpowered pump and raising room alarms. A pump that you switch off with the
panel on purpose therefore no longer looks like a control failure.

## What is new and on by default

- **Board alarms** (read errors, reconnects, free heap, Wi-Fi). They are warnings. Switch them
  off with **HeishaMon board alarms** under Settings → Alerts (`board_alarms_enabled`).
- **Open-Meteo archive requests**, only when the weather forecast is on. At the first start after
  the upgrade ovenbird fills the mean outside temperature of the days before its first day, and
  the 30-year normals, from the archive. The first fill is bounded, then it asks once a day for
  the new days. Without the weather switch nothing is requested and the degree days use only the
  days ovenbird measured.
- **Insights → Energy** gains the period views, and **Status** the HeishaMon card.

## Deploy in Shadow first

1. Start 0.9 in Shadow, or leave the mode as it is if it was already in Auto and you do not want
   the new options yet.
2. Switch the pump off and on at the wall panel once. Status should say that the pump is switched
   off at the panel and resume without an alarm.
3. To use the power-off, switch it on in Shadow first (Settings → Wood stove, or the summer
   section). On a stove evening the decision log shows that ovenbird would switch the pump off
   and on again, and why.
4. Only then switch to Auto.

## For a job that pulls the data

Set `OVENBIRD_READ_TOKEN` (at least 32 characters, different from the other secrets) in the
environment of the container and use it as a Bearer token. See [data-export.md](data-export.md)
for the daily window, the endpoints and the retention preset.
