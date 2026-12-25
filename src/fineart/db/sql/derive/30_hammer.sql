-- Phase 2, step 3b: every Lee price on the hammer basis.
--
-- From late 2006 Lee records most prices as the buyer paid them: the hammer price plus
-- the buyer's premium. Estimates, and every earlier price, are hammer prices, so the
-- premium has to come back out before prices can be compared or modelled.
--
-- Houses charge the premium in tiers. Christie's New York from June 2008, for example:
-- 25% of the hammer up to $50,000, 20% of the part up to $1m, 12% above. The price paid
-- is then a known, increasing function of the hammer, and can be turned back exactly.
--
-- How we know a schedule is right: auctioneers take bids in round steps, so a real
-- hammer price is almost always round to two significant figures (95% of Lee's recorded
-- hammer prices: 250,000 or 1,200,000, not 1,082,500). Premium-inclusive prices are
-- round only about 22% of the time. The right schedule turns them back into round
-- numbers; a wrong one does not. The build checks every schedule this way.
--
-- The rules, in order:
--   recorded      Lee recorded the hammer price itself
--   no_premium    the sale's prices are already round (80% or more of 8 or more lots):
--                 a sale that charged no premium, such as a charity sale
--   schedule      the house's schedule for that currency and date (seeds/premium_schedule.csv)
--   house_rate    a house with no schedule: the flat rate that turns most of its prices in
--                 that currency into round numbers, if it does so for at least half of
--                 at least 30 prices
--   default_rate  the flat rate on the '*' row of premium_schedule.csv

-- Round to two significant figures: 250,000, 1,200,000 and 95,000 are; 1,082,500 is not.
CREATE TEMP MACRO is_round(x) AS
    round(x, 2) >= 100
    AND abs(round(x, 2) / pow(10, floor(log10(round(x, 2))) - 1)
            - round(round(x, 2) / pow(10, floor(log10(round(x, 2))) - 1))) < 1e-6;

-- The hammer price from the price paid, for a schedule of up to three tiers:
-- rate r1 up to hammer u1, r2 up to u2, r3 above. A blank limit means no further tier.
CREATE TEMP MACRO hammer_of(price, r1, u1, r2, u2, r3) AS
    CASE
        WHEN u1 IS NULL OR price <= u1 * (1 + r1)
            THEN price / (1 + r1)
        WHEN u2 IS NULL OR price <= u1 * (1 + r1) + (u2 - u1) * (1 + r2)
            THEN u1 + (price - u1 * (1 + r1)) / (1 + r2)
        ELSE u2 + (price - u1 * (1 + r1) - (u2 - u1) * (1 + r2)) / (1 + r3)
    END;

CREATE TABLE premium_schedule AS
SELECT house_group, currency, valid_from::DATE AS valid_from, valid_to::DATE AS valid_to,
       rate_1::DOUBLE AS rate_1, up_to_1::DOUBLE AS up_to_1,
       rate_2::DOUBLE AS rate_2, up_to_2::DOUBLE AS up_to_2,
       rate_3::DOUBLE AS rate_3, evidence, source_url
FROM ref_premium_schedule;
ALTER TABLE premium_schedule ADD PRIMARY KEY (house_group, currency, valid_from);

-- Every Lee price, with its house and sale.
CREATE TEMP TABLE lee_price AS
SELECT m.event_id, e.sale_id, e.event_date, h.house_group, m.currency, m.amount AS price,
       m.price_basis
FROM event_amount m
JOIN event e USING (event_id)
JOIN house h ON h.source_id = e.source_id AND h.venue_raw = e.venue
WHERE e.source_id = 'lee2024_figshare' AND m.amount_type = 'price'
  AND NOT m.is_source_conversion AND m.amount > 0;

-- Sales whose premium-inclusive prices are already round: no premium was charged.
CREATE TEMP TABLE no_premium_sale AS
SELECT sale_id
FROM lee_price
WHERE price_basis = 'premium'
GROUP BY sale_id
HAVING count(*) >= 8 AND avg(is_round(price)::INTEGER) >= 0.8;

CREATE TEMP TABLE premium_price AS
SELECT p.*, s.valid_from AS schedule_from,
       hammer_of(p.price, s.rate_1, s.up_to_1, s.rate_2, s.up_to_2, s.rate_3) AS scheduled_hammer
FROM lee_price p
LEFT JOIN premium_schedule s
       ON s.house_group = p.house_group AND s.currency = p.currency
      AND p.event_date BETWEEN s.valid_from AND s.valid_to
WHERE p.price_basis = 'premium' AND p.sale_id NOT IN (SELECT sale_id FROM no_premium_sale);

-- For each house and currency without a schedule: how many of its prices each flat rate,
-- from 0% to 35% in steps of half a point, turns into round numbers. The best rate is
-- used if it makes at least half of at least 30 prices round.
CREATE TABLE premium_rate_fit AS
WITH scored AS (
    SELECT p.house_group, p.currency, t.r / 1000 AS rate, count(*) AS lots,
           avg(is_round(p.price / (1 + t.r / 1000))::INTEGER) AS round_share
    FROM premium_price p
    CROSS JOIN range(0, 351, 5) t(r)
    WHERE p.scheduled_hammer IS NULL
    GROUP BY ALL
)
SELECT house_group, currency, lots, rate, round_share,
       lots >= 30 AND round_share >= 0.5 AS accepted
FROM scored
QUALIFY row_number() OVER (PARTITION BY house_group, currency
                           ORDER BY round_share DESC, abs(rate - 0.25)) = 1;
ALTER TABLE premium_rate_fit ADD PRIMARY KEY (house_group, currency);

CREATE TABLE hammer_price AS
WITH default_rate AS (
    SELECT rate_1 AS rate FROM premium_schedule WHERE house_group = '*'
),
priced AS (
    SELECT p.event_id, p.sale_id, p.house_group, p.currency, p.price, p.price_basis,
        CASE
            WHEN p.price_basis = 'hammer'           THEN 'recorded'
            WHEN n.sale_id IS NOT NULL              THEN 'no_premium'
            WHEN q.scheduled_hammer IS NOT NULL     THEN 'schedule'
            WHEN f.accepted                         THEN 'house_rate'
            ELSE 'default_rate'
        END AS hammer_method,
        CASE
            WHEN p.price_basis = 'hammer' OR n.sale_id IS NOT NULL THEN p.price
            WHEN q.scheduled_hammer IS NOT NULL     THEN q.scheduled_hammer
            WHEN f.accepted                         THEN p.price / (1 + f.rate)
            ELSE p.price / (1 + d.rate)
        END AS hammer,
        q.schedule_from,
        CASE WHEN q.scheduled_hammer IS NULL AND p.price_basis = 'premium'
                  AND n.sale_id IS NULL
             THEN CASE WHEN f.accepted THEN f.rate ELSE d.rate END
        END AS flat_rate
    FROM lee_price p
    CROSS JOIN default_rate d
    LEFT JOIN no_premium_sale n ON n.sale_id = p.sale_id AND p.price_basis = 'premium'
    LEFT JOIN premium_price q USING (event_id)
    LEFT JOIN premium_rate_fit f ON f.house_group = p.house_group AND f.currency = p.currency
)
SELECT event_id, sale_id, house_group, currency, price, price_basis,
       round(hammer, 2)                  AS hammer,
       price / round(hammer, 2) - 1      AS premium_share,
       hammer_method, schedule_from, flat_rate,
       is_round(hammer)                  AS hammer_is_round
FROM priced;
ALTER TABLE hammer_price ADD PRIMARY KEY (event_id);
