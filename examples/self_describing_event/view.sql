CREATE OR REPLACE VIEW `my-project.snowplow.consolidated_events` AS (
SELECT
  e.`event_id`,
  COALESCE(
    IF(e.`unstruct_event_com_acme_click_1_0_0` IS NULL, NULL, STRUCT(
      e.`unstruct_event_com_acme_click_1_0_0`.`x` AS `x`,
      CAST(NULL AS INT64) AS `y`
    )),
    e.`unstruct_event_com_acme_click_1_0_1`
  ) AS `unstruct_event_com_acme_click_1`
FROM `my-project.snowplow.events` AS e
)
