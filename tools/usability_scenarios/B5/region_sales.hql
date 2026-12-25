-- Made by SQL Builder.
SELECT
  j.Region,
  SUM(s.amount) AS total_sales
FROM sales_2026 AS s
LEFT JOIN store_list AS j
  ON s.Store = j.Store
WHERE
  s.Status = 'PAID'
GROUP BY
  j.Region;
