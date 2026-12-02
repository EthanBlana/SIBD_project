SELECT c.name
FROM customer c
    JOIN customer_order co
            ON (c.email,c.customer_n) = (co.email,co.customer_n)
    JOIN contains cont
    ON cont.order_number = co.order_number
    JOIN product p
    ON p.sku = cont.sku
WHERE p.price > 50;

SELECT e.name
FROM employee e
    JOIN works_in wi
    ON wi.ssn = e.ssn
    JOIN department d
        ON
