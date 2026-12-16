-- ==================================================================
-- SIBD Project - Part 2 - schema.sql
-- Schema of Appendix A (updated version of the assignment), with
-- only two corrections so that the script runs in PostgreSQL:
--   1. table "order": the line 'cust_no REFERENCES customer(cust_no)'
--      is not valid SQL; it is written as a FOREIGN KEY clause.
--   2. 'DROP TABLE IF EXISTS sale' was missing, so a second run of
--      the script failed because table sale already existed.
--
-- "order" is a reserved word in SQL, so the table name must always be
-- written between double quotes: SELECT * FROM "order";
--
-- Integrity constraints of the diagram:
--   IC-1 (payer = customer who placed the order) -> ICs.sql (trigger)
--   IC-2 (e-mails are unique)                    -> UNIQUE on customer.email
--   IC-3 (TINs are unique)                       -> UNIQUE on employee.TIN
--   IC-4 ((lat, long) pairs are unique)          -> UNIQUE on workplace
--   IC-5 (no employee under 18)                  -> ICs.sql (trigger)
--   IC-6 (workplace is office or warehouse)      -> ICs.sql (deferred trigger)
--   IC-7 (every order has at least one product)  -> ICs.sql (deferred trigger)
-- ==================================================================

DROP TABLE IF EXISTS customer CASCADE;
DROP TABLE IF EXISTS "order" CASCADE;
DROP TABLE IF EXISTS sale CASCADE;
DROP TABLE IF EXISTS pay CASCADE;
DROP TABLE IF EXISTS employee CASCADE;
DROP TABLE IF EXISTS process CASCADE;
DROP TABLE IF EXISTS department CASCADE;
DROP TABLE IF EXISTS workplace CASCADE;
DROP TABLE IF EXISTS works CASCADE;
DROP TABLE IF EXISTS office CASCADE;
DROP TABLE IF EXISTS warehouse CASCADE;
DROP TABLE IF EXISTS product CASCADE;
DROP TABLE IF EXISTS contains CASCADE;
DROP TABLE IF EXISTS supplier CASCADE;
DROP TABLE IF EXISTS delivery CASCADE;

CREATE TABLE customer (
    cust_no INTEGER PRIMARY KEY,
    name VARCHAR(80) NOT NULL,
    email VARCHAR(254) UNIQUE NOT NULL,     -- IC-2
    phone VARCHAR(15),
    address VARCHAR(255)
);

CREATE TABLE "order" (
    order_no INTEGER PRIMARY KEY,
    cust_no INTEGER NOT NULL,
    date DATE NOT NULL,
    FOREIGN KEY (cust_no) REFERENCES customer(cust_no)
    -- order_no must exist in contains
);

CREATE TABLE sale (
    order_no INTEGER PRIMARY KEY,
    FOREIGN KEY (order_no) REFERENCES "order" (order_no)
);

CREATE TABLE pay (
    order_no INTEGER PRIMARY KEY,
    cust_no INTEGER NOT NULL,

    FOREIGN KEY (order_no) REFERENCES sale(order_no),
    FOREIGN KEY (cust_no) REFERENCES customer(cust_no)
    -- IC-1: cust_no must be the customer who placed the order (ICs.sql)
);

CREATE TABLE employee (
    ssn VARCHAR(20) PRIMARY KEY,
    TIN VARCHAR(20) UNIQUE NOT NULL,        -- IC-3
    bdate DATE,
    name VARCHAR NOT NULL
    -- age must be >=18                        IC-5 (ICs.sql)
);

CREATE TABLE process (
    ssn VARCHAR(20) REFERENCES employee,
    order_no INTEGER REFERENCES "order",
    PRIMARY KEY (ssn, order_no)
);

CREATE TABLE department (
    name VARCHAR PRIMARY KEY
);

CREATE TABLE workplace (
    address VARCHAR PRIMARY KEY,
    lat NUMERIC(8, 6) NOT NULL,
    long NUMERIC(9, 6) NOT NULL,
    UNIQUE(lat, long)                       -- IC-4
    -- address must be either in warehouse or office
    -- address cannot be both in warehouse and office simultaneously
);

CREATE TABLE office (
    address VARCHAR(255) PRIMARY KEY REFERENCES workplace
);

CREATE TABLE warehouse (
    address VARCHAR(255) PRIMARY KEY REFERENCES workplace
);

CREATE TABLE works (
    ssn VARCHAR(20) REFERENCES employee,
    name VARCHAR(200) REFERENCES department,
    address VARCHAR(255) REFERENCES workplace,
    PRIMARY KEY (ssn, name, address)
);

CREATE TABLE product (
    SKU VARCHAR(25) PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    description VARCHAR,
    price NUMERIC(10, 2) NOT NULL,
    ean NUMERIC(13) UNIQUE
);

CREATE TABLE contains (
    order_no INTEGER REFERENCES "order",
    SKU VARCHAR(25) REFERENCES product,
    qty INTEGER,
    PRIMARY KEY (order_no, SKU)
);

CREATE TABLE supplier (
    TIN VARCHAR(20) PRIMARY KEY,
    name VARCHAR(200),
    address VARCHAR(255),
    SKU VARCHAR(25) REFERENCES product,
    date DATE
);

CREATE TABLE delivery (
    address VARCHAR(255) REFERENCES warehouse,
    TIN VARCHAR(20) REFERENCES supplier,
    PRIMARY KEY (address, TIN)
);
