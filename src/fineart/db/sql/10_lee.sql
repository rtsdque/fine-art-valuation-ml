-- Lee et al. (2024), transactions.csv: one row per auction lot.

-- The dataset ships no codebook for est_currency, so infer one. Take lots that have both
-- a price and an estimate: each code should go with exactly one sale currency.
-- `agreement` is the share of lots that agree; the build fails if it drops below 99%.
CREATE TABLE ref_lee_est_currency AS
WITH pairs AS (
    SELECT
        trim(r.est_currency) AS code,
        -- Sale currencies are ISO codes, except a few that need currency_map.csv (e.g. '4').
        CASE WHEN regexp_full_match(trim(r.currency), '[A-Z]{3}') THEN trim(r.currency)
             ELSE cm.currency
        END AS currency,
        count(*) AS n
    FROM raw_lee r
    LEFT JOIN ref_currency_map cm ON cm.raw_key = fold(r.currency)
    WHERE to_num(r.bidding_currency) > 0
      AND to_num(r.estimate_min) > 0
      AND clean(r.currency) IS NOT NULL
    GROUP BY ALL
)
SELECT
    code,
    arg_max(currency, n)              AS currency,
    sum(n)::INTEGER                   AS n_lots,
    round(max(n) / sum(n), 4)         AS agreement
FROM pairs
GROUP BY code
ORDER BY TRY_CAST(code AS INTEGER);

INSERT INTO stg BY NAME
WITH r AS (
    SELECT
        *,
        rowid + 1                                                AS source_row,
        try_strptime(trim("event date"), '%B %d, %Y')::DATE      AS parsed_date,
        to_num(price_usd) IS NOT NULL                            AS has_price
    FROM raw_lee
)
SELECT
    'lee2024_figshare'                               AS source_id,
    r.source_row,
    'lee:' || trim(r.case_id)                        AS event_key,
    -- One artwork per lot for now. Phase 2 links repeat sales of the same work.
    'lee:' || trim(r.case_id)                        AS artwork_key,
    'lee:' || fold(r.artist_name)                    AS artist_key,
    clean(r.artist_name)                             AS artist_name,
    clean(r.artist_name)                             AS name_as_written,
    clean(r.nationality)                             AS nationality,
    to_int(r."Year of Birth")                        AS birth_year,
    'auction'                                        AS channel,
    clean(r.auction_house)                           AS venue,
    -- Despite its name, `sales_id` identifies the *artist* (one per artist, 1:1), so it
    -- can't identify a sale. A sale is house + sale name + date. The hash makes a
    -- short ID that is the same on every rebuild.
    'lee:sale:' || left(md5(concat_ws('|',
        coalesce(fold(r.auction_house), ''),
        coalesce(fold(r."event name"), ''),
        coalesce(trim(r."event date"), ''))), 16)   AS sale_key,
    clean(r."event name")                            AS sale_name,
    r.parsed_date                                    AS sale_date,
    clean(r.country)                                 AS sale_location_raw,
    clean(r.lot)                                     AS lot_number,
    clean(r.lot_title)                               AS title,
    to_int(r.year_of_artwork)                        AS year_created,
    clean(r.genre)                                   AS object_type_raw,
    coalesce(fold(r.genre), '(missing)')             AS object_type_key,
    clean(r.materials)                               AS medium_raw,  -- numeric code, no codebook
    CASE WHEN clean(r.height) IS NOT NULL OR clean(r.width) IS NOT NULL
         THEN concat_ws(' x ', clean(r.height), clean(r.width), clean(r.depth)) || ' in'
    END                                              AS dimensions_raw,
    to_num(r.height) * 2.54                          AS height_cm,
    to_num(r.width) * 2.54                           AS width_cm,
    to_num(r.depth) * 2.54                           AS depth_cm,
    coalesce(r.parsed_date, ymd(to_int(r.event_year), 1, 1)) AS event_date,
    to_int(r.event_year)                             AS event_year,
    CASE WHEN r.parsed_date IS NOT NULL THEN 'day'
         WHEN ymd(to_int(r.event_year), 1, 1) IS NOT NULL THEN 'year'
    END                                              AS date_precision,
    clean(r.price_usd)                               AS outcome_raw,
    CASE WHEN r.has_price THEN 'price recorded' ELSE 'price missing' END AS outcome_key,
    clean(r.provenance)                              AS provenance_raw,
    CASE WHEN r.has_price THEN clean(r.bidding_currency) END AS price_raw,
    CASE WHEN r.has_price THEN clean(r.currency) END AS price_currency_raw,
    CASE WHEN r.has_price THEN lower(clean(r.Ham_Prem)) END AS price_basis,
    CASE WHEN r.has_price THEN clean(r.price_usd) END AS price_usd_raw,
    clean(r.estimate_min)                            AS est_low_raw,
    clean(r.estimate_max)                            AS est_high_raw,
    clean(r.est_currency)                            AS est_currency_raw,
    m.currency                                       AS est_currency
FROM r
LEFT JOIN ref_lee_est_currency m ON m.code = trim(r.est_currency);
