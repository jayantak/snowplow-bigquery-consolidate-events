CREATE OR REPLACE VIEW `my-project.snowplow.consolidated_events` AS (
SELECT
  e.`event_id`,
  e.`collector_tstamp`,
  ARRAY_CONCAT(
    ARRAY(
      SELECT AS STRUCT
        item_0.`id` AS `id`,
        CAST(NULL AS STRING) AS `plan`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_0`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    ),
    ARRAY(
      SELECT AS STRUCT
        item_0.`id` AS `id`,
        item_0.`plan` AS `plan`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_1`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    )
  ) AS `contexts_com_acme_user_1`
FROM `my-project.snowplow.events` AS e
)
