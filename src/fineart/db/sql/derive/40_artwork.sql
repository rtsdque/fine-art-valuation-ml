-- Phase 2, step 2: sizes, supports and attributions.
--
-- Sizes. Each source writes sizes its own way (seeds/dimension_format.csv):
--   Lee       separate height and width columns, in inches (converted to cm on loading)
--   Goupil    text such as "54 X 65" or "85 1/2 X 59 1/2": centimetres, height first
--   Knoedler  text such as "36 1/4 x 28 3/4": inches, WIDTH first
-- We read the first "A x B" pair in the text (so "Toile seule 150 X 92#Avec cadre 172 X 112"
-- gives the canvas, not the frame). Numbers may have decimals ("38.5", "29,5") and
-- fractions ("20 1/2"). Text with no pair, such as a sculpture's "14 1/4 H", stays unparsed.
-- Knoedler sizes ending "ft." or "f." are left unparsed: feet or "framed" is unclear.
--
-- Supports. Only the dealer books name them, for about 330 paintings, so `support` is
-- read from the medium text by the rules below. Lee's materials are a numeric code with
-- no codebook (a question is out to the authors).
--
-- Attributions. The catalogue qualifier on each event ("copie d'après", "school",
-- "attributed") becomes one of a few categories (seeds/attribution_map.csv). No
-- qualifier means the work is given to the named artist in full.

-- "85 1/2" -> 85.5, "29,5" -> 29.5. A fraction of 1 or more ("2/53", "1/0") means the
-- text is garbled, so the number is NULL.
CREATE TEMP MACRO size_number(s) AS
    CASE WHEN try_cast(regexp_extract(s, ' ([0-9]+)/[0-9]+$', 1) AS INTEGER)
              >= try_cast(regexp_extract(s, '/([0-9]+)$', 1) AS INTEGER)
         THEN NULL
         ELSE try_cast(replace(regexp_extract(s, '^([0-9]+(?:[.,][0-9]+)?)', 1), ',', '.')
                       AS DOUBLE)
              + coalesce(try_cast(regexp_extract(s, ' ([0-9]+)/[0-9]+$', 1) AS DOUBLE)
                         / try_cast(regexp_extract(s, '/([0-9]+)$', 1) AS DOUBLE), 0)
    END;

CREATE TEMP TABLE size_text AS
WITH pairs AS (
    SELECT a.artwork_id, a.dimensions_raw, f.unit, f.cm_per_unit::DOUBLE AS cm_per_unit,
           f.first_number, e.source_id,
           regexp_extract(
               a.dimensions_raw,
               '([0-9]+(?:[.,][0-9]+)?(?: +[0-9]+/[0-9]+)?)\s*(?:\[\?\]|\?)?\s*(?:\[x\]|[xX])\s*'
               || '([0-9]+(?:[.,][0-9]+)?(?: +[0-9]+/[0-9]+)?)(?:[^0-9/.,]|$)',
               ['first', 'second']) AS pair
    FROM artwork a
    JOIN (SELECT DISTINCT artwork_id, source_id FROM event) e USING (artwork_id)
    JOIN ref_dimension_format f ON f.source_id = e.source_id
    WHERE e.source_id <> 'lee2024_figshare' AND a.dimensions_raw IS NOT NULL
)
SELECT *,
       size_number(pair.first) * cm_per_unit  AS first_cm,
       size_number(pair.second) * cm_per_unit AS second_cm,
       regexp_matches(dimensions_raw, '[^a-z](ft|f)\.\s*$') AS unclear_unit
FROM pairs;

