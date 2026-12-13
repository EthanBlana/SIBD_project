-- =====================================================================
-- A. Names of all customers who placed orders containing products
--    priced above 50 EUR in 2026.
-- =====================================================================
SELECT c.name
FROM customer c
JOIN orders o
    ON o.email = c.email
   AND o.customer_n = c.customer_n
JOIN contains ct
    ON o.order_number = ct.order_number
JOIN product p
    ON p.sku = ct.sku
WHERE price>50
    AND o.order_date >= '2026-01-01'
    AND o.order_date <  '2027-01-01';
-- =====================================================================
-- B. Names of all employees who work in warehouses but not in offices
--    and who processed orders in January 2026.
-- =====================================================================
SELECT e.name
FROM employee e
JOIN works_in wi
    ON e.ssn = wi.ssn
JOIN warehouse wa
    ON wa.latitude = wi.latitude
    AND wa.longitude = wi.longitude
JOIN processes pr
    ON e.ssn = pr.employee_ssn
JOIN orders co
    ON co.order_number = pr.order_number
WHERE order_date >= '2026-01-01'
    AND order_date < '2026-02-01'
    AND e.ssn NOT IN (
        SELECT w2.ssn
        FROM works_in w2
            JOIN office ofc
                ON ofc.latitude  = w2.latitude
               AND ofc.longitude = w2.longitude
        );

-- =====================================================================
-- C. Total value of sales.
-- =====================================================================
SELECT SUM(ct.quantity * p.price) AS total_sales
FROM sale s
JOIN contains ct ON ct.order_number = s.order_number
JOIN product p   ON p.sku = ct.sku;