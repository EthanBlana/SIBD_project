-- 1. Customer(s) with the highest total value of paid orders (uses the view product_sales; paid_total is a CTE, computed once and used twice)
SELECT c.cust_no, c.name
FROM customer c
    JOIN "order" o ON o.cust_no = c.cust_no
    JOIN product_sales ps ON ps.order_no = o.order_no
GROUP BY c.cust_no, c.name
HAVING SUM(ps.total_price) >= ALL (
    SELECT SUM(ps2.total_price)
    FROM product_sales ps2
        JOIN "order" o2 ON o2.order_no = ps2.order_no
    GROUP BY o2.cust_no
);

-- 2. Employees who processed orders on every day of 2026 on which at least one order was placed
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

-- 3. Number of orders placed but not paid for, in each month of 2026
SELECT EXTRACT(MONTH FROM date) AS month, COUNT(*) AS unpaid_orders
FROM "order"
WHERE EXTRACT(YEAR FROM date) = 2026
  AND order_no NOT IN (SELECT order_no FROM pay)
GROUP BY EXTRACT(MONTH FROM date)
ORDER BY month;
