-- Made with SQL Builder 9.0.
-- It gives total_sales for each Region, from sales_2026 joined with store_list on Store, where Status = PAID.
-- It reads sales_2026 (tried on 14 rows of Sales 2026.csv) and store_list (tried on 5 rows of Store list.csv).
-- Check first: no database was given for sales_2026 and store_list. If your query tool can't find a table, write its database and a dot before its name.
-- Next: run it in your query tool. To change it, open this file at Read SQL in SQL Builder. To save its rows as a table, give it to the person with the whole Toolbox.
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
