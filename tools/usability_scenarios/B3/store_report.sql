-- Paid orders and people of each store. Ask Priya before you change it.
WITH paid AS (
  SELECT store_id, SUM(amount) AS sales, COUNT(*) AS orders
  FROM shop.orders
  WHERE status = 'PAID' AND order_day >= '2026-09-01'
  GROUP BY store_id
),
staffed AS (
  SELECT store_id, COUNT(*) AS people
  FROM shop.staff
  WHERE left_day IS NULL
  GROUP BY store_id
)
SELECT paid.store_id, paid.sales, paid.orders, staffed.people
FROM paid
JOIN staffed ON paid.store_id = staffed.store_id
