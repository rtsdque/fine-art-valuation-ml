-- Repeat sales: which Lee lots are the same physical object, offered more than once?
--
-- Lee has no artwork ID, so there are two kinds of evidence:
--   1. Citations. A lot's provenance often names an earlier auction with its date and lot
--      number ("Sotheby's, London, 12 February 2003, lot 34"). That identifies one lot.
--   2. Matching. Same artist, title, year and size. Only for paintings and works on paper:
--      two impressions of a print also match, and they are different objects.
-- Artists make series, so matching alone would link sister works. A matched group is thrown
-- out if it does something one object can't: appear twice in a sale, or come back within a
-- year of being sold. Prices are never used to decide a match; that would bias the returns.
-- The citations then grade the matching (repeat_match_grade); the build checks the score.

-- ---------------------------------------------------------------- the lots

CREATE TEMP MACRO unescape(s) AS
    replace(replace(replace(replace(s, '&#039;', ''''), '&#39;', ''''), '&#034;', '"'), '&amp;', '&');

CREATE TEMP MACRO says_several(title_key) AS regexp_matches(title_key,
    '\b(two|three|four|five|six|seven|eight|nine|ten|[0-9]+) '
    || '(works|paintings|drawings|photographs|prints|pieces)\b|\b(set|group) of\b');

-- Near-identical titles with the same digits: "Mao 91" is not "Mao 92", nor "Mao (two works)".
CREATE TEMP MACRO alike(a, b) AS
    jaro_winkler_similarity(a, b) > 0.9 AND says_several(a) = says_several(b)
    AND regexp_replace(a, '[^0-9]', '', 'g') = regexp_replace(b, '[^0-9]', '', 'g');

CREATE TEMP TABLE lee_lot AS
SELECT e.event_id, e.artist_id, e.sale_id, e.event_date, e.outcome,
       a.object_category IN ('painting', 'work_on_paper') AS is_unique_kind,
       trim(regexp_replace(fold(unescape(a.title)), '[^a-z0-9]+', ' ', 'g')) AS title_key,
       a.year_created, p.height_cm, p.width_cm,
       fold(unescape(e.provenance_raw))        AS provenance,
       regexp_extract(e.lot_number, '(\d+)', 1) AS lot_no
FROM event e
JOIN artwork a USING (artwork_id)
JOIN artwork_physical p USING (artwork_id)
WHERE e.source_id = 'lee2024_figshare' AND e.date_precision = 'day';

-- ---------------------------------------------------------------- 1. citations

CREATE TEMP TABLE month_name (prefix VARCHAR, month INTEGER);
INSERT INTO month_name VALUES
    ('jan', 1), ('gen', 1), ('feb', 2), ('fev', 2), ('mar', 3), ('apr', 4), ('avr', 4),
    ('may', 5), ('mai', 5), ('mag', 5), ('jun', 6), ('juin', 6), ('giu', 6), ('jul', 7),
    ('juil', 7), ('lug', 7), ('aug', 8), ('aou', 8), ('ago', 8), ('sep', 9), ('set', 9),
    ('oct', 10), ('okt', 10), ('ott', 10), ('nov', 11), ('dec', 12), ('dez', 12), ('dic', 12);

-- "12 february 2003, lot 34", "november 12-13, 2002, lot 180", "may 1997, lot 32".
CREATE TABLE cited_sale AS
WITH found AS (
    SELECT DISTINCT event_id, artist_id, event_date, unnest(regexp_extract_all(provenance,
        '(?:\d{1,2}(?:st|nd|rd|th|er|\.)?(?:\s*[-/&]\s*\d{1,2})?\s+)?'
        || '\b(?:jan|gen|feb|fev|mar|apr|avr|may|mai|mag|jun|jui|giu|jul|lug|aug|aou|ago|sep|set|oct|okt|ott|nov|dec|dez|dic)[a-z]*\.?'
        || '\s*(?:\d{1,2}(?:st|nd|rd|th)?(?:\s*[-/&]\s*\d{1,2})?,?\s+)?,?\s*(?:19|20)\d\d'
        || '[^0-9]{0,40}?\b(?:lots?|los|lotto|no)\b\.?\s*(?:no\.?|nr\.?|number)?\s*\d+')) AS citation
    FROM lee_lot
    WHERE provenance IS NOT NULL
),
parts AS (
    SELECT *,
           regexp_extract(citation, '([a-z]{3,})', 1)                  AS word,
           regexp_extract(citation, '((?:19|20)\d\d)[^0-9]', 1)::INTEGER AS cited_year,
           try_cast(coalesce(
               nullif(regexp_extract(citation, '^(\d{1,2})[^0-9]', 1), ''),
               nullif(regexp_extract(citation, '^[a-z]+\.?\s*(\d{1,2})[^0-9]', 1), '')
           ) AS INTEGER)                                               AS cited_day,
           regexp_extract(citation, '(\d+)$', 1)                       AS cited_lot
    FROM found
),
dated AS (
    SELECT p.* EXCLUDE (word), arg_max(m.month, length(m.prefix)) AS cited_month
    FROM parts p
    JOIN month_name m ON starts_with(p.word, m.prefix)
    GROUP BY ALL
),
-- The cited lot in our data: same artist and lot number, in that month, within 3 days of
-- the cited day. The title or the size (either way up) must agree too.
candidate AS (
    SELECT d.event_id, d.citation, e.event_id AS matched_event_id,
           abs(day(e.event_date) - coalesce(d.cited_day, day(e.event_date))) AS days_off
    FROM dated d
    JOIN lee_lot x ON x.event_id = d.event_id
    JOIN lee_lot e ON e.artist_id = d.artist_id AND e.lot_no = d.cited_lot
                  AND year(e.event_date) = d.cited_year AND month(e.event_date) = d.cited_month
                  AND e.event_date < d.event_date
    WHERE days_off <= 3
      AND (jaro_winkler_similarity(x.title_key, e.title_key) > 0.8
           OR greatest(abs(x.height_cm / e.height_cm - 1), abs(x.width_cm / e.width_cm - 1)) < 0.1
           OR greatest(abs(x.height_cm / e.width_cm - 1), abs(x.width_cm / e.height_cm - 1)) < 0.1)
),
-- One lot must fit best; two equally good ones (two houses, same week) stay unmatched.
best AS (
    SELECT event_id, citation, any_value(matched_event_id) AS matched_event_id
    FROM (SELECT * FROM candidate
          QUALIFY rank() OVER (PARTITION BY event_id, citation ORDER BY days_off) = 1)
    GROUP BY ALL
    HAVING count(*) = 1
),
-- A set that was later broken up. The citation is right, but a part isn't the same object as
-- the set, and its price can't be compared with the set's. Three signs:
--   * two lots of one sale both come from the cited lot;
--   * so do two lots of different sales, with different titles, although the first one sold
--     and the second doesn't mention it (Eric Clapton's three Richters, bought as one lot);
--   * the cited lot's title says it held several works, and the later lot's doesn't.
broken_set AS (
    SELECT DISTINCT x.matched_event_id
    FROM best x
    JOIN best y ON y.matched_event_id = x.matched_event_id AND y.event_id <> x.event_id
    JOIN lee_lot a ON a.event_id = x.event_id
    JOIN lee_lot b ON b.event_id = y.event_id
    WHERE a.sale_id = b.sale_id
       OR (a.event_date < b.event_date AND a.outcome = 'sold'
           AND NOT alike(a.title_key, b.title_key)
           AND NOT EXISTS (SELECT 1 FROM best z
                           WHERE z.event_id = b.event_id AND z.matched_event_id = a.event_id))
    UNION
    SELECT x.matched_event_id
    FROM best x
    JOIN lee_lot s ON s.event_id = x.matched_event_id
    JOIN lee_lot l ON l.event_id = x.event_id
    WHERE says_several(s.title_key) AND NOT says_several(l.title_key)
)
SELECT d.event_id, d.citation, d.cited_year, d.cited_month, d.cited_day, d.cited_lot,
       b.matched_event_id AS found_event_id,
       s.matched_event_id IS NOT NULL AS is_part_of_set,
       CASE WHEN s.matched_event_id IS NULL THEN b.matched_event_id END AS matched_event_id
FROM dated d
LEFT JOIN best b USING (event_id, citation)
LEFT JOIN broken_set s ON s.matched_event_id = b.matched_event_id;

-- ---------------------------------------------------------------- 2. matching

-- A title says little if many artists use it ("Untitled") or if one artist uses it for many
-- different works ("Abstraktes Bild").
CREATE TEMP TABLE weak_title AS
WITH works AS (
    SELECT DISTINCT artist_id, title_key, year_created, round(height_cm / 5) AS h,
           round(width_cm / 5) AS w
    FROM lee_lot WHERE is_unique_kind
),
by_artist AS (SELECT artist_id, title_key, count(*) AS works FROM works GROUP BY ALL)
SELECT artist_id, title_key
FROM by_artist
QUALIFY works >= 5 OR count(*) OVER (PARTITION BY title_key) >= 5 OR title_key = '';

-- Same artist, height and width within one inch (older sizes were rounded to the inch) and
-- 10%, and no conflict in the year. Three rules, strongest first:
--   title:         the same distinctive title
--   similar_title: a near-identical one with the same digits, same known year
--   weak_title:    the same undistinctive title, same known year, sizes within 0.6 cm
CREATE TEMP TABLE match_edge AS
WITH pairs AS (
    SELECT a.event_id AS a, b.event_id AS b,
           a.title_key AS title_a, b.title_key AS title_b,
           a.year_created = b.year_created AS same_year,
           greatest(abs(a.height_cm - b.height_cm), abs(a.width_cm - b.width_cm)) AS size_gap,
           wa.title_key IS NOT NULL OR wb.title_key IS NOT NULL AS is_weak
    FROM lee_lot a
    JOIN lee_lot b
      ON a.artist_id = b.artist_id AND a.event_id < b.event_id
     AND abs(a.height_cm - b.height_cm) <= least(2.6, 0.1 * a.height_cm)
     AND abs(a.width_cm - b.width_cm) <= least(2.6, 0.1 * a.width_cm)
     AND coalesce(a.year_created = b.year_created, true)
    LEFT JOIN weak_title wa ON wa.artist_id = a.artist_id AND wa.title_key = a.title_key
    LEFT JOIN weak_title wb ON wb.artist_id = b.artist_id AND wb.title_key = b.title_key
    WHERE a.is_unique_kind AND b.is_unique_kind
)
SELECT a, b, CASE
           WHEN title_a = title_b AND NOT is_weak THEN 'title'
           WHEN title_a = title_b AND same_year AND size_gap <= 0.6 THEN 'weak_title'
           WHEN NOT is_weak AND same_year AND alike(title_a, title_b) THEN 'similar_title'
       END AS rule
FROM pairs
WHERE rule IS NOT NULL
  -- A part never matches the set it came from.
  AND NOT EXISTS (SELECT 1 FROM cited_sale c
                  WHERE c.is_part_of_set AND least(c.event_id, c.found_event_id) = pairs.a
                    AND greatest(c.event_id, c.found_event_id) = pairs.b);

-- Two graphs: 'all' uses citations and matches, and is the one we keep; 'rules' uses the
-- matches alone, so that the citations can grade them.
CREATE TEMP TABLE edge AS
SELECT 'rules' AS graph, a, b, rule FROM match_edge
UNION ALL
SELECT 'all', a, b, rule FROM match_edge
UNION ALL
SELECT DISTINCT 'all', least(event_id, matched_event_id), greatest(event_id, matched_event_id),
       'citation'
FROM cited_sale WHERE matched_event_id IS NOT NULL;

-- Groups of lots joined by any chain of edges (connected components).
CREATE TEMP TABLE lot_group AS
WITH RECURSIVE both_ways AS (
    SELECT graph, a, b FROM edge UNION SELECT graph, b, a FROM edge
),
reach AS (
    SELECT graph, a, b FROM both_ways
    UNION
    SELECT r.graph, r.a, x.b FROM reach r JOIN both_ways x ON x.graph = r.graph AND x.a = r.b
)
SELECT graph, a AS event_id, min(b) AS group_id
FROM (SELECT * FROM reach UNION SELECT graph, a, a FROM both_ways)
GROUP BY ALL;

-- Could each group be one object?
CREATE TEMP TABLE group_check AS
WITH steps AS (
    SELECT g.graph, g.group_id, l.*,
           lag(l.event_id)   OVER w AS prev_event_id,
           lag(l.event_date) OVER w AS prev_date,
           lag(l.outcome)    OVER w AS prev_outcome
    FROM lot_group g JOIN lee_lot l USING (event_id)
    WINDOW w AS (PARTITION BY g.graph, g.group_id ORDER BY l.event_date, l.event_id)
),
by_group AS (
    SELECT s.graph, s.group_id, count(*) AS lots,
           count(DISTINCT s.year_created) > 1 AS mixed_years,
           bool_or(c.event_id IS NULL AND s.prev_date IS NOT NULL
                   AND (date_diff('day', s.prev_date, s.event_date) <= 30
                        OR (s.prev_outcome = 'sold'
                            AND date_diff('day', s.prev_date, s.event_date) < 365)))
               AS returns_too_soon
    FROM steps s
    LEFT JOIN (SELECT DISTINCT event_id, matched_event_id FROM cited_sale) c
           ON s.graph = 'all' AND c.event_id = s.event_id AND c.matched_event_id = s.prev_event_id
    GROUP BY ALL
),
weak AS (
    SELECT g.graph, g.group_id, bool_or(e.rule IN ('weak_title', 'similar_title')) AS has_weak
    FROM edge e JOIN lot_group g ON g.graph = e.graph AND g.event_id = e.a
    GROUP BY ALL
)
SELECT b.*, w.has_weak,
       NOT mixed_years AND NOT returns_too_soon AND (NOT has_weak OR lots = 2) AS is_one_object
FROM by_group b JOIN weak w USING (graph, group_id);

-- Keep the matches in groups that pass. In the others, keep only what is cited.
CREATE TEMP TABLE kept_edge AS
SELECT e.*
FROM edge e
JOIN lot_group g ON g.graph = e.graph AND g.event_id = e.a
JOIN group_check c ON c.graph = g.graph AND c.group_id = g.group_id
WHERE c.is_one_object OR e.rule = 'citation';

CREATE TEMP TABLE final_group AS
WITH RECURSIVE both_ways AS (
    SELECT graph, a, b FROM kept_edge UNION SELECT graph, b, a FROM kept_edge
),
reach AS (
    SELECT graph, a, b FROM both_ways
    UNION
    SELECT r.graph, r.a, x.b FROM reach r JOIN both_ways x ON x.graph = r.graph AND x.a = r.b
)
SELECT graph, a AS event_id, min(b) AS group_id
FROM reach
GROUP BY ALL;

-- ---------------------------------------------------------------- results

-- Which object each Lee lot is. Named after the object's first lot in the data.
CREATE TABLE artwork_link AS
WITH named AS (
    SELECT l.event_id, l.event_date, l.outcome, coalesce(g.group_id, l.event_id) AS group_id
    FROM lee_lot l
    LEFT JOIN final_group g ON g.graph = 'all' AND g.event_id = l.event_id
),
ordered AS (
    SELECT *, first_value(event_id) OVER w AS object_id,
           lag(event_id) OVER w AS prev_event_id,
           count(*) OVER (PARTITION BY group_id) AS times_offered
    FROM named
    WINDOW w AS (PARTITION BY group_id ORDER BY event_date, event_id)
),
-- The strongest evidence joining this lot to any earlier lot of the same object. 'chain' if
-- it is joined only through a later one (A and B each match C, but not each other).
evidence AS (
    SELECT o.event_id,
           arg_min(k.rule, CASE k.rule WHEN 'citation' THEN 1 WHEN 'title' THEN 2
                                       WHEN 'similar_title' THEN 3 ELSE 4 END) AS link_rule
    FROM ordered o
    JOIN ordered p ON p.group_id = o.group_id
                  AND (p.event_date, p.event_id) < (o.event_date, o.event_id)
    JOIN kept_edge k ON k.graph = 'all' AND k.a = least(o.event_id, p.event_id)
                    AND k.b = greatest(o.event_id, p.event_id)
    GROUP BY ALL
)
SELECT o.event_id, o.object_id, o.prev_event_id,
       CASE WHEN o.prev_event_id IS NOT NULL THEN coalesce(e.link_rule, 'chain') END AS link_rule,
       o.times_offered
FROM ordered o
LEFT JOIN evidence e USING (event_id);
ALTER TABLE artwork_link ADD PRIMARY KEY (event_id);

-- Each object's consecutive sales, with a price at both ends: one row per holding period.
CREATE TABLE repeat_sale AS
WITH offers AS (
    SELECT k.object_id, k.link_rule, l.event_id, l.event_date, l.outcome,
           v.amount_usd_2025 * h.hammer / h.price AS hammer_usd_2025,
           count(*) FILTER (l.outcome = 'sold' AND v.amount_usd_2025 * h.hammer > 0)
               OVER (PARTITION BY k.object_id ORDER BY l.event_date, l.event_id) AS sale_no
    FROM artwork_link k
    JOIN lee_lot l USING (event_id)
    LEFT JOIN hammer_price h USING (event_id)
    LEFT JOIN amount_value v ON v.event_id = l.event_id AND v.amount_type = 'price'
    WHERE k.times_offered > 1
),
sales AS (SELECT * FROM offers WHERE outcome = 'sold' AND hammer_usd_2025 > 0),
failed AS (
    SELECT object_id, sale_no, count(*) AS failed_offers
    FROM offers WHERE outcome = 'bought_in' GROUP BY ALL
)
SELECT b.event_id AS second_event_id, a.event_id AS first_event_id, a.object_id, b.link_rule,
       a.event_date AS first_date, b.event_date AS second_date,
       date_diff('day', a.event_date, b.event_date) / 365.25 AS years_held,
       coalesce(f.failed_offers, 0) AS failed_offers_between,
       a.hammer_usd_2025 AS first_hammer_usd_2025, b.hammer_usd_2025 AS second_hammer_usd_2025,
       ln(b.hammer_usd_2025 / a.hammer_usd_2025) AS real_log_return
FROM sales a
JOIN sales b ON b.object_id = a.object_id AND b.sale_no = a.sale_no + 1
LEFT JOIN failed f ON f.object_id = a.object_id AND f.sale_no = a.sale_no;
ALTER TABLE repeat_sale ADD PRIMARY KEY (second_event_id);

-- Grade the matching rules against the citations. For a lot whose provenance names its last
-- sale, does the rule-only graph pick that same sale as the last time the object sold?
--   agree:      yes.
--   contradict: it picks a later sale the provenance doesn't mention (probably a sister work).
--   older:      it only finds an earlier one (missed the cited sale; may still be right).
CREATE TABLE repeat_match_grade AS
WITH cited AS (
    SELECT c.event_id, max(l.event_date) AS cited_date
    FROM cited_sale c JOIN lee_lot l ON l.event_id = c.matched_event_id
    JOIN lee_lot x ON x.event_id = c.event_id
    WHERE l.outcome = 'sold' AND x.is_unique_kind
    GROUP BY ALL
),
picked AS (
    SELECT g.event_id, max(l.event_date) AS picked_date,
           bool_or(e.rule = 'title') AS by_title
    FROM final_group g
    JOIN lee_lot x ON x.event_id = g.event_id
    JOIN final_group o ON o.graph = g.graph AND o.group_id = g.group_id
    JOIN lee_lot l ON l.event_id = o.event_id
                  AND l.event_date < x.event_date AND l.outcome = 'sold'
    LEFT JOIN kept_edge e ON e.graph = 'rules' AND e.a = least(g.event_id, o.event_id)
                         AND e.b = greatest(g.event_id, o.event_id)
    WHERE g.graph = 'rules'
    GROUP BY ALL
)
SELECT CASE WHEN by_title THEN 'title' ELSE 'similar or weak title' END AS rule,
       count(*) FILTER (picked_date = cited_date) AS agree,
       count(*) FILTER (picked_date > cited_date) AS contradict,
       count(*) FILTER (picked_date < cited_date) AS older,
       (SELECT count(*) FROM cited)               AS lots_citing_a_known_sale
FROM picked JOIN cited USING (event_id)
GROUP BY ALL;
