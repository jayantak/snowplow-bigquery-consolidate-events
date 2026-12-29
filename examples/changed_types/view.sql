CREATE OR REPLACE VIEW `my-project.snowplow.consolidated_events` AS (
SELECT
  e.`event_id`,
  ARRAY_CONCAT(
    ARRAY(
      SELECT AS STRUCT
        CAST(item_0.`id` AS STRING) AS `id`,
        CAST(item_0.`score` AS FLOAT64) AS `score`,
        ARRAY(
          SELECT CAST(item_1 AS STRING)
          FROM UNNEST(item_0.`tags`) AS item_1 WITH OFFSET AS item_1_offset
          ORDER BY item_1_offset
        ) AS `tags`,
        CAST(NULL AS BOOL) AS `order`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_0`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    ),
    ARRAY(
      SELECT AS STRUCT
        item_0.`id` AS `id`,
        item_0.`score` AS `score`,
        item_0.`tags` AS `tags`,
        item_0.`order` AS `order`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_1`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    )
  ) AS `contexts_com_acme_user_1`
FROM `my-project.snowplow.events` AS e
)
