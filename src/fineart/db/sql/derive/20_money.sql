-- Phase 2, step 3a: every amount in US dollars, and in constant 2025 US dollars.
--
-- Inputs:
--   raw_jst        JST Macrohistory Database R6: consumer prices, exchange rates and
--                  interest rates for 18 countries, 1870-2020 (one row per country-year)
--   raw_fred_cpi   US CPI-U, monthly, 1913-2025 (BLS, via FRED)
--   seeds          currency_units.csv (what one unit of each currency was in JST's units,
--                  year by year) and currency_default.csv (the one blank-currency rule)
--
-- The rules, in order of preference, for turning an amount into US dollars:
--   source        the dataset's own dollar conversion (every Lee price)
--   usd           the amount was already in dollars
--   sale_implied  a Lee estimate: the rate implied by sold lots in the same sale and
--                 currency (all lots in one sale were converted at the same rate)
--   jst_midyear   JST's exchange rate for the year. JST gives year-end rates, so a
--                 year's rate is the geometric mean of the year-end before and after.
-- Amounts that stay in their own currency say why: before_1870 (JST starts in 1870),
-- no_date (no year to look up), no_rate (a currency JST doesn't cover), no_amount (the
-- ledger text wasn't a plain number) or unknown_currency.
--
-- Then inflation: amount_usd_2025 = amount_usd x CPI(2025) / CPI(year of the amount).
-- The year of a purchase cost is the year the dealer bought the work, not sold it.

CREATE TABLE macro_jst AS
SELECT iso, year::INTEGER AS year, cpi, xrusd, stir, ltrate, eq_tr, bond_tr, housing_tr, safe_tr
FROM raw_jst;
ALTER TABLE macro_jst ADD PRIMARY KEY (iso, year);

-- One US consumer price index, 1870-2025: the official BLS series from 1913, and JST's
-- series before that, rescaled so the two meet in 1913.
CREATE TABLE us_cpi AS
WITH bls AS (
    SELECT year(month) AS year, avg(cpi) AS cpi, count(cpi) AS months
    FROM raw_fred_cpi
    GROUP BY 1
),
link AS (
    SELECT b.cpi / j.cpi AS factor
    FROM bls b JOIN macro_jst j ON j.iso = 'USA' AND j.year = b.year
    WHERE b.year = 1913
)
SELECT year, cpi, months, 'bls' AS series FROM bls
UNION ALL
SELECT j.year, j.cpi * link.factor, NULL, 'jst_linked'
FROM macro_jst j CROSS JOIN link
WHERE j.iso = 'USA' AND j.year < 1913;
ALTER TABLE us_cpi ADD PRIMARY KEY (year);

-- Dollars per unit of each currency, by year.
CREATE TABLE fx_year AS
WITH year_end AS (
    SELECT iso, year, xrusd FROM macro_jst WHERE xrusd > 0
),
mid AS (
    SELECT e.iso, e.year,
           CASE WHEN p.xrusd IS NULL THEN e.xrusd ELSE sqrt(e.xrusd * p.xrusd) END
               AS units_per_usd,
           p.xrusd IS NULL AS year_end_only
    FROM year_end e
    LEFT JOIN year_end p ON p.iso = e.iso AND p.year = e.year - 1
)
SELECT u.currency, m.year, u.jst_iso,
       u.jst_units_per_unit::DOUBLE / m.units_per_usd AS usd_per_unit,
       m.year_end_only
FROM ref_currency_units u
JOIN mid m ON m.iso = u.jst_iso
          AND m.year BETWEEN u.from_year::INTEGER AND u.to_year::INTEGER;
ALTER TABLE fx_year ADD PRIMARY KEY (currency, year);

-- The amounts, before conversion: currency filled in by the default rule where the
-- clerk left it blank, and the year each amount belongs to.
CREATE TEMP TABLE amount_base AS
SELECT m.event_id, m.amount_type, e.source_id, e.sale_id, m.amount, m.price_basis,
       coalesce(m.currency, CASE WHEN m.currency_raw IS NULL THEN d.currency END) AS currency,
       (m.currency IS NULL AND m.currency_raw IS NULL AND d.currency IS NOT NULL)
           AS currency_assumed,
       CASE WHEN m.amount_type = 'purchase_cost' THEN e.acquired_year ELSE e.event_year END
           AS value_year
FROM event_amount m
JOIN event e USING (event_id)
LEFT JOIN ref_currency_default d ON d.source_id = e.source_id
WHERE NOT m.is_source_conversion;

CREATE TEMP TABLE source_usd AS
SELECT event_id, amount_type, amount AS amount_usd
FROM event_amount
WHERE is_source_conversion AND currency = 'USD';

-- The exchange rate each Lee sale used, recovered from its sold lots.
CREATE TABLE sale_fx AS
SELECT b.sale_id, b.currency,
       median(s.amount_usd / b.amount)                                AS usd_per_unit,
       count(*)                                                       AS n_lots,
       (max(s.amount_usd / b.amount) - min(s.amount_usd / b.amount))
           / median(s.amount_usd / b.amount)                          AS rate_spread
FROM amount_base b
JOIN source_usd s USING (event_id, amount_type)
WHERE b.amount > 0 AND b.sale_id IS NOT NULL AND b.currency <> 'USD'
GROUP BY ALL;
ALTER TABLE sale_fx ADD PRIMARY KEY (sale_id, currency);

CREATE TABLE amount_value AS
WITH valued AS (
    SELECT b.*,
        CASE
            WHEN s.amount_usd IS NOT NULL   THEN 'source'
            WHEN b.amount IS NULL           THEN 'no_amount'
            WHEN b.currency IS NULL         THEN 'unknown_currency'
            WHEN b.currency = 'USD'         THEN 'usd'
            WHEN r.usd_per_unit IS NOT NULL THEN 'sale_implied'
            WHEN b.value_year IS NULL       THEN 'no_date'
            WHEN f.usd_per_unit IS NOT NULL THEN 'jst_midyear'
            WHEN b.value_year < 1870        THEN 'before_1870'
            ELSE 'no_rate'
        END AS fx_method,
        CASE
            WHEN s.amount_usd IS NOT NULL   THEN s.amount_usd
            WHEN b.currency = 'USD'         THEN b.amount
            WHEN r.usd_per_unit IS NOT NULL THEN b.amount * r.usd_per_unit
            ELSE b.amount * f.usd_per_unit
        END AS amount_usd
    FROM amount_base b
    LEFT JOIN source_usd s USING (event_id, amount_type)
    LEFT JOIN sale_fx r ON r.sale_id = b.sale_id AND r.currency = b.currency
    LEFT JOIN fx_year f ON f.currency = b.currency AND f.year = b.value_year
)
SELECT v.*,
       ref.cpi / c.cpi                  AS cpi_factor_2025,
       v.amount_usd * (ref.cpi / c.cpi) AS amount_usd_2025
FROM valued v
LEFT JOIN us_cpi c ON c.year = v.value_year
CROSS JOIN (SELECT cpi FROM us_cpi WHERE year = 2025) ref;
ALTER TABLE amount_value ADD PRIMARY KEY (event_id, amount_type);

-- Everything about an event in one row: v_event_money plus dollar values and house.
CREATE VIEW v_event_value AS
WITH w AS (
    SELECT event_id,
        max(amount_usd)      FILTER (WHERE amount_type = 'price')         AS price_usd,
        max(amount_usd_2025) FILTER (WHERE amount_type = 'price')         AS price_usd_2025,
        any_value(fx_method) FILTER (WHERE amount_type = 'price')         AS price_fx_method,
        max(amount_usd)      FILTER (WHERE amount_type = 'estimate_low')  AS estimate_low_usd,
        max(amount_usd)      FILTER (WHERE amount_type = 'estimate_high') AS estimate_high_usd,
        max(amount_usd_2025) FILTER (WHERE amount_type = 'estimate_low')  AS estimate_low_usd_2025,
        max(amount_usd_2025) FILTER (WHERE amount_type = 'estimate_high') AS estimate_high_usd_2025,
        max(amount_usd)      FILTER (WHERE amount_type = 'purchase_cost') AS purchase_cost_usd,
        max(amount_usd_2025) FILTER (WHERE amount_type = 'purchase_cost') AS purchase_cost_usd_2025,
        bool_or(currency_assumed)                                         AS currency_assumed
    FROM amount_value
    GROUP BY event_id
)
SELECT v.*, w.* EXCLUDE (event_id), h.house_group, h.house_tier
FROM v_event_money v
LEFT JOIN w USING (event_id)
LEFT JOIN house h ON h.source_id = v.source_id AND h.venue_raw = v.venue;
