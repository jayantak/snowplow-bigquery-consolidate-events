SELECT
  'e1' AS event_id,
  STRUCT(1 AS x) AS unstruct_event_com_acme_click_1_0_0,
  CAST(NULL AS STRUCT<x INT64, y INT64>) AS unstruct_event_com_acme_click_1_0_1
UNION ALL
SELECT 'e2', NULL, STRUCT(2 AS x, 3 AS y)
UNION ALL
SELECT 'e3', NULL, NULL
