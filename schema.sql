DROP TABLE IF EXISTS customer       CASCADE;
DROP TABLE IF EXISTS customer_order CASCADE;
DROP TABLE IF EXISTS product        CASCADE;
DROP TABLE IF EXISTS barcoded       CASCADE;
DROP TABLE IF EXISTS contains       CASCADE;
DROP TABLE IF EXISTS supplier       CASCADE;
DROP TABLE IF EXISTS contract       CASCADE;
DROP TABLE IF EXISTS payment_method CASCADE;
DROP TABLE IF EXISTS physical       CASCADE;
DROP TABLE IF EXISTS virtual        CASCADE;
DROP TABLE IF EXISTS register       CASCADE;
DROP TABLE IF EXISTS sale           CASCADE;
DROP TABLE IF EXISTS department     CASCADE;
DROP TABLE IF EXISTS work_location  CASCADE;
DROP TABLE IF EXISTS office         CASCADE;
DROP TABLE IF EXISTS warehouse      CASCADE;
DROP TABLE IF EXISTS destination_of CASCADE;
DROP TABLE IF EXISTS employee       CASCADE;
DROP TABLE IF EXISTS processes      CASCADE;
DROP TABLE IF EXISTS works_in       CASCADE;

CREATE TABLE customer (
    email      VARCHAR(254),
    customer_n INTEGER,
    name       VARCHAR(80) NOT NULL,
    phone      VARCHAR(15)  NOT NULL,
    address    VARCHAR(255) NOT NULL,

    PRIMARY KEY (email, customer_n),
    -- IC006
    UNIQUE (customer_n)

    -- Every (email, customer_n) of 'customer' must appear at least twice in the table 'register'.
);

-- places: implemented by the FK (email, customer_n) in customer_order
CREATE TABLE customer_order (

    order_number VARCHAR(80),
    order_date   DATE         NOT NULL,
    email        VARCHAR(254) NOT NULL,
    customer_n   INTEGER      NOT NULL,

    PRIMARY KEY (order_number),

    FOREIGN KEY (email, customer_n)
        REFERENCES customer (email, customer_n),

    -- allows for IC004 to be implemented in sale table
    UNIQUE (order_number, order_date)

    -- IC: A customer_order must appear at least once in the table 'processes'.
    -- IC: A customer_order must appear at least once in the table 'contains'
);

CREATE TABLE product(

    sku VARCHAR(80),
    description TEXT NOT NULL,
    price NUMERIC(16,4) NOT NULL,
    name VARCHAR(80) NOT NULL,

    PRIMARY KEY (sku)
    -- IC: A product must appear at least once in the table 'contract'
);

CREATE TABLE barcoded(
    sku VARCHAR(80),
    ean CHAR(13) NOT NULL,

    PRIMARY KEY (sku),

    FOREIGN KEY (sku)
        REFERENCES product(sku)
);

CREATE TABLE contains(
    order_number    VARCHAR(80),
    sku             VARCHAR(25),
    quantity        NUMERIC(16,4) NOT NULL,

    PRIMARY KEY (order_number,sku),

    FOREIGN KEY (order_number)
        REFERENCES customer_order(order_number),
        
    FOREIGN KEY (sku)
        REFERENCES product(sku),

    -- IC007
    CHECK ( quantity > 0 )
);

CREATE TABLE supplier(

    tin VARCHAR(20),
    address VARCHAR(255) NOT NULL,
    name VARCHAR(200) NOT NULL,

    PRIMARY KEY (tin)
);

CREATE TABLE contract(

    sku VARCHAR(80),
    tin VARCHAR(20),
    date DATE NOT NULL,

    PRIMARY KEY (sku,tin),

    FOREIGN KEY (sku)
        REFERENCES product(sku),

    FOREIGN KEY (tin)
        REFERENCES supplier(tin)
);


CREATE TABLE payment_method (
    payment_name  VARCHAR(50),
    token VARCHAR(255) NOT NULL,

    PRIMARY KEY (payment_name)

    -- IC: Every payment_name of 'payment_method' must appear in the table 'physical' or in the table 'virtual'.
    -- IC: No payment_name can appear in both the table 'physical' and the table 'virtual'.
);


CREATE TABLE physical (

    payment_name VARCHAR(50),

    PRIMARY KEY (payment_name),

    FOREIGN KEY (payment_name)
        REFERENCES payment_method (payment_name)

);

-- backup: implemented by the FK backup_name in virtual
CREATE TABLE virtual (

    payment_name        VARCHAR(50),
    backup_name VARCHAR(50) NOT NULL,

    PRIMARY KEY (payment_name),

    FOREIGN KEY (payment_name)
        REFERENCES payment_method (payment_name),

    FOREIGN KEY (backup_name)
        REFERENCES payment_method (payment_name),

    -- IC003
    CHECK (backup_name <> payment_name)

);


CREATE TABLE register (
    email       VARCHAR(254),
    customer_n  INTEGER,
    payment_name VARCHAR(50),

    PRIMARY KEY (email, customer_n, payment_name),

    FOREIGN KEY (email, customer_n)
        REFERENCES customer (email, customer_n),

    FOREIGN KEY (payment_name)
        REFERENCES payment_method (payment_name)
);

CREATE TABLE sale (
    order_number VARCHAR(80),
    payment_name  VARCHAR(50) NOT NULL,
    payment_date DATE        NOT NULL,
    order_date DATE NOT NULL,

    PRIMARY KEY (order_number),

    FOREIGN KEY (order_number, order_date)
        REFERENCES customer_order (order_number, order_date),

    FOREIGN KEY (payment_name)
        REFERENCES payment_method (payment_name),

    CHECK (payment_date >= order_date)

    -- IC: The payment method must be registered by the customer who placed the customer_order.
    -- IC: The payment date must be on or after the customer_order date.
);

CREATE TABLE department (
    name VARCHAR(80),

    PRIMARY KEY (name)
);


CREATE TABLE work_location (
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),
    address VARCHAR(255) NOT NULL,

    PRIMARY KEY (latitude, longitude)

    --- IC: Every (latitude, longitude) of 'work_location' must appear in the table 'office',
    --     in the table 'warehouse', or in both.
);

CREATE TABLE office (
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),

    PRIMARY KEY (latitude, longitude),

    FOREIGN KEY (latitude, longitude)
        REFERENCES work_location (latitude, longitude)
);

CREATE TABLE warehouse (
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),

    PRIMARY KEY (latitude, longitude),

    FOREIGN KEY (latitude, longitude)
        REFERENCES work_location (latitude, longitude)
);

CREATE TABLE destination_of (
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),
    sku VARCHAR(80),
    tin VARCHAR(20),

    PRIMARY KEY (latitude,longitude,sku,tin),

    FOREIGN KEY (latitude,longitude)
        REFERENCES warehouse,

    FOREIGN KEY (sku,tin)
        REFERENCES contract
);


CREATE TABLE employee (
    ssn VARCHAR(80),
    tin VARCHAR(20) NOT NULL,
    name VARCHAR(80) NOT NULL,
    date_of_birth DATE NOT NULL,

    PRIMARY KEY (ssn),
    UNIQUE (tin)

    -- IC: Every ssn of 'employee' must appear at least once in the table 'works_in'.
);

CREATE TABLE processes (

    order_number VARCHAR(80),
    employee_ssn VARCHAR(80),

    PRIMARY KEY (order_number, employee_ssn),

    FOREIGN KEY (order_number)
        REFERENCES customer_order (order_number),

    FOREIGN KEY (employee_ssn)
        REFERENCES employee (ssn)
);

CREATE TABLE works_in (

    ssn VARCHAR(80),
    name VARCHAR(80),
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),

    PRIMARY KEY (ssn, name, latitude, longitude),

    FOREIGN KEY (ssn)
        REFERENCES employee (ssn),

    FOREIGN KEY (name)
        REFERENCES department (name),

    FOREIGN KEY (latitude, longitude)
        REFERENCES work_location (latitude, longitude)
);