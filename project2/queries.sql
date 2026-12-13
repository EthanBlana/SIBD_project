-- 1. Customer(s) with the highest total value of paid orders
WITH paid_total AS (
    SELECT o.cust_no, SUM(c.qty * p.price) AS total
    FROM orders o
        JOIN pay ON pay.order_no = o.order_no
        JOIN contains c ON c.order_no = o.order_no
        JOIN product p ON p.SKU = c.SKU
    GROUP BY o.cust_no
)
SELECT cust_no, name
FROM paid_total JOIN customer USING (cust_no)
WHERE total = (SELECT MAX(total) FROM paid_total);

-- 2. Employees who processed orders on every day of 2026 on which at least one order was placed
SELECT e.name
FROM employee e
    JOIN process pr ON pr.ssn = e.ssn
    JOIN orders o ON o.order_no = pr.order_no
WHERE EXTRACT(YEAR FROM o.date) = 2026
GROUP BY e.ssn, e.name
HAVING COUNT(DISTINCT o.date) = (
    SELECT COUNT(DISTINCT date)
    FROM orders
    WHERE EXTRACT(YEAR FROM date) = 2026
);

-- 3. Number of orders placed but not paid for, in each month of 2026
SELECT EXTRACT(MONTH FROM date) AS month, COUNT(*) AS unpaid_orders
FROM orders
WHERE EXTRACT(YEAR FROM date) = 2026
  AND order_no NOT IN (SELECT order_no FROM pay)
GROUP BY EXTRACT(MONTH FROM date)
ORDER BY month;
