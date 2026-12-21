-- Turn the shared staging table into the core schema.
-- Before this runs, build.py has checked that every raw value has a mapping,
-- so the inner joins below cannot silently drop rows. The row-count check
-- afterwards confirms it.

CREATE TEMP TABLE stg_rows AS
SELECT
    s.*,
    -- A few Getty PI record numbers appear more than once. Number the duplicates so every id is unique.
    CASE WHEN count(*) OVER (PARTITION BY s.event_key) > 1
         THEN s.event_key || '#' || row_number() OVER (PARTITION BY s.event_key ORDER BY s.source_row)
         ELSE s.event_key
    END                                              AS event_id,
    -- The painting line: a dealer "painting" whose medium says paper is a work on paper.
    CASE WHEN c.object_category = 'painting'
              AND regexp_matches(coalesce(fold(s.medium_raw), ''), '(^|[^a-z])(papier|paper)([^a-z]|$)')
         THEN 'work_on_paper'
         ELSE c.object_category
    END                                              AS object_category,
    o.outcome,
    CAST(o.inferred AS BOOLEAN)                      AS outcome_inferred
FROM stg s
JOIN ref_object_category_map c ON c.source_id = s.source_id AND c.raw_key = s.object_type_key
JOIN ref_outcome_map o         ON o.source_id = s.source_id AND o.raw_key = s.outcome_key;

-- Artists: one row per artist key. The display name is the most frequent spelling.
INSERT INTO artist BY NAME
SELECT
    artist_id,
    display_name,
    ulan_id,
    nationality,
    birth_year,
    starts_with(display_name, '[')                   AS is_group_or_anonymous,
    contains(upper(display_name), '[UNIDENTIFIED]')  AS is_unidentified
FROM (
    SELECT
        artist_key            AS artist_id,
        mode(artist_name)     AS display_name,
        max(ulan_id)          AS ulan_id,
        mode(nationality)     AS nationality,
        mode(birth_year)      AS birth_year
    FROM stg_rows
    GROUP BY artist_key
);

INSERT INTO artist_alias BY NAME
SELECT artist_key AS artist_id, source_id, name_as_written, count(*) AS n_events
FROM stg_rows
WHERE name_as_written IS NOT NULL
GROUP BY ALL;

INSERT INTO sale BY NAME
SELECT
    sale_key                  AS sale_id,
    any_value(source_id)      AS source_id,
    mode(venue)               AS house,
    mode(sale_name)           AS sale_name,
    min(sale_date)            AS sale_date,
    mode(sale_location_raw)   AS location_raw
FROM stg_rows
WHERE sale_key IS NOT NULL
GROUP BY sale_key;

-- Artworks: attributes come from the work's first record in its source.
INSERT INTO artwork BY NAME
SELECT
    artwork_key AS artwork_id, source_id, artist_key AS artist_id, title, year_created,
    object_category, object_type_raw, medium_raw, subject_raw, dimensions_raw,
    height_cm, width_cm, depth_cm, present_location_raw
FROM stg_rows
QUALIFY row_number() OVER (PARTITION BY artwork_key ORDER BY source_row) = 1;

INSERT INTO event BY NAME
SELECT
    event_id, source_id, source_row, channel, venue, sale_key AS sale_id, lot_number,
    artwork_key AS artwork_id, artist_key AS artist_id, attribution_raw,
    event_date, event_year, date_precision, acquired_date, acquired_year,
    outcome, outcome_raw, outcome_inferred, seller_raw, buyer_raw, provenance_raw
FROM stg_rows;

-- Money, one row per amount. Original currency first; the source's own USD figure
-- (Lee data only) is kept as a separate row marked is_source_conversion.
CREATE TEMP TABLE amounts AS
SELECT event_id, 'price' AS amount_type, false AS is_source_conversion,
       price_raw AS amount_raw, price_currency_raw AS currency_raw,
       NULL AS currency_direct, price_basis
