CREATE OR REPLACE VIEW `my-project.snowplow.consolidated_events` AS (
SELECT
  e.`event_id`,
  ARRAY_CONCAT(
    ARRAY(
      SELECT AS STRUCT
        IF(item_0.`address` IS NULL, NULL, STRUCT(
          item_0.`address`.`city` AS `city`,
          CAST(NULL AS STRING) AS `postcode`
        )) AS `address`,
        ARRAY<STRUCT<`model` STRING>>[] AS `devices`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_0`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    ),
    ARRAY(
      SELECT AS STRUCT
        item_0.`address` AS `address`,
        item_0.`devices` AS `devices`
      FROM UNNEST(e.`contexts_com_acme_user_1_0_1`) AS item_0 WITH OFFSET AS item_0_offset
      ORDER BY item_0_offset
    )
  ) AS `contexts_com_acme_user_1`
FROM `my-project.snowplow.events` AS e
)
