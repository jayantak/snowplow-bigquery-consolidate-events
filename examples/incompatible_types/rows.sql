SELECT
  'e1' AS event_id,
  [STRUCT('text' AS extra), STRUCT(CAST(NULL AS STRING) AS extra)] AS contexts_com_acme_user_1_0_0,
  ARRAY<STRUCT<extra STRUCT<kind STRING>>>[] AS contexts_com_acme_user_1_0_1_recovered_9999999
UNION ALL
SELECT 'e2', [], [STRUCT(STRUCT('object' AS kind) AS extra)]
