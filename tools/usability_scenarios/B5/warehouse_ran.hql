CREATE TABLE shop.sales_2026 (order_id BIGINT, store STRING, sale_date STRING, amount DOUBLE, status STRING);
INSERT INTO TABLE shop.sales_2026
SELECT 1001 AS order_id, 'Leeds' AS store, '2026-11-02' AS sale_date, 120.5 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1002 AS order_id, 'Dover' AS store, '2026-11-02' AS sale_date, 80 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1003 AS order_id, 'Bath' AS store, '2026-11-03' AS sale_date, 45.25 AS amount, 'REFUNDED' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1004 AS order_id, 'York' AS store, '2026-11-04' AS sale_date, 60 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1005 AS order_id, 'Hove' AS store, '2026-11-05' AS sale_date, 210 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1006 AS order_id, 'Leeds' AS store, '2026-11-06' AS sale_date, 15.75 AS amount, 'CANCELLED' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1007 AS order_id, 'Bath' AS store, '2026-11-07' AS sale_date, 99.5 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1008 AS order_id, 'Dover' AS store, '2026-11-09' AS sale_date, 35 AS amount, 'REFUNDED' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1009 AS order_id, 'York' AS store, '2026-11-10' AS sale_date, 72.25 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1010 AS order_id, 'Bath' AS store, '2026-11-11' AS sale_date, 140 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1011 AS order_id, 'Leeds' AS store, '2026-11-12' AS sale_date, 88 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1012 AS order_id, 'Hove' AS store, '2026-11-13' AS sale_date, 51.5 AS amount, 'CANCELLED' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1013 AS order_id, 'Dover' AS store, '2026-11-14' AS sale_date, 64.75 AS amount, 'PAID' AS status FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 1014 AS order_id, 'York' AS store, '2026-11-16' AS sale_date, 30 AS amount, 'REFUNDED' AS status FROM ops.jobs WHERE job_id = 1;

CREATE TABLE shop.store_list (store STRING, region STRING, opened STRING);
INSERT INTO TABLE shop.store_list
SELECT 'Leeds' AS store, 'North' AS region, '2019-04-01' AS opened FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 'York' AS store, 'North' AS region, '2021-06-15' AS opened FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 'Dover' AS store, 'South' AS region, '2018-02-20' AS opened FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 'Hove' AS store, 'South' AS region, '2022-09-05' AS opened FROM ops.jobs WHERE job_id = 1
UNION ALL
SELECT 'Bath' AS store, 'West' AS region, '2020-01-10' AS opened FROM ops.jobs WHERE job_id = 1;
