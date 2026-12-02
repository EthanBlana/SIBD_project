SELECT c.name, p.price
FROM customer c
JOIN customer_order o
    ON o.email = c.email
   AND o.customer_n = c.customer_n
JOIN contains ct
    ON o.order_number = ct.order_number
JOIN product p
    ON p.sku = ct.sku
WHERE price>50
    AND o.order_date >= '2026-01-01'
    AND o.order_date <  '2027-01-01';

SELECT e.name
FROM employee e
JOIN works_in wi
    ON e.ssn = wi.ssn
JOIN warehouse wa
    ON wa.latitude = wi.latitude
    AND wa.longitude = wi.longitude
JOIN processes pr
    ON e.ssn = pr.employee_ssn
JOIN customer_order co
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

SELECT SUM( ct.quantity * p.price) AS total_sales
FROM contains ct
JOIN product p
    ON ct.sku = p.sku;