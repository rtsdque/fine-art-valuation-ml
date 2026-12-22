-- Phase 2, step 5: each artist's track record as it stood before each Lee lot.
--
-- The rule: a feature may only use what was known at the time. The clock stops 30 days
-- before the sale (as_of_date), not the day before. The big houses hold their sales in the
-- same week, after the catalogues are printed: for a third of paintings the artist's last
-- one sold within 7 days. A valuation made for the catalogue can't know those results.
--
-- The rule is built into the window frames below. Each one ends 30 days before the lot's own
-- date, so the lot itself, the rest of its sale and everything later are never in the frame.
-- The build recounts a sample of lots a second way and stops if any number differs.
--
-- "Same kind" means the same object_category: prints say little about a painting's price.
-- Prices are hammer prices in 2025 dollars.

CREATE TABLE artist_snapshot AS
WITH lot AS (
    SELECT e.event_id, e.artist_id, a.object_category, e.event_date, e.outcome,
           e.event_year - r.birth_year AS artist_age,
           CASE WHEN e.outcome = 'sold' AND m.amount_usd_2025 * h.hammer > 0
                THEN m.amount_usd_2025 * h.hammer / h.price END AS hammer,
           nullif(p.area_cm2, 0) AS area_cm2,
           -- Lee only records failed lots properly from 2008 (docs/02, section 3.2). Counting
           -- earlier years would make every artist look as if they never failed.
           e.event_date >= DATE '2008-01-01' AS failures_recorded
    FROM event e
    JOIN artwork a USING (artwork_id)
    JOIN artwork_physical p USING (artwork_id)
    JOIN artist r ON r.artist_id = e.artist_id
    LEFT JOIN hammer_price h USING (event_id)
    LEFT JOIN amount_value m ON m.event_id = e.event_id AND m.amount_type = 'price'
    WHERE e.source_id = 'lee2024_figshare' AND e.date_precision = 'day'
),
counted AS (
    SELECT event_id, artist_id, object_category, event_date,
           (event_date - INTERVAL 30 DAYS)::DATE AS as_of_date,
           artist_age,
           -- The artist's whole auction career so far, in every medium.
           min(event_date) OVER career           AS first_lot_date,
           count(*) OVER career                  AS prior_lots,
           -- The same kind of work.
           count(*) OVER kind                    AS prior_lots_same_kind,
           max(event_date) OVER kind             AS last_lot_date,
           -- The same kind of work in the last five years.
           count(hammer) OVER recent             AS prices_5y,
           median(hammer) OVER recent            AS median_hammer_5y,
           max(hammer) OVER recent               AS max_hammer_5y,
           median(hammer / area_cm2) OVER recent AS median_hammer_per_cm2_5y,
           count(*) FILTER (failures_recorded) OVER recent AS offered_5y,
           count(*) FILTER (failures_recorded AND outcome = 'bought_in') OVER recent
                                                 AS bought_in_5y
    FROM lot
    WINDOW career AS (PARTITION BY artist_id ORDER BY event_date
                      RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 30 DAYS PRECEDING),
           kind AS (PARTITION BY artist_id, object_category ORDER BY event_date
                    RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 30 DAYS PRECEDING),
           recent AS (PARTITION BY artist_id, object_category ORDER BY event_date
                      RANGE BETWEEN INTERVAL 5 YEARS PRECEDING AND INTERVAL 30 DAYS PRECEDING)
)
SELECT event_id, artist_id, object_category, as_of_date, artist_age,
       date_diff('day', first_lot_date, event_date) / 365.25 AS years_since_first_lot,
       prior_lots, prior_lots_same_kind,
       date_diff('day', last_lot_date, event_date)           AS days_since_last_lot,
       prices_5y, median_hammer_5y, max_hammer_5y, median_hammer_per_cm2_5y,
       offered_5y,
       bought_in_5y / nullif(offered_5y, 0)                  AS bought_in_share_5y
FROM counted;
ALTER TABLE artist_snapshot ADD PRIMARY KEY (event_id);
