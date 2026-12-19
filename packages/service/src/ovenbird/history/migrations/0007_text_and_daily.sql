CREATE TABLE signal_kinds (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    unit TEXT,
    kind TEXT NOT NULL CHECK (kind IN ('number', 'enum', 'bool', 'text'))
);

INSERT INTO signal_kinds (id, name, unit, kind)
SELECT id, name, unit, kind FROM signal ORDER BY id;

DROP TABLE signal;

ALTER TABLE signal_kinds RENAME TO signal;

CREATE TABLE text_sample (
    signal_id INTEGER NOT NULL REFERENCES signal (id),
    ts REAL NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (signal_id, ts)
) WITHOUT ROWID;

CREATE INDEX text_sample_ts ON text_sample (ts);

CREATE TABLE daily (
    day TEXT PRIMARY KEY,
    start_ts REAL NOT NULL,
    end_ts REAL NOT NULL,
    timezone TEXT NOT NULL,
    coverage REAL,
    electric_kwh REAL,
    heat_kwh REAL,
    dhw_electric_kwh REAL,
    dhw_heat_kwh REAL,
    outside_mean_c REAL,
    starts INTEGER,
    defrosts INTEGER,
    defrost_s INTEGER,
    compressor_run_s INTEGER,
    max_compressor_hz REAL,
    grid_import_kwh REAL,
    grid_export_kwh REAL,
    pv_kwh REAL,
    hdd REAL,
    source TEXT NOT NULL,
    computed_at REAL NOT NULL
) WITHOUT ROWID;
