DROP TABLE IF EXISTS customer       CASCADE;
DROP TABLE IF EXISTS orders         CASCADE;
DROP TABLE IF EXISTS payment_method CASCADE;
DROP TABLE IF EXISTS physical       CASCADE;
DROP TABLE IF EXISTS virtual        CASCADE;
DROP TABLE IF EXISTS register       CASCADE;


CREATE TABLE customer (
    email      VARCHAR(254) NOT NULL,
    customer_n INTEGER      NOT NULL,
    name       VARCHAR(80) NOT NULL,
    phone      VARCHAR(15)  NOT NULL,
    address    VARCHAR(255) NOT NULL,

    PRIMARY KEY (email, customer_n),
    UNIQUE (customer_n),

    CHECK (customer_n > 0),
    CHECK (email LIKE '%_@_%._%'),
    CHECK (phone ~ '^\+?[0-9 ]+$')

    -- IC: System operators cannot view a customer's name.
    -- IC: Every customer must have more than one payment method.
);


-- places: implemented by the FK (email, customer_n) in orders
CREATE TABLE orders (
    order_number INTEGER      NOT NULL,
    order_date   DATE         NOT NULL,
    email        VARCHAR(254) NOT NULL,
    customer_n   INTEGER      NOT NULL,

    PRIMARY KEY (order_number),
    FOREIGN KEY (email, customer_n) REFERENCES customer (email, customer_n),

    CHECK (order_number > 0)

    -- IC: Every order must contain at least one product.
);


CREATE TABLE payment_method (
    name  VARCHAR(120)  NOT NULL,
    token VARCHAR(80) NOT NULL,

    PRIMARY KEY (name)

    -- IC: Every payment method is either physical or virtual, never both.
);


CREATE TABLE physical (
    name VARCHAR(120) NOT NULL,

    PRIMARY KEY (name),
    FOREIGN KEY (name) REFERENCES payment_method (name)
);


-- backup: implemented by the FK backup_name in virtual
CREATE TABLE virtual (
    name        VARCHAR(120) NOT NULL,
    backup_name VARCHAR(120) NOT NULL,

    PRIMARY KEY (name),
    FOREIGN KEY (name)        REFERENCES payment_method (name),
    FOREIGN KEY (backup_name) REFERENCES payment_method (name),

    CHECK (backup_name <> name)
);


CREATE TABLE register (
    email       VARCHAR(254) NOT NULL,
    customer_n  INTEGER      NOT NULL,
    method_name VARCHAR(120)  NOT NULL,

    PRIMARY KEY (email, customer_n, method_name),
    FOREIGN KEY (email, customer_n) REFERENCES customer (email, customer_n),
    FOREIGN KEY (method_name)       REFERENCES payment_method (name)
);

CREATE TABLE product(
    sku VARCHAR(80),
    description TEXT NOT NULL,
    price NUMERIC(16,4) NOT NULL,
    name VARCHAR(120) NOT NULL,
    PRIMARY KEY (sku)
    -- A product must appear at least once in the table 'contract'
);

CREATE TABLE barcoded(
    sku VARCHAR(25),
    ean CHAR(13) NOT NULL,
    PRIMARY KEY (sku),
    FOREIGN KEY (sku) REFERENCES product(sku)
);

CREATE TABLE supplier(
    tin VARCHAR(20),
    address VARCHAR(255) NOT NULL,
    name VARCHAR(200) NOT NULL,
    PRIMARY KEY (tin)
);

CREATE TABLE contract(
    sku VARCHAR(25),
    tin VARCHAR(20),
    date DATE NOT NULL,
    PRIMARY KEY (sku,tin),
    FOREIGN KEY (sku) REFERENCES product(sku),
    FOREIGN KEY (tin) REFERENCES supplier(tin)
);