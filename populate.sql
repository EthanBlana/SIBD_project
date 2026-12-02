BEGIN;

-- Each customer registers two different payment methods.
INSERT INTO customer (email, customer_n, name, phone, address) VALUES
('ana@gmail.com',   1, 'Ana Silva',   '+351910000001', 'Rua A 1, Porto'),
('bruno@gmail.com', 2, 'Bruno Costa', '+351910000002', 'Rua B 2, Lisboa'),
('carla@gmail.com', 3, 'Carla Sousa', '+351910000003', 'Rua C 3, Faro');


-- Predefined payment catalogue with both specializations.
INSERT INTO payment_method (payment_name, token) VALUES
('Cash',   'demo_cash'),
('Card',   'demo_card'),
('PayPal', 'demo_PayPal');

INSERT INTO physical (payment_name) VALUES
('Cash'),
('Card');

INSERT INTO virtual (payment_name, backup_name) VALUES
('PayPal', 'Card');

INSERT INTO register (email, customer_n, payment_name) VALUES
('ana@gmail.com',   1, 'Card'),
('ana@gmail.com',   1, 'PayPal'),
('bruno@gmail.com', 2, 'Cash'),
('bruno@gmail.com', 2, 'Card'),
('carla@gmail.com', 3, 'Cash'),
('carla@gmail.com', 3, 'PayPal');


-- Prices above, exactly at, and below EUR 50.
-- Different products deliberately share the same name.
INSERT INTO product (sku, description, price, name) VALUES
('P001', 'Mechanical keyboard', 75.00, 'Keyboard Mecha'),
('P002', 'Standard keyboard',   50.00, 'Keyboard Intel 1'),
('P003', 'Wireless mouse',      20.00, 'Mouse');

-- P002 deliberately has no barcode.
INSERT INTO barcoded (sku, ean) VALUES
('P001', '2000000000015'),
('P003', '2000000000039');


INSERT INTO supplier (tin, address, name) VALUES
('500000001', 'Rua D 4, Braga',   'North Supply'),
('500000002', 'Rua E 5, Setubal', 'South Supply');

-- P001 has two suppliers. Every product has a contract.
INSERT INTO contract (sku, tin, date) VALUES
('P001', '500000001', '2025-01-01'),
('P001', '500000002', '2025-02-01'),
('P002', '500000001', '2025-01-01'),
('P003', '500000002', '2025-02-01');


INSERT INTO department (name) VALUES
('Logistics'),
('Sales');

-- Porto is a warehouse, Lisboa is an office, Faro is both.
INSERT INTO work_location (latitude, longitude, address) VALUES
(41.7, -8.5, 'Rua F 6, Porto'),
(38, -9.1, 'Rua G 7, Lisboa'),
(37.01, -7.9, 'Rua H 8, Faro');

INSERT INTO office (latitude, longitude) VALUES
(38, -9.1),
(37.01, -7.9);

INSERT INTO warehouse (latitude, longitude) VALUES
(41.7, -8.5),
(37.01, -7.9);

-- One contract has two destinations.
-- One warehouse receives products under several contracts.
INSERT INTO destination_of (latitude, longitude, sku, tin) VALUES
(41.7, -8.5, 'P001', '500000001'),
(37.01, -7.9, 'P001', '500000001'),
(37.01, -7.9, 'P001', '500000002'),
(41.7, -8.5, 'P002', '500000001'),
(37.01, -7.9, 'P003', '500000002');


INSERT INTO employee (ssn, tin, name, date_of_birth) VALUES
('10000000001', '200000001', 'Rui Martins',    '1990-04-12'),
('10000000002', '200000002', 'Sofia Lopes',    '1992-08-20'),
('10000000003', '200000003', 'Tiago Ferreira', '1988-11-03');

-- Every employee has a department and a location.
-- Rui works only in a warehouse.
-- Sofia works only in an office.
-- Tiago works in both, with assignments in two departments.
INSERT INTO works_in (ssn, name, latitude, longitude) VALUES
('10000000001', 'Logistics', 41.7, -8.5),
('10000000002', 'Sales',     38, -9.1),
('10000000003', 'Logistics', 37.01, -7.9),
('10000000003', 'Sales',     38, -9.1);


-- January, February and a previous-year order test date filters.
INSERT INTO customer_order
    (order_number, order_date, email, customer_n)
VALUES
('O001', '2026-01-10', 'ana@gmail.com',   1),
('O002', '2026-01-20', 'bruno@gmail.com', 2),
('O003', '2026-02-05', 'carla@gmail.com', 3),
('O004', '2025-12-20', 'bruno@gmail.com', 2);

-- Every order has products.
-- Quantities greater than one test the calculation of sale values.
INSERT INTO contains (order_number, sku, quantity) VALUES
('O001', 'P001', 2),
('O001', 'P003', 1),
('O002', 'P002', 1),
('O002', 'P003', 3),
('O003', 'P001', 1),
('O004', 'P001', 1);

-- Several employees process O001.
-- Each employee processes more than one order.
INSERT INTO processes (order_number, employee_ssn) VALUES
('O001', '10000000001'),
('O001', '10000000002'),
('O001', '10000000003'),
('O002', '10000000002'),
('O003', '10000000001'),
('O004', '10000000003');

-- Same-day and later payments.
-- Each payment method is registered to the ordering customer.
-- O003 remains unpaid and has no sale row.
INSERT INTO sale
    (order_number, payment_name, payment_date, order_date)
VALUES
('O001', 'PayPal', '2026-01-10', '2026-01-10'),
('O002', 'Card',   '2026-01-22', '2026-01-20'),
('O004', 'Cash',   '2025-12-21', '2025-12-20');

COMMIT;
