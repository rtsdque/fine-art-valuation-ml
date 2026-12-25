-- Phase 2, step 6a: which sales' results can be trusted?
--
-- Lee has no "unsold" flag: a lot with an estimate but no price is read as bought in. That
-- only works where the source recorded a sale's results in full. Three gaps, found by
-- looking for sales that can't be true:
--
--   failures_recorded   False before 2008, when failures were hardly recorded at all. Also
--                       False for a house in a year when under 3% of 25 or more lots failed
--                       (Christie's in 2008: 8 of 1,375; Farsetti Arte in every year), and for
--                       a sale of 40 or more lots with no failure. A normal rate is 20-30%.
--   results_complete    False for a sale of 8 or more lots where nothing sold. Most are from
--                       the last weeks of the data, before the results were in (Christie's,
--                       14 April 2015: 72 of 72 "unsold").
--   prices_usable       False for a sale whose usual hammer price is under a fifth of its
--                       estimates (3 or more lots). Two Danish sales have prices ten times
--                       too small: every lot is near 0.1, against 0.9 at the house's others.
--
-- The rules look at whole sales and house-years, never at one surprising lot. Some genuine
-- "white glove" sales, where everything sold, are lost with the bad ones.

CREATE TABLE sale_record AS
WITH lot AS (
    SELECT e.sale_id, h.house_group, year(e.event_date) AS sale_year,
           e.outcome = 'bought_in' AS failed,
           p.amount_usd * hp.hammer / hp.price
               / ((lo.amount_usd + coalesce(hi.amount_usd, lo.amount_usd)) / 2) AS to_estimate
    FROM event e
    JOIN house h ON h.source_id = e.source_id AND h.venue_raw = e.venue
    LEFT JOIN hammer_price hp USING (event_id)
    LEFT JOIN amount_value p  ON p.event_id = e.event_id  AND p.amount_type = 'price'
    LEFT JOIN amount_value lo ON lo.event_id = e.event_id AND lo.amount_type = 'estimate_low'
    LEFT JOIN amount_value hi ON hi.event_id = e.event_id AND hi.amount_type = 'estimate_high'
    WHERE e.source_id = 'lee2024_figshare'
),
house_year AS (
    SELECT house_group, sale_year, count(*) AS lots, avg(failed::INTEGER) AS failed_share
    FROM lot GROUP BY ALL
),
per_sale AS (
    SELECT sale_id, any_value(house_group) AS house_group, any_value(sale_year) AS sale_year,
           count(*) AS lots, count(*) FILTER (WHERE failed) AS failed_lots,
           count(to_estimate) AS lots_with_estimate, median(to_estimate) AS median_to_estimate
    FROM lot GROUP BY sale_id
)
SELECT s.*,
       coalesce(s.sale_year >= 2008
           AND NOT (y.lots >= 25 AND y.failed_share < 0.03)
           AND NOT (s.lots >= 40 AND s.failed_lots = 0), FALSE)          AS failures_recorded,
       NOT (s.lots >= 8 AND s.failed_lots = s.lots)                      AS results_complete,
       NOT coalesce(s.lots_with_estimate >= 3 AND s.median_to_estimate < 0.2, FALSE)
                                                                         AS prices_usable,
       failures_recorded AND results_complete                            AS outcomes_usable
FROM per_sale s
JOIN house_year y USING (house_group, sale_year);
ALTER TABLE sale_record ADD PRIMARY KEY (sale_id);

-- A price in the wrong units has no usable hammer price. The recorded price stays in the
-- core tables; everything built on hammer prices skips it.
UPDATE hammer_price SET hammer = NULL, premium_share = NULL, hammer_is_round = NULL,
                        hammer_method = 'unusable'
WHERE sale_id IN (SELECT sale_id FROM sale_record WHERE NOT prices_usable);