FROM stg_rows WHERE price_raw IS NOT NULL
UNION ALL BY NAME
SELECT event_id, 'price' AS amount_type, true AS is_source_conversion,
       price_usd_raw AS amount_raw, 'USD' AS currency_raw,
       'USD' AS currency_direct, price_basis
FROM stg_rows WHERE price_usd_raw IS NOT NULL
UNION ALL BY NAME
SELECT event_id, 'estimate_low' AS amount_type, false AS is_source_conversion,
       est_low_raw AS amount_raw, est_currency_raw AS currency_raw,
       est_currency AS currency_direct, NULL AS price_basis
FROM stg_rows WHERE est_low_raw IS NOT NULL
UNION ALL BY NAME
SELECT event_id, 'estimate_high' AS amount_type, false AS is_source_conversion,
       est_high_raw AS amount_raw, est_currency_raw AS currency_raw,
       est_currency AS currency_direct, NULL AS price_basis
FROM stg_rows WHERE est_high_raw IS NOT NULL
UNION ALL BY NAME
SELECT event_id, 'purchase_cost' AS amount_type, false AS is_source_conversion,
       cost_raw AS amount_raw, cost_currency_raw AS currency_raw,
       NULL AS currency_direct, 'dealer_price' AS price_basis
FROM stg_rows WHERE cost_raw IS NOT NULL;

INSERT INTO event_amount BY NAME
SELECT
    a.event_id,
    a.amount_type,
    a.is_source_conversion,
    to_num(a.amount_raw)                             AS amount,
    a.amount_raw,
    CASE
        WHEN a.amount_type IN ('estimate_low', 'estimate_high') THEN a.currency_direct
        WHEN a.currency_direct IS NOT NULL THEN a.currency_direct
        WHEN regexp_full_match(trim(a.currency_raw), '[A-Z]{3}') THEN trim(a.currency_raw)
        ELSE cm.currency
    END                                              AS currency,
    a.currency_raw,
    a.price_basis
FROM amounts a
LEFT JOIN ref_currency_map cm ON cm.raw_key = fold(a.currency_raw);

-- Views for analysis. v_event describes each event; v_event_money adds its amounts
-- as columns (one row per event).
CREATE VIEW v_event AS
SELECT
    e.*,
    src.wing,
    a.title,
    a.object_category,
    cs.scope,
    a.year_created,
    a.height_cm,
    a.width_cm,
    ar.display_name           AS artist_name,
    ar.ulan_id,
    ar.is_group_or_anonymous
FROM event e
JOIN source src            ON src.source_id = e.source_id
JOIN artwork a             ON a.artwork_id = e.artwork_id
JOIN artist ar             ON ar.artist_id = e.artist_id
JOIN ref_category_scope cs ON cs.object_category = a.object_category;

CREATE VIEW v_event_money AS
WITH m AS (
    SELECT
        event_id,
        max(amount)         FILTER (WHERE amount_type = 'price' AND NOT is_source_conversion) AS price,
        any_value(currency) FILTER (WHERE amount_type = 'price' AND NOT is_source_conversion) AS price_currency,
        any_value(price_basis) FILTER (WHERE amount_type = 'price' AND NOT is_source_conversion) AS price_basis,
        max(amount)         FILTER (WHERE amount_type = 'price' AND is_source_conversion)     AS price_usd_source,
        max(amount)         FILTER (WHERE amount_type = 'estimate_low')                       AS estimate_low,
        max(amount)         FILTER (WHERE amount_type = 'estimate_high')                      AS estimate_high,
        any_value(currency) FILTER (WHERE amount_type = 'estimate_low')                       AS estimate_currency,
        max(amount)         FILTER (WHERE amount_type = 'purchase_cost')                      AS purchase_cost,
        any_value(currency) FILTER (WHERE amount_type = 'purchase_cost')                      AS purchase_currency
    FROM event_amount
    GROUP BY event_id
)
SELECT v.*, m.* EXCLUDE (event_id)
FROM v_event v
LEFT JOIN m USING (event_id);
