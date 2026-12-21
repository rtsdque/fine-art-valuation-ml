-- Core schema for the fine-art database (DuckDB).
-- Design notes: docs/03_database_design.md
--
-- Principles
--   * Source-agnostic: an auction lot and a dealer's stock record share one EVENT table.
--   * Artwork vs event: one ARTWORK can have many EVENTS (sales, buy-ins, stock entries).
--   * Lineage: every event keeps source_id + source_row, the line in the raw file it came from.
--   * Raw beside clean: each cleaned field keeps its *_raw original, so a cleaning rule
--     can always be checked or redone.
--   * Controlled vocabularies are enforced with CHECK constraints, so a typo can't
--     create a new category silently.

CREATE TABLE source (
    source_id     TEXT PRIMARY KEY,               -- key in fineart.ingest.sources
    title         TEXT NOT NULL,
    licence       TEXT NOT NULL,
    citation      TEXT NOT NULL,
    landing_page  TEXT NOT NULL,
    wing          TEXT NOT NULL CHECK (wing IN ('contemporary', 'historical')),
    channel       TEXT NOT NULL CHECK (channel IN ('auction', 'dealer'))
);

CREATE TABLE artist (
    artist_id               TEXT PRIMARY KEY,     -- 'ulan:<id>' when known, else '<source>:<name>'
    display_name            TEXT NOT NULL,
    ulan_id                 BIGINT,               -- Getty Union List of Artist Names
    nationality             TEXT,
    birth_year              INTEGER,
    is_group_or_anonymous   BOOLEAN NOT NULL,     -- '[ANONYMOUS]', '[FRENCH]', '[ITALIAN - 17TH C.]'
    is_unidentified         BOOLEAN NOT NULL      -- the Getty could not identify the person
);

-- Every spelling of an artist's name as written in a source ('Corot', 'J.B.C. Corot').
CREATE TABLE artist_alias (
    artist_id        TEXT NOT NULL REFERENCES artist (artist_id),
    source_id        TEXT NOT NULL REFERENCES source (source_id),
    name_as_written  TEXT NOT NULL,
    n_events         INTEGER NOT NULL,
    PRIMARY KEY (artist_id, source_id, name_as_written)
);

-- One auction (a sale session). Dealer records have no sale.
CREATE TABLE sale (
    sale_id       TEXT PRIMARY KEY,
    source_id     TEXT NOT NULL REFERENCES source (source_id),
    house         TEXT,
    sale_name     TEXT,
    sale_date     DATE,
    location_raw  TEXT
);

CREATE TABLE artwork (
    artwork_id            TEXT PRIMARY KEY,
    source_id             TEXT NOT NULL REFERENCES source (source_id),
    artist_id             TEXT NOT NULL REFERENCES artist (artist_id),  -- as first recorded
    title                 TEXT,
    year_created          INTEGER,
    object_category       TEXT NOT NULL CHECK (object_category IN (
                              'painting', 'work_on_paper', 'drawing', 'print', 'photograph',
                              'sculpture', 'decorative_art', 'other', 'unknown')),
    object_type_raw       TEXT,
    medium_raw            TEXT,
    subject_raw           TEXT,
    dimensions_raw        TEXT,
    height_cm             DOUBLE,
    width_cm              DOUBLE,
    depth_cm              DOUBLE,
    present_location_raw  TEXT
);

CREATE TABLE event (
    event_id          TEXT PRIMARY KEY,
    source_id         TEXT NOT NULL REFERENCES source (source_id),
    source_row        INTEGER NOT NULL,           -- 1 = first data row of the raw file
    channel           TEXT NOT NULL CHECK (channel IN ('auction', 'dealer')),
    venue             TEXT,                       -- auction house or dealer
    sale_id           TEXT REFERENCES sale (sale_id),
    lot_number        TEXT,
    artwork_id        TEXT NOT NULL REFERENCES artwork (artwork_id),
    artist_id         TEXT NOT NULL REFERENCES artist (artist_id),  -- as catalogued here
    attribution_raw   TEXT,                       -- 'attributed to', 'copy after', 'school' ...
    event_date        DATE,                       -- auction date, or dealer's sale date
    event_year        INTEGER,
    date_precision    TEXT CHECK (date_precision IN ('day', 'month', 'year')),
    acquired_date     DATE,                       -- dealer: date the work entered stock
    acquired_year     INTEGER,
    outcome           TEXT NOT NULL CHECK (outcome IN (
                          'sold', 'bought_in', 'unsold_in_stock', 'returned', 'exchanged',
                          'cancelled', 'given', 'written_off', 'lost')),
    outcome_raw       TEXT,
    outcome_inferred  BOOLEAN NOT NULL,           -- true when deduced, not recorded
    seller_raw        TEXT,
    buyer_raw         TEXT,
    provenance_raw    TEXT,
    guarantee_type    TEXT                        -- no open source records guarantees;
                                                  -- the column is ready for house data
);

-- Money attached to an event: prices, estimates, a dealer's purchase cost.
-- Long format: one row per amount, always in its original currency.
-- Currency conversion and inflation adjustment happen in Phase 2.
CREATE TABLE event_amount (
    event_id              TEXT NOT NULL REFERENCES event (event_id),
    amount_type           TEXT NOT NULL CHECK (amount_type IN (
                              'price', 'estimate_low', 'estimate_high', 'purchase_cost')),
    is_source_conversion  BOOLEAN NOT NULL,       -- true: the source's own conversion (e.g. to USD)
    amount                DOUBLE,                 -- NULL when the raw text is not a plain number
    amount_raw            TEXT NOT NULL,
    currency              TEXT,                   -- ISO-style code; NULL when unknown
    currency_raw          TEXT,
    price_basis           TEXT CHECK (price_basis IN ('hammer', 'premium', 'dealer_price')),
    PRIMARY KEY (event_id, amount_type, is_source_conversion)
);
