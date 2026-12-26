CREATE TEMP VIEW raw_events AS
SELECT user_id, item_id, category_id, behavior_type, timestamp AS epoch
FROM input_events;

CREATE TEMP TABLE events AS
SELECT DISTINCT *
FROM raw_events
WHERE epoch >= epoch(TIMESTAMPTZ '2017-11-25 00:00:00+08:00')
  AND epoch < epoch(TIMESTAMPTZ '2017-12-04 00:00:00+08:00')
  AND behavior_type IN ('pv', 'cart', 'fav', 'buy')
  AND user_id IS NOT NULL AND item_id IS NOT NULL AND category_id IS NOT NULL;

CREATE TEMP TABLE user_category_outcomes AS
WITH views AS (
    SELECT user_id, item_id, category_id, epoch
    FROM events
    WHERE behavior_type = 'pv'
      AND epoch < epoch(TIMESTAMPTZ '2017-12-03 00:00:00+08:00')
), buys AS (
    SELECT user_id, item_id, epoch
    FROM events
    WHERE behavior_type = 'buy'
)
SELECT v.user_id, v.category_id,
       BOOL_OR(COALESCE(b.epoch <= v.epoch + 86400, FALSE)) AS converted
FROM views AS v
ASOF LEFT JOIN buys AS b
ON v.user_id = b.user_id
AND v.item_id = b.item_id
AND v.epoch < b.epoch
GROUP BY v.user_id, v.category_id;

CREATE TEMP VIEW category_conversion AS
SELECT category_id,
       COUNT(*) AS viewers,
       COUNT(*) FILTER (WHERE converted) AS buyers,
       ROUND(100.0 * buyers / viewers, 2) AS conversion_pct
FROM user_category_outcomes
GROUP BY category_id;
