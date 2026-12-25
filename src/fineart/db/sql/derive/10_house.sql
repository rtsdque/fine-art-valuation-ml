-- Phase 2, step 1: auction houses.
--
-- One row per raw venue name. The raw name stays exactly as recorded (event.venue);
-- this table adds:
--   house_name   the name with HTML codes decoded ('Karl &amp; Faber' -> 'Karl & Faber')
--   house_group  one identity per company, for renames and subsidiaries
--                (seeds/house_group_map.csv; a house not listed is its own group)
--   house_tier   'major' for the big three (seeds/house_tier.csv), otherwise 'other'
--
-- Join it to events with: event.source_id = house.source_id AND event.venue = house.venue_raw

CREATE TABLE house AS
WITH venues AS (
    SELECT source_id, venue AS venue_raw, count(*) AS events
    FROM event
    WHERE channel = 'auction' AND venue IS NOT NULL
    GROUP BY ALL
),
decoded AS (
    -- '&amp;' is decoded last so that a double-encoded '&amp;#039;' isn't decoded twice.
    SELECT *,
           trim(replace(replace(replace(replace(replace(venue_raw,
               '&#039;', ''''), '&quot;', '"'), '&lt;', '<'), '&gt;', '>'), '&amp;', '&'))
               AS house_name
    FROM venues
)
SELECT d.source_id,
       d.venue_raw,
       d.house_name,
       coalesce(g.house_group, d.house_name)  AS house_group,
       g.relation                             AS group_relation,
       coalesce(t.tier, 'other')              AS house_tier,
       d.events
FROM decoded d
LEFT JOIN ref_house_group_map g ON g.house_name = d.house_name
LEFT JOIN ref_house_tier t ON t.house_group = coalesce(g.house_group, d.house_name);

ALTER TABLE house ADD PRIMARY KEY (source_id, venue_raw);
