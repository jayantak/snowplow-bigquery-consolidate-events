SELECT
  'e1' AS event_id,
  TIMESTAMP '2020-03-01 10:00:00+00' AS collector_tstamp,
  [STRUCT('u1' AS id), STRUCT('u2' AS id), STRUCT('u3' AS id)] AS contexts_com_acme_user_1_0_0,
  ARRAY<STRUCT<id STRING, plan STRING>>[] AS contexts_com_acme_user_1_0_1
UNION ALL
SELECT 'e2', TIMESTAMP '2020-04-01 10:00:00+00', [], [STRUCT('u4' AS id, 'pro' AS plan)]
