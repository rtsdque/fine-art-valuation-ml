-- Getty Provenance Index, M. Knoedler & Co. stock books (New York, 1872-1970).

-- Knoedler rows carry the Getty's standardised artist name but no ULAN ID. The Getty uses
-- one authority file across its databases, and Goupil pairs each authority name with a
-- ULAN ID, so an exact name match gives Knoedler artists the same ID. Only names that
-- map to exactly one ID are used.
CREATE TABLE ref_getty_authority_ulan AS
SELECT
    trim("Art. Authority 1")              AS authority_name,
    min(to_int("Artist ULAN ID 1"))       AS ulan_id
FROM raw_goupil
WHERE clean("Art. Authority 1") IS NOT NULL
  AND to_int("Artist ULAN ID 1") IS NOT NULL
GROUP BY 1
HAVING count(DISTINCT to_int("Artist ULAN ID 1")) = 1;

INSERT INTO stg BY NAME
WITH r AS (
    SELECT
        k.*,
        k.rowid + 1                   AS source_row,
        to_int(k."Sale Date-Year")    AS sy, to_int(k."Sale Date-Month")  AS sm, to_int(k."Sale Date-Day")  AS sd,
        to_int(k."Entry Date-Year")   AS ey, to_int(k."Entry Date-Month") AS em, to_int(k."Entry Date-Day") AS ed,
        u.ulan_id                     AS ulan
    FROM raw_knoedler k
    LEFT JOIN ref_getty_authority_ulan u ON u.authority_name = trim(k."Art. Authority 1")
)
SELECT
    'getty_knoedler'                                 AS source_id,
    r.source_row,
    'knoedler:' || trim(r."PI Record No.")           AS event_key,
    -- The Knoedler stock number identifies the object. 13% of rows have none:
    -- each of those becomes its own artwork.
    CASE WHEN clean(r."Knoedler Number") IS NOT NULL
         THEN 'knoedler:' || trim(r."Knoedler Number")
         ELSE 'knoedler:pi:' || trim(r."PI Record No.")
    END                                              AS artwork_key,
    CASE WHEN r.ulan IS NOT NULL THEN 'ulan:' || CAST(r.ulan AS TEXT)
         ELSE 'knoedler:' || coalesce(fold(r."Art. Authority 1"), fold(r."Artist Name 1"), '[unknown]')
    END                                              AS artist_key,
    coalesce(clean(r."Art. Authority 1"), clean(r."Artist Name 1"), '[UNKNOWN]') AS artist_name,
    clean(r."Artist Name 1")                         AS name_as_written,
    r.ulan                                           AS ulan_id,
    clean(r."Nationality 1")                         AS nationality,
    clean(r."Attrib Mod 1")                          AS attribution_raw,
    'dealer'                                         AS channel,
    'M. Knoedler & Co.'                              AS venue,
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
    clean(r."Price Amount")                          AS price_raw,
    clean(r."Price Currency")                        AS price_currency_raw,
    'dealer_price'                                   AS price_basis,
    clean(r."Purch. Amount")                         AS cost_raw,
    clean(r."Purch. Currency")                       AS cost_currency_raw
FROM r;
