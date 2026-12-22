# Data export: the contract for a daily pull

ovenbird records everything HeishaMon publishes and keeps it in `history.db`. A scheduled
job (planned: a Prefect flow that replaces the climate-capture recorder) pulls a day at a
time and writes it to the Datalake. This page is the contract that job relies on. The
endpoints themselves are specified in [api-v1.md](api-v1.md).

## What is recorded

| Signal ids | What | Kind |
| --- | --- | --- |
| `main/<Topic>` | all 144 HeishaMon `main` topics (`decode.h`); the controller reads only the ones it knows, the rest are recorded only | number, enum, text (`main/Error`, `main/Heat_Pump_Model`) |
| `extra/<Topic>` | the 6 measured power topics of K/L-series pumps | number (W) |
| `optional/<Topic>` | the 7 optional-PCB requests | enum |
| `1wire/<id>` | 1-wire temperatures | number (°C) |
| `1wire/<id>/alias` | 1-wire aliases | text |
| `s0/Watt/<n>`, `s0/Watthour/<n>`, `s0/WatthourTotal/<n>` | S0 kWh meters | number (W, Wh) |
| `opentherm/read/<name>`, `opentherm/write/<name>` | OpenTherm values | number or bool |
| `heishamon/<field>` | the board's `stats`: `uptime_s`, `voltage_v`, `free_memory_pct`, `free_heap_bytes`, `wifi_pct`, `mqtt_reconnects`, `total_reads`, `good_reads`, `bad_crc_reads`, `bad_header_reads`, `too_short_reads`, `too_long_reads`, `timeout_reads`, `rules_active` | number, stored once a minute and at once after a board restart |
| `ha/<entity_id>` | Home Assistant entities ovenbird reads (room sensor, ...) | number |
| `<signal id>` of a plain MQTT input | as configured | number |
| `derived/heat_delivered_w`, other `derived/*` | values ovenbird computes | number |

`GET api/v1/history/signals` lists what is stored, with unit and kind. Values the
firmware uses for "no sensor" (`-78`, `-128`) are out of range and not stored. Retained
MQTT deliveries carry no time and are never stored.

Raw samples are stored when a value **changes** (a number, enum or flag in `sample`, text
in `text_sample`); rollups of 1 min, 15 min and 1 h hold time-weighted means. The
record-only HeishaMon signals (every `main/*` topic the controller does not read, `extra/*`,
`optional/*`, `1wire/*`, `s0/*`, `opentherm/*`) and the `heishamon/*` stats get **no 1 min
rollups**, only 15 min and 1 h ones: about 120,000 rows a day less. Their 1 min values
(`GET history?step=60`, `export/series?step=60`) are rebuilt from the raw samples, so they
exist only within the raw retention; for a lossless copy pull them raw (`step=raw`).

