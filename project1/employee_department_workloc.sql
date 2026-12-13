CREATE TABLE department (
    dep_id INTEGER,
    name VARCHAR(80) NOT NULL,

    PRIMARY KEY (dep_id)
);


CREATE TABLE work_location (
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),
    address VARCHAR(255) NOT NULL,

    PRIMARY KEY (latitude, longitude)

    -- Additional rule:
    -- Every work_location must appear in office,
    -- warehouse, or both.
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
    SKU VARCHAR(80),
    TIN DATE,

    PRIMARY KEY (latitude,longitude,SKU,TIN),

    FOREIGN KEY (latitude,longitude)
        REFERENCES warehouse,

    FOREIGN KEY (SKU,TIN)
        REFERENCES contract
);

CREATE TABLE employee (
    ssn NUMERIC(11),
    tin VARCHAR(20) NOT NULL,
    name VARCHAR(80) NOT NULL,
    date_of_birth DATE NOT NULL,

    PRIMARY KEY (ssn),
    UNIQUE (tin)

    -- Additional rule:
    -- Every employee must appear in works_in.
);


CREATE TABLE works_in (
    ssn NUMERIC(11),
    dep_id INTEGER,
    latitude NUMERIC(8,6),
    longitude NUMERIC(9,6),

    PRIMARY KEY (ssn, dep_id, latitude, longitude),

    FOREIGN KEY (ssn)
        REFERENCES employee (ssn),

    FOREIGN KEY (dep_id)
        REFERENCES department (dep_id),

    FOREIGN KEY (latitude, longitude)
        REFERENCES work_location (latitude, longitude)
);