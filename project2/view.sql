DROP VIEW IF EXISTS product_sales;

CREATE VIEW product_sales AS
SELECT c.SKU                                           AS sku,
       c.order_no                                      AS order_no,
       c.qty                                           AS qty,
       c.qty * p.price                                 AS total_price,
       EXTRACT(YEAR   FROM o.date)                     AS year,
       EXTRACT(MONTH  FROM o.date)                     AS month,
       EXTRACT(DAY    FROM o.date)                     AS day_of_month,

       --The number of the dans in the week (exemple: 1 for Monday, 2 for Tuesday,...)
       EXTRACT(ISODOW FROM o.date)                     AS day_of_week,

       --The regex SUBSTRING is a PostgreSQL extension rather than standard SQL. 
       --It finds the Portuguese postal code (4 digits, a dash, 3 digits) and returns everything after it as the city,
       --so 'Rua Augusta 25, 1100-048 Lisboa' gives 'Lisboa'.
       substring(cu.address FROM '\d{4}-\d{3} (.+)$')  AS city
FROM contains c
    JOIN product  p   ON p.SKU        = c.SKU
    JOIN orders   o   ON o.order_no   = c.order_no
    JOIN pay      pa  ON pa.order_no  = o.order_no        -- only paid orders
    JOIN customer cu  ON cu.cust_no   = o.cust_no;