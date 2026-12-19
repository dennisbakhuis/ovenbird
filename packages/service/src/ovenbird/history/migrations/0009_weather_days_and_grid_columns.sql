CREATE TABLE weather_day (
    day TEXT PRIMARY KEY,
    mean_c REAL NOT NULL,
    source TEXT NOT NULL,
    fetched_at REAL NOT NULL
) WITHOUT ROWID;

ALTER TABLE daily ADD COLUMN hp_pv_kwh REAL;
ALTER TABLE daily ADD COLUMN grid_estimated INTEGER;
ALTER TABLE daily ADD COLUMN grid_signature TEXT;
