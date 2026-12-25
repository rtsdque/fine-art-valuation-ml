-- Phase 2, step 6b: the tables the models train on, one row per example.
--
--   model_a_fair_value     sold Lee paintings              target: log_hammer
--   model_b_sell_through   Lee paintings offered from 2008 target: sold
--   model_c_index          painting sales, 1870-2015       target: log_price
--
-- (Model C's repeat-sales index uses repeat_sale, which is already one row per resale.)
-- Every column's meaning, and whether a model may use it, is in seeds/model_column.csv. The
-- build stops if a column is missing from that list.
--
-- The split is by time, because that's how the models would be used: learn from the past,
-- value the future. A random split would let a model study a 2014 sale to "predict" 2013.
--   train        up to 2012
--   validation   2013          for choosing between models
--   test         2014-2015     looked at once, at the end

CREATE TEMP MACRO split_of(d) AS
    CASE WHEN d < DATE '2013-01-01' THEN 'train'
         WHEN d < DATE '2014-01-01' THEN 'validation'
         ELSE 'test' END;

CREATE TEMP TABLE painting_lot AS
WITH lot AS (
    SELECT v.*, r.nationality AS artist_nationality, r.birth_year, a.medium_raw,
           s.* EXCLUDE (event_id, artist_id, object_category),
           q.outcomes_usable,
           lower(l.sale_name) AS sale_words,
           trim(regexp_replace(fold(unescape(v.title)), '[^a-z0-9]+', ' ', 'g')) AS title_key,
           mode(coalesce(v.estimate_currency, v.price_currency))
               OVER (PARTITION BY v.sale_id) AS sale_currency
    FROM v_event_value v
    JOIN artist_snapshot s USING (event_id)
    JOIN artist r ON r.artist_id = v.artist_id
    JOIN artwork a ON a.artwork_id = v.artwork_id
    JOIN sale l ON l.sale_id = v.sale_id
    JOIN sale_record q ON q.sale_id = v.sale_id
    WHERE v.object_category = 'painting' AND v.attribution = 'full'
),
-- The market as a whole, in the year ending 30 days before each sale: are paintings selling
-- above or below what their artists' records suggest, and how many fail?
market AS (
    SELECT event_id,
           median(ln(hammer_price_usd_2025 / median_hammer_5y)) OVER last_year AS market_level_1y,
           count(*) FILTER (outcomes_usable) OVER last_year AS market_offered,
           count(*) FILTER (outcomes_usable AND outcome = 'bought_in') OVER last_year
               AS market_failed
    FROM lot
    WINDOW last_year AS (ORDER BY event_date RANGE BETWEEN INTERVAL 1 YEAR PRECEDING
                                                       AND INTERVAL 30 DAYS PRECEDING)
),
-- What had happened to this same painting before, as known 30 days before the sale.
history AS (
    SELECT k.event_id, count(*) AS times_offered_before,
           max(p.event_date)                                   AS last_offered,
           arg_max(p.outcome = 'bought_in', p.event_date)      AS last_offer_failed,
           arg_max(p.hammer_price_usd_2025, p.event_date)      AS last_hammer_usd_2025
    FROM artwork_link k
    JOIN lot x USING (event_id)
    JOIN artwork_link pk ON pk.object_id = k.object_id
    JOIN v_event_value p ON p.event_id = pk.event_id
                        AND p.event_date <= x.event_date - INTERVAL 30 DAYS
    GROUP BY ALL
)
SELECT
    -- identity
    lot.event_id, lot.artist_id, lot.artist_name, lot.title, lot.object_id, lot.sale_id,
    lot.event_date, lot.event_year, split_of(lot.event_date) AS split,
    -- the work itself
    lot.height_cm, lot.width_cm, lot.area_cm2, lot.orientation, lot.shape,
    lot.medium_raw                                            AS medium_code,
    says_several(lot.title_key)                               AS is_several_works,
    regexp_matches(lot.title_key, '\b(untitled|ohne titel|sans titre|senza titolo|sin titulo)\b')
                                                              AS is_untitled,
    lot.year_created,
    lot.event_year - lot.year_created                         AS work_age,
    CASE WHEN lot.year_created - lot.birth_year >= 12
         THEN lot.year_created - lot.birth_year END           AS artist_age_when_made,
    -- the artist's track record (artist_snapshot)
    lot.artist_nationality, lot.artist_age, lot.years_since_first_lot, lot.prior_lots,
    lot.prior_lots_same_kind, lot.days_since_last_lot, lot.prices_5y, lot.median_hammer_5y,
    lot.max_hammer_5y, lot.median_hammer_per_cm2_5y, lot.offered_5y, lot.bought_in_share_5y,
    -- this painting's own history
    coalesce(h.times_offered_before, 0)                       AS times_offered_before,
    date_diff('day', h.last_offered, lot.event_date) / 365.25 AS years_since_last_offered,
    h.last_offer_failed, h.last_hammer_usd_2025,
    -- the market
    m.market_level_1y,
    CASE WHEN m.market_offered >= 100 THEN m.market_failed / m.market_offered END
                                                              AS market_bought_in_share_1y,
    -- the sale it was placed in
    lot.house_group, lot.house_tier, lot.sale_currency,
    CASE WHEN regexp_matches(lot.sale_words, 'evening|\bsoir\b|abendauktion') THEN 'evening'
         WHEN regexp_matches(lot.sale_words, '\b(day|morning|afternoon|pm)\b') THEN 'day'
         WHEN regexp_matches(lot.sale_words, '\bpart (i|1|one)\b')             THEN 'part_one'
         WHEN regexp_matches(lot.sale_words, '\bpart (ii|2|two)\b')            THEN 'part_two'
         WHEN lot.sale_words LIKE '%online%'                                   THEN 'online'
         ELSE 'other' END                                     AS sale_type,
    month(lot.event_date)                                     AS sale_month,
    -- the house's own estimate
    lot.estimate_low_usd_2025, lot.estimate_high_usd_2025,
    sqrt(lot.estimate_low_usd_2025
         * coalesce(lot.estimate_high_usd_2025, lot.estimate_low_usd_2025)) AS estimate_mid_usd_2025,
    ln(estimate_mid_usd_2025 / lot.median_hammer_5y)          AS estimate_vs_artist,
    -- outcomes
    lot.outcome, lot.outcomes_usable, lot.hammer_method, lot.hammer_price_usd_2025
FROM lot
JOIN market m USING (event_id)
LEFT JOIN history h USING (event_id);

CREATE TABLE model_a_fair_value AS
SELECT * EXCLUDE (outcome, outcomes_usable), ln(hammer_price_usd_2025) AS log_hammer
FROM painting_lot
WHERE outcome = 'sold' AND hammer_price_usd_2025 > 0;
ALTER TABLE model_a_fair_value ADD PRIMARY KEY (event_id);

-- An unsold lot is only in the data because it had an estimate, so a lot without one is
-- always "sold". That's how the data was collected, not how the market works: leave them out.
CREATE TABLE model_b_sell_through AS
SELECT * EXCLUDE (outcome, outcomes_usable, hammer_method, hammer_price_usd_2025),
       outcome = 'sold' AS sold
FROM painting_lot
WHERE outcomes_usable AND estimate_low_usd_2025 > 0;
ALTER TABLE model_b_sell_through ADD PRIMARY KEY (event_id);

-- The dealers' books enter some sales twice: one object, one year, usually the same price and
-- buyer. Counting both would give those sales double weight, so one row is kept.
CREATE TABLE model_c_index AS
SELECT event_id, source_id, channel, event_year, event_date, date_precision,
       artist_id, artist_name, title, object_id,
       height_cm, width_cm, area_cm2, support, house_tier,
       ln(CASE WHEN channel = 'auction' THEN hammer_price_usd_2025 ELSE price_usd_2025 END)
           AS log_price
FROM v_event_value
WHERE scope = 'core' AND outcome = 'sold' AND event_year IS NOT NULL
  AND coalesce(attribution, 'full') = 'full'
  AND CASE WHEN channel = 'auction' THEN hammer_price_usd_2025 ELSE price_usd_2025 END > 0
QUALIFY channel = 'auction'
     OR row_number() OVER (PARTITION BY source_id, object_id, event_year
                           ORDER BY source_row) = 1;
ALTER TABLE model_c_index ADD PRIMARY KEY (event_id);
