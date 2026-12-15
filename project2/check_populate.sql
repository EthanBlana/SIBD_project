-- ==========================================================================
-- check_populate.sql - verification of populate.sql (for us, not submitted)
-- Run after schema.sql, ICs.sql and populate.sql.
-- Every "IC check" query must return 0 rows.
-- ==========================================================================

-- Row counts per table
SELECT 'customer'   AS table_name, COUNT(*) FROM customer   UNION ALL
SELECT 'department',               COUNT(*) FROM department UNION ALL
SELECT 'product',                  COUNT(*) FROM product    UNION ALL
SELECT 'supplier',                 COUNT(*) FROM supplier   UNION ALL
SELECT 'employee',                 COUNT(*) FROM employee   UNION ALL
SELECT 'workplace',                COUNT(*) FROM workplace  UNION ALL
SELECT 'office',                   COUNT(*) FROM office     UNION ALL
SELECT 'warehouse',                COUNT(*) FROM warehouse  UNION ALL
SELECT 'works',                    COUNT(*) FROM works      UNION ALL
SELECT 'delivery',                 COUNT(*) FROM delivery   UNION ALL
SELECT 'order',                    COUNT(*) FROM "order"    UNION ALL
SELECT 'sale',                     COUNT(*) FROM sale       UNION ALL
SELECT 'contains',                 COUNT(*) FROM contains   UNION ALL
SELECT 'pay',                      COUNT(*) FROM pay        UNION ALL
SELECT 'process',                  COUNT(*) FROM process;

-- --------------------------------------------------------------------------
-- IC checks (each must return 0 rows)
-- --------------------------------------------------------------------------

-- IC-5: employees under 18 (or without birth date)
SELECT ssn, name, bdate
FROM employee
WHERE bdate IS NULL OR bdate > CURRENT_DATE - INTERVAL '18 years';

-- EXTRA-A: workplaces that are both an office and a warehouse
SELECT address FROM office
INTERSECT
SELECT address FROM warehouse;

-- EXTRA-A: workplaces that are neither an office nor a warehouse
SELECT address FROM workplace
EXCEPT
SELECT address FROM office
EXCEPT
SELECT address FROM warehouse;

-- EXTRA-B: orders without any product
SELECT order_no FROM "order"
EXCEPT
SELECT order_no FROM contains;

-- IC-1: payer must be the customer who placed the order
SELECT p.order_no, p.cust_no AS payer, o.cust_no AS customer
FROM pay p
    JOIN "order" o ON o.order_no = p.order_no
WHERE p.cust_no <> o.cust_no;

-- Employees who do not work anywhere
SELECT ssn FROM employee
EXCEPT
SELECT ssn FROM works;

-- Products without a supplier
SELECT SKU FROM product
EXCEPT
SELECT SKU FROM supplier;

-- Deliveries to an address that is not a warehouse
SELECT address FROM delivery
EXCEPT
SELECT address FROM warehouse;

-- Customers whose city cannot be extracted from the address
SELECT cust_no, address
FROM customer
WHERE COALESCE(substring(address FROM '\d{4}-\d{3} (.+)$'), '') = '';

-- --------------------------------------------------------------------------
-- City extraction (one row per city, several customers each)
-- --------------------------------------------------------------------------
SELECT substring(address FROM '\d{4}-\d{3} (.+)$') AS city, COUNT(*) AS customers
FROM customer
GROUP BY city
ORDER BY city;

-- --------------------------------------------------------------------------
-- Draft queries (compare with the expected answers at the top of populate.sql)
-- --------------------------------------------------------------------------

-- Q1 - expected: customer 7 (Sara Coelho Soares)
WITH paid_total AS (
    SELECT o.cust_no, SUM(c.qty * p.price) AS total
    FROM "order" o
        JOIN pay ON pay.order_no = o.order_no
        JOIN contains c ON c.order_no = o.order_no
        JOIN product p ON p.SKU = c.SKU
    GROUP BY o.cust_no
)
SELECT cust_no, name, total
FROM paid_total JOIN customer USING (cust_no)
WHERE total = (SELECT MAX(total) FROM paid_total);

-- Q2 - expected: Rui Costa, Marta Lopes
SELECT e.name
FROM employee e
    JOIN process pr ON pr.ssn = e.ssn
    JOIN "order" o ON o.order_no = pr.order_no
WHERE EXTRACT(YEAR FROM o.date) = 2026
GROUP BY e.ssn, e.name
HAVING COUNT(DISTINCT o.date) = (
    SELECT COUNT(DISTINCT date)
    FROM "order"
    WHERE EXTRACT(YEAR FROM date) = 2026
);

-- Q3 - expected: 1:1, 2:1, 3:2, 5:1, 7:1, 9:2, 10:1
SELECT EXTRACT(MONTH FROM date) AS month, COUNT(*) AS unpaid_orders
FROM "order"
WHERE EXTRACT(YEAR FROM date) = 2026
  AND order_no NOT IN (SELECT order_no FROM pay)
GROUP BY EXTRACT(MONTH FROM date)
ORDER BY month;

-- Draft of the product_sales view (paid orders only), first 20 rows
SELECT c.SKU                                              AS sku,
       c.order_no,
       c.qty,
       c.qty * p.price                                    AS total_price,
       EXTRACT(YEAR  FROM o.date)                         AS year,
       EXTRACT(MONTH FROM o.date)                         AS month,
       EXTRACT(DAY   FROM o.date)                         AS day_of_month,
       EXTRACT(DOW   FROM o.date)                         AS day_of_week,
       substring(cu.address FROM '\d{4}-\d{3} (.+)$')     AS city
FROM contains c
    JOIN product  p  ON p.SKU       = c.SKU
    JOIN "order"  o  ON o.order_no  = c.order_no
    JOIN pay         ON pay.order_no = o.order_no
    JOIN customer cu ON cu.cust_no  = o.cust_no
ORDER BY c.order_no, c.SKU
LIMIT 20;

-- Payments without a sale (impossible: pay.order_no references sale)
SELECT order_no FROM pay
EXCEPT
SELECT order_no FROM sale;
