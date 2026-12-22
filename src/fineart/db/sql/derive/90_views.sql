-- Views over the derived tables, created last so they can use all of them.

-- Everything about an event in one row: v_event_money plus dollar values, hammer price,
-- house, size, support, attribution and object_id. The hammer price in dollars uses the same exchange
-- rate as the price. Sizes come from artwork_physical, which reads all three sources
-- (v_event has only Lee's). object_id is the same for every offering of one object: from
-- artwork_link for Lee, and the dealers' own stock records for the rest.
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
SELECT v.* EXCLUDE (height_cm, width_cm), w.* EXCLUDE (event_id),
       hp.hammer                                     AS hammer_price,
       hp.hammer_method,
       w.price_usd * hp.hammer / hp.price            AS hammer_price_usd,
       w.price_usd_2025 * hp.hammer / hp.price       AS hammer_price_usd_2025,
       h.house_group, h.house_tier,
       ap.height_cm, ap.width_cm, ap.area_cm2, ap.orientation, ap.shape, ap.support,
       ea.attribution,
       coalesce(al.object_id, v.artwork_id)          AS object_id
FROM v_event_money v
LEFT JOIN w USING (event_id)
LEFT JOIN hammer_price hp USING (event_id)
LEFT JOIN artwork_physical ap USING (artwork_id)
LEFT JOIN event_attribution ea USING (event_id)
LEFT JOIN artwork_link al USING (event_id)
LEFT JOIN house h ON h.source_id = v.source_id AND h.venue_raw = v.venue;