CREATE TABLE artwork_physical AS
WITH sized AS (
    -- Lee: already in cm. A zero means "not recorded".
    SELECT a.artwork_id, a.dimensions_raw,
           nullif(a.height_cm, 0) AS height_cm, nullif(a.width_cm, 0) AS width_cm,
           CASE WHEN a.dimensions_raw IS NULL THEN 'none'
                WHEN nullif(a.height_cm, 0) IS NULL OR nullif(a.width_cm, 0) IS NULL
                    THEN 'unparsed'
                ELSE 'parsed' END AS size_status
    FROM artwork a
    WHERE a.artwork_id IN (SELECT artwork_id FROM event WHERE source_id = 'lee2024_figshare')
    UNION ALL
    -- Dealer books: parsed from the text, in the order the book writes it.
    SELECT artwork_id, dimensions_raw,
           CASE WHEN first_number = 'height' THEN first_cm ELSE second_cm END,
           CASE WHEN first_number = 'height' THEN second_cm ELSE first_cm END,
           CASE WHEN NOT unclear_unit AND first_cm > 0 AND second_cm > 0 THEN 'parsed'
                ELSE 'unparsed' END
    FROM size_text
),
checked AS (
    -- Sizes no painting could have (under 1 cm, over 10 m, or ten times longer than
    -- wide) are typing slips: kept as text, not used.
    SELECT *,
           size_status = 'parsed'
           AND (least(height_cm, width_cm) < 1 OR greatest(height_cm, width_cm) > 1000
                OR greatest(height_cm, width_cm) / least(height_cm, width_cm) > 10)
               AS implausible
    FROM sized
),
all_artworks AS (
    SELECT a.artwork_id, a.medium_raw, c.dimensions_raw,
           CASE WHEN c.size_status = 'parsed' AND NOT c.implausible THEN c.height_cm END
               AS height_cm,
           CASE WHEN c.size_status = 'parsed' AND NOT c.implausible THEN c.width_cm END
               AS width_cm,
           CASE WHEN c.size_status IS NULL THEN 'none'
                WHEN c.implausible THEN 'implausible'
                ELSE c.size_status END AS size_status
    FROM artwork a
    LEFT JOIN checked c USING (artwork_id)
)
SELECT artwork_id, dimensions_raw, height_cm, width_cm,
       height_cm * width_cm AS area_cm2,
       CASE WHEN height_cm IS NULL THEN NULL
            WHEN abs(height_cm - width_cm) <= 0.03 * greatest(height_cm, width_cm) THEN 'square'
            WHEN height_cm > width_cm THEN 'portrait'
            ELSE 'landscape' END AS orientation,
       CASE WHEN regexp_matches(fold(dimensions_raw), 'oval') THEN 'oval'
            WHEN regexp_matches(fold(dimensions_raw), '(rond|round|diam)') THEN 'round'
            WHEN height_cm IS NOT NULL THEN 'rectangle' END AS shape,
       size_status,
       -- The support a painting is on, read from the dealer books' medium text. The
       -- order matters: "canvas on panel" before "canvas" and "panel", "glass panel"
       -- before "panel", "paper on cardboard" before "cardboard".
       CASE
           WHEN artwork_id LIKE 'lee:%' OR medium_raw IS NULL THEN NULL
           WHEN regexp_matches(fold(medium_raw), '(c on p|canvas on (panel|card|board))')
               THEN 'canvas_on_panel'
           WHEN regexp_matches(fold(medium_raw), '(glass|verre)')            THEN 'glass'
           WHEN regexp_matches(fold(medium_raw), '(paper|papier)')           THEN 'paper'
           WHEN regexp_matches(fold(medium_raw), '(canvas|toile)')           THEN 'canvas'
           WHEN regexp_matches(fold(medium_raw), '(panel|panneau)')          THEN 'panel'
           WHEN regexp_matches(fold(medium_raw), '(card|board|carton)')      THEN 'board'
           WHEN regexp_matches(fold(medium_raw), '(porcelain)')              THEN 'porcelain'
           WHEN regexp_matches(fold(medium_raw), '^(copper|cuivre)$')        THEN 'copper'
       END AS support
FROM all_artworks;
ALTER TABLE artwork_physical ADD PRIMARY KEY (artwork_id);

-- Each qualifier must match exactly one rule; the build checks this table.
CREATE TEMP TABLE attribution_match AS
SELECT r.attribution_raw, count(m.pattern) AS rules, any_value(m.attribution) AS attribution
FROM (SELECT DISTINCT attribution_raw FROM event WHERE attribution_raw IS NOT NULL) r
LEFT JOIN ref_attribution_map m ON regexp_matches(fold(r.attribution_raw), m.pattern)
GROUP BY r.attribution_raw;

CREATE TABLE event_attribution AS
SELECT e.event_id, e.attribution_raw,
       CASE WHEN e.attribution_raw IS NULL THEN 'full'
            WHEN a.rules = 1 THEN a.attribution END AS attribution
FROM event e
LEFT JOIN attribution_match a USING (attribution_raw);
ALTER TABLE event_attribution ADD PRIMARY KEY (event_id);
