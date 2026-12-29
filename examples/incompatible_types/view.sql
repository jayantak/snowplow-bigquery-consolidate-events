CREATE OR REPLACE VIEW `my-project.snowplow.consolidated_events` AS (
SELECT
  e.`event_id`,
  ARRAY_CONCAT(
    ARRAY(
      SELECT AS STRUCT
        IF(item_0.`extra` IS NULL, NULL, TO_JSON(item_0.`extra`)) AS `extra`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_0`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    ),
    ARRAY(
      SELECT AS STRUCT
        IF(item_0.`extra` IS NULL, NULL, TO_JSON(item_0.`extra`)) AS `extra`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_1_recovered_9999999`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    )
  ) AS `contexts_com_acme_user_1`
FROM `my-project.snowplow.events` AS e
)
