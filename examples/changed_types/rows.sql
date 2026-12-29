SELECT
  'e1' AS event_id,
  [STRUCT(7 AS id, 1 AS score, [3, 1, 2] AS tags)] AS contexts_com_acme_user_1_0_0,
  ARRAY<STRUCT<id STRING, score FLOAT64, tags ARRAY<STRING>, `order` BOOL>>[] AS contexts_com_acme_user_1_0_1
UNION ALL
SELECT 'e2', [], [STRUCT('x' AS id, 1.5 AS score, ['q'] AS tags, TRUE AS `order`)]