The `daily` table holds one row per completed local day (energy, heat, starts, defrosts,
run time, highest compressor frequency, outside mean) and is kept forever. It reads only
control signals, which keep their 1 min rollups. A day's row is final once its coverage
(the share of the day with both heating power estimates) reaches 0.99. A row below that
is provisional: it remembers a fingerprint of its source (the number of 1 min rollup rows
of the heating power signals in `history.db`, or the month's archive file), and is
recomputed whenever that fingerprint changes, for example after a restore or when the
month's archive appears later. A day without any data is therefore never frozen empty. A
recomputation never lowers the coverage: once retention removed a day's data and no archive
has it, the row stays as it was.

With grid or solar signals configured (`grid_*`, `pv_*`) the row also holds
`grid_import_kwh`, `grid_export_kwh`, `pv_kwh`, `hp_pv_kwh` (the heat pump's electricity
attributed to solar) and `grid_estimated` (a figure integrated from power, not read from a
counter); `grid_signature` fingerprints the signals they were computed under, and rows with
another signature are recomputed (a chunk of days per step, one archived month per step;
a stored figure is never replaced by an empty one when the day's source is gone). A counter
that dips and recovers within six hours is ignored, and a day above 600 kWh is stored as
empty. `hdd` stays empty: degree days are computed when read from
`outside_mean_c` (`GET api/v1/insight/periods`), so a changed base applies to the whole history.
The table `weather_day` of `history.db` holds the daily mean temperatures of the weather
archive (1991 on; only with the weather switch on); each row keeps the location it was
fetched for, and a location more than 10 km away replaces the whole table.

## Retention

Pick the retention preset **long** (Settings → Data & backup): raw samples 31 days, 1 min
rollups 366 days, 15 min and 1 h rollups forever, decisions 366 days. A daily pull then
has a month to catch up after an outage of the job before raw data is gone. The monthly
archive (`archive/YYYY-MM.zip`) keeps the rollups and journals of every month but not
the raw samples.

## Endpoints

All are `GET`, open to the `read` role. A pulling job authenticates with
`Authorization: Bearer <OVENBIRD_READ_TOKEN>`, the read-only token (set in the
environment of the deployment, at least 32 characters; it cannot write or fetch the
configuration export, the signals list, the audit or the diagnostics). The operate token
and the admin's Basic credentials also work but grant more. The endpoints stream with
`Accept-Encoding: gzip`.

| Endpoint | Use |
| --- | --- |
| `export/series?signals=all&step=raw&format=ndjson&carry=false&from=..&to=..` | every stored change in the window, one JSON object per value: `{"at", "signal", "unit", "value"}` |
| `export/series?signals=all&step=60&format=ndjson&from=..&to=..` | 1 min rollups with `min` and `max` (rebuilt from raw samples for record-only signals, see above) |
| `export/capture?from=..&to=..` | the same changes as capture-format JSONL (`{"t", "k", "p"}` per line after a header) plus synthetic 300 s repeats (`"syn": true`, see below), for the replay and simulation tools of `capture/` and `packages/sim` |
| `export/journal/{decisions,commands,alarms,forecast}?format=ndjson&from=..&to=..` | the controller's journals |
| `history/signals` | the signal inventory |

## The daily window

- A run pulls one **completed** day: `from` = midnight, `to` = the next midnight. Use
  UTC days (`2027-01-15T00:00:00Z` to `2027-01-16T00:00:00Z`) to match the Datalake
  partitions, or local days of the installation's `control_timezone` to match the
  `daily` table; be consistent per dataset.
- Run it at least an hour after the window ends (for example 01:30 UTC), so the last
  held values of the day have reached the rollups.
- Windows are half-open `[from, to)`. With `carry=false` a raw export holds only the
  changes inside the window, so consecutive days never repeat a value. To rebuild the
  state at the start of a day, read the previous day's last value of each signal (or
  pull once with `carry=true`).

## Suggested Datalake layout

```
raw/ovenbird/series/signal=<id>/year=YYYY/month=MM/YYYY-MM-DD.parquet
raw/ovenbird/rollup_60/signal=<id>/year=YYYY/month=MM/YYYY-MM-DD.parquet
raw/ovenbird/journal/<kind>/year=YYYY/month=MM/YYYY-MM-DD.parquet
raw/ovenbird/capture/year=YYYY/month=MM/YYYY-MM-DD.jsonl.gz
```

Partition on the signal id as it is (escape `/` per the writer's rules, for example
`main%2FOutside_Temp`). Columns of the series files: `at` (UTC timestamp), `value`
(double; a separate `text` column for text signals), `unit`.

## Idempotency and de-duplication

- A day file is written whole and replaced on a rerun: re-pulling a window returns the
  same rows as long as retention has not removed them.
- Keys: `(signal, at)` is unique in a raw series export; `(signal, at)` per step in a
  rollup export; `(t, k, p)` in a capture export (repeats fall on a fixed 300 s grid from
  each change, so two pulls give the same ones). Rows of the same key in two pulls are
  the same value.
- A raw sample can move only when the service restarts in the middle of a value: the
  first value after a start is stored again with its new time. De-duplicate on
  consecutive equal values per signal if that matters.
- `heishamon/*` numbers are stored once a minute, so `export/capture` holds one `stats`
  record per minute, not one every 5 s as the board publishes it.

## Capture export: changes plus synthetic repeats

History stores changes, not HeishaMon's full dump every 300 s. A replay that only saw
the changes could not tell "unchanged" from "silent": a constant signal such as
`main/Heating_Mode` would go stale after its 330 s limit and the controller would refuse.
`export/capture` therefore adds the repeats back:

- Every value of a HeishaMon signal (`main/*`, `extra/*`, `optional/*`, `1wire/*`, `s0/*`,
  `opentherm/*`) is repeated every 300 s after its change, also a change before the window,
  so a single day file is self-contained within five minutes.
- A repeat is only written while the signal's rollups show the value was held: a gap (a
  value that became unavailable, an outage longer than the signal's hold limit) or the next
  change ends them. For control signals this is exact to the second through the 1 min
  rollups; record-only signals use their 15 min rollups (bounded by the hold limit after
  the last reading). A text value (`main/Error`, a 1-wire alias) repeats while
  `main/Heatpump_State` was held.
- A repeat is marked `"syn": true`; tools that want the stored changes only drop those
  lines. The recorder in `capture/` never writes this key.
- Home Assistant and plain MQTT inputs are not repeated (HA does not republish; their
  staleness follows HA's own timestamps or the input's settings).
- A thermostat attribute ovenbird reads (`ha/climate.x#current_temperature`) is exported
  under that key, with the attribute value as `state`; replayed it becomes the same signal.

On a recorded day (14 Nov 2026, 17 signals) this adds about 16 % records (3,201 repeats to
20,281 changes); replayed through the default staleness policy, no control signal is
stale at any minute, against stale `Heating_Mode`, `Operating_Mode_State` and
`Heatpump_State` all day without the repeats.
