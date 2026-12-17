SELECT COUNT(*) AS total,
  COUNTIF(quantity IS NULL) AS missing_quantity,
  COUNTIF(brands IS NULL) AS missing_brand
FROM healthcheck.golden;