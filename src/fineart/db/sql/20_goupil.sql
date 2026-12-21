-- Getty Provenance Index, Goupil & Cie stock books (Paris, 1846-1919).
-- One row per stock-book entry: the dealer acquired a work and, usually, sold it.

INSERT INTO stg BY NAME
WITH r AS (
    SELECT
        *,
        rowid + 1                     AS source_row,
        to_int("Sale Date-Year")      AS sy, to_int("Sale Date-Month")  AS sm, to_int("Sale Date-Day")  AS sd,
        to_int("Entry Date-Year")     AS ey, to_int("Entry Date-Month") AS em, to_int("Entry Date-Day") AS ed,
        to_int("Artist ULAN ID 1")    AS ulan
    FROM raw_goupil
)
SELECT
    'getty_goupil'                                   AS source_id,
    r.source_row,
    'goupil:' || trim(r."PI Record No.")             AS event_key,
    'goupil:' || trim(r.goupil_object_ID)            AS artwork_key,
    CASE WHEN r.ulan IS NOT NULL THEN 'ulan:' || CAST(r.ulan AS TEXT)
         ELSE 'goupil:' || coalesce(fold(r."Art. Authority 1"), fold(r."Artist Name 1"), '[unknown]')
    END                                              AS artist_key,
    -- The Getty's standardised ("authority") name, not the ledger spelling.
    coalesce(clean(r."Art. Authority 1"), clean(r."Artist Name 1"), '[UNKNOWN]') AS artist_name,
    clean(r."Artist Name 1")                         AS name_as_written,
    r.ulan                                           AS ulan_id,
    clean(r."Nationality 1")                         AS nationality,
    clean(r."Attrib Mod 1")                          AS attribution_raw,
    'dealer'                                         AS channel,
    'Goupil & Cie'                                   AS venue,
    clean(r.Title)                                   AS title,
    clean(r."Object Type")                           AS object_type_raw,
    coalesce(fold(r."Object Type"), '(missing)')     AS object_type_key,
    clean(r.Materials)                               AS medium_raw,
    clean(r.Genre)                                   AS subject_raw,
    clean(r.Dimensions)                              AS dimensions_raw,
    clean(r."Present Loc Inst")                      AS present_location_raw,
    best_date(r.sy, r.sm, r.sd)                      AS event_date,
    year(best_date(r.sy, r.sm, r.sd))                AS event_year,
    precision_of(r.sy, r.sm, r.sd)                   AS date_precision,
    best_date(r.ey, r.em, r.ed)                      AS acquired_date,
    year(best_date(r.ey, r.em, r.ed))                AS acquired_year,
    clean(r.Transaction)                             AS outcome_raw,
    coalesce(fold(r.Transaction), '(missing)')       AS outcome_key,
    clean(r."Seller Name 1")                         AS seller_raw,
    clean(r."Buyer Name 1")                          AS buyer_raw,
    clean(r."Price Amount 1")                        AS price_raw,
    clean(r."Price Currency 1")                      AS price_currency_raw,
    'dealer_price'                                   AS price_basis,
    -- Goupil wrote its costs in a private letter code ("Cost Code").
    -- The Getty decoded them into "Cost Translation".
    clean(r."Cost Translation")                      AS cost_raw,
    clean(r."Cost Currency")                         AS cost_currency_raw
FROM r;
