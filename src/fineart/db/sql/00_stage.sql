-- Helper macros and the shared staging table. Everything here is TEMP:
-- it exists only while the build runs and never reaches the finished database.

-- 'Gérôme ' -> 'gerome': the key used to match raw values against the mapping tables.
CREATE TEMP MACRO fold(s) AS lower(trim(strip_accents(s)));

-- Empty or whitespace-only text -> NULL.
CREATE TEMP MACRO clean(s) AS nullif(trim(s), '');

CREATE TEMP MACRO to_int(s) AS TRY_CAST(trim(s) AS BIGINT);

-- '1,234.5' -> 1234.5. Anything that is not a plain number ('1200?', '580 [rayé]', '.')
-- -> NULL. The raw text is always kept beside it.
CREATE TEMP MACRO to_num(s) AS CASE
    WHEN regexp_full_match(replace(trim(s), ',', ''), '[0-9]+(\.[0-9]*)?|\.[0-9]+')
    THEN CAST(replace(trim(s), ',', '') AS DOUBLE)
END;

-- Ledger dates come as separate year / month / day numbers, where 0 means "not recorded".
-- A date is kept to the precision that is actually known; date_precision says which.
CREATE TEMP MACRO ymd(y, m, d) AS CASE
    WHEN y BETWEEN 1500 AND 2030
    THEN try_strptime(printf('%04d-%02d-%02d', y, m, d), '%Y-%m-%d')::DATE
END;
CREATE TEMP MACRO best_date(y, m, d) AS coalesce(ymd(y, m, d), ymd(y, m, 1), ymd(y, 1, 1));
CREATE TEMP MACRO precision_of(y, m, d) AS CASE
    WHEN ymd(y, m, d) IS NOT NULL THEN 'day'
    WHEN ymd(y, m, 1) IS NOT NULL THEN 'month'
    WHEN ymd(y, 1, 1) IS NOT NULL THEN 'year'
END;

-- One row per raw record, in a layout shared by every source.
CREATE TEMP TABLE stg (
    source_id             TEXT,
    source_row            INTEGER,
    event_key             TEXT,
    artwork_key           TEXT,
    artist_key            TEXT,
    artist_name           TEXT,
    name_as_written       TEXT,
    ulan_id               BIGINT,
    nationality           TEXT,
    birth_year            INTEGER,
    attribution_raw       TEXT,
    channel               TEXT,
    venue                 TEXT,
    sale_key              TEXT,
    sale_name             TEXT,
    sale_date             DATE,
    sale_location_raw     TEXT,
    lot_number            TEXT,
    title                 TEXT,
    year_created          INTEGER,
    object_type_raw       TEXT,
    object_type_key       TEXT,
    medium_raw            TEXT,
    subject_raw           TEXT,
    dimensions_raw        TEXT,
    height_cm             DOUBLE,
    width_cm              DOUBLE,
    depth_cm              DOUBLE,
    present_location_raw  TEXT,
    event_date            DATE,
    event_year            INTEGER,
    date_precision        TEXT,
    acquired_date         DATE,
    acquired_year         INTEGER,
    outcome_raw           TEXT,
    outcome_key           TEXT,
    seller_raw            TEXT,
    buyer_raw             TEXT,
    provenance_raw        TEXT,
    price_raw             TEXT,
    price_currency_raw    TEXT,
    price_basis           TEXT,
    price_usd_raw         TEXT,
    est_low_raw           TEXT,
    est_high_raw          TEXT,
    est_currency_raw      TEXT,
    est_currency          TEXT,
    cost_raw              TEXT,
    cost_currency_raw     TEXT
);
