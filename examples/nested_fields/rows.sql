SELECT
  'e1' AS event_id,
  [
    STRUCT(STRUCT('Oslo' AS city) AS address),
    STRUCT(CAST(NULL AS STRUCT<city STRING>) AS address)
  ] AS contexts_com_acme_user_1_0_0,
  ARRAY<STRUCT<address STRUCT<city STRING, postcode STRING>, devices ARRAY<STRUCT<model STRING>>>>[]
    AS contexts_com_acme_user_1_0_1
UNION ALL
SELECT
  'e2',
  [],
  [STRUCT(
    STRUCT('Rome' AS city, '00100' AS postcode) AS address,
    [STRUCT('phone' AS model), STRUCT('tablet' AS model)] AS devices
  )]
