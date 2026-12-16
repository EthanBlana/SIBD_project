-- ==================================================================
-- SIBD Project - Part 2 - ICs.sql
-- Integrity constraints implemented with stored procedures (PL/pgSQL
-- functions) and triggers. Run after schema.sql and before populate.sql.sim
--
-- Required by section 2 of the assignment:
--   IC-1: customers can only pay for the sale of an order they have
--         placed themselves.
--   IC-5: no employee may be under 18 years of age.
--
-- IC-2, IC-3 and IC-4 (unique e-mails, TINs and (lat, long) pairs) do not
-- need procedural extensions: they are UNIQUE constraints in schema.sql.
--
-- Extra rules (not required by section 2, but stated as comments in the
-- schema of Appendix A):
--   EXTRA-A: a workplace is either an office or a warehouse, not both.
--   EXTRA-B: every order appears in contains (has at least one product).
-- They involve two tables that are filled one after the other, so they
-- are checked by DEFERRABLE INITIALLY DEFERRED constraint triggers: the
-- check runs at COMMIT, and the rows of both tables must be inserted in
-- the same transaction.
--
-- "order" is a reserved word, so the table is always written "order".
-- ==================================================================


-- ------------------------------------------------------------------
-- IC-1: customers can only pay for the sale of an order they placed
--
--   * check_payer_is_buyer: a payment (INSERT/UPDATE on pay) must be
--     made by the customer who placed the order.
--   * check_order_customer_change: an order that was already paid
--     cannot be moved to another customer (UPDATE of cust_no on "order").
-- ------------------------------------------------------------------
CREATE OR REPLACE FUNCTION check_payer_is_buyer() RETURNS TRIGGER AS
$$
BEGIN
    IF NEW.cust_no <> (SELECT cust_no FROM "order" WHERE order_no = NEW.order_no) THEN
        RAISE EXCEPTION 'IC-1 violated: customer % did not place order %',
            NEW.cust_no, NEW.order_no;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS pay_payer_is_buyer ON pay;
CREATE TRIGGER pay_payer_is_buyer
    BEFORE INSERT OR UPDATE ON pay
    FOR EACH ROW EXECUTE FUNCTION check_payer_is_buyer();


CREATE OR REPLACE FUNCTION check_order_customer_change() RETURNS TRIGGER AS
$$
BEGIN
    IF EXISTS (SELECT 1 FROM pay
               WHERE order_no = NEW.order_no AND cust_no <> NEW.cust_no) THEN
        RAISE EXCEPTION 'IC-1 violated: order % was already paid by another customer',
            NEW.order_no;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS order_customer_change ON "order";
CREATE TRIGGER order_customer_change
    BEFORE UPDATE OF cust_no ON "order"
    FOR EACH ROW EXECUTE FUNCTION check_order_customer_change();


-- ------------------------------------------------------------------
-- IC-5: no employee may be under 18 years of age
--
-- bdate has no NOT NULL in the schema of Appendix A. A comparison with
-- NULL is never true, so without the IS NULL test an employee with an
-- unknown birth date would pass the check. It is rejected explicitly.
-- ------------------------------------------------------------------
CREATE OR REPLACE FUNCTION check_employee_age() RETURNS TRIGGER AS
$$
BEGIN
    IF NEW.bdate IS NULL THEN
        RAISE EXCEPTION 'IC-5 violated: employee % has no birth date, age cannot be checked',
            NEW.ssn;
    END IF;
    IF NEW.bdate > CURRENT_DATE - INTERVAL '18 years' THEN
        RAISE EXCEPTION 'IC-5 violated: employee % (born %) is under 18',
            NEW.ssn, NEW.bdate;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS employee_age_trigger ON employee;
CREATE TRIGGER employee_age_trigger
    BEFORE INSERT OR UPDATE OF bdate ON employee
    FOR EACH ROW EXECUTE FUNCTION check_employee_age();


-- ------------------------------------------------------------------
-- EXTRA-A: a workplace is either an office or a warehouse (exactly one)
--
-- Two trigger functions, one per version of the row:
--   * check_new_workplace_type: checks NEW.address (fired by INSERT/UPDATE)
--   * check_old_workplace_type: checks OLD.address (fired by DELETE/UPDATE)
-- An UPDATE fires both, so both the old and the new address are checked.
-- ------------------------------------------------------------------
CREATE OR REPLACE FUNCTION check_new_workplace_type() RETURNS TRIGGER AS
$$
DECLARE
    n_types INTEGER;
BEGIN
    SELECT (SELECT COUNT(*) FROM office    WHERE address = NEW.address)
         + (SELECT COUNT(*) FROM warehouse WHERE address = NEW.address)
    INTO n_types;

    IF EXISTS (SELECT 1 FROM workplace WHERE address = NEW.address) AND n_types <> 1 THEN
        RAISE EXCEPTION 'EXTRA-A violated: workplace "%" is in % of office/warehouse (must be exactly 1)',
            NEW.address, n_types;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION check_old_workplace_type() RETURNS TRIGGER AS
$$
DECLARE
    n_types INTEGER;
BEGIN
    SELECT (SELECT COUNT(*) FROM office    WHERE address = OLD.address)
         + (SELECT COUNT(*) FROM warehouse WHERE address = OLD.address)
    INTO n_types;

    -- if the workplace itself was deleted, there is nothing left to check
    IF EXISTS (SELECT 1 FROM workplace WHERE address = OLD.address) AND n_types <> 1 THEN
        RAISE EXCEPTION 'EXTRA-A violated: workplace "%" is in % of office/warehouse (must be exactly 1)',
            OLD.address, n_types;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- new workplace: it must have exactly one type
DROP TRIGGER IF EXISTS workplace_new_type ON workplace;
CREATE CONSTRAINT TRIGGER workplace_new_type      -- constraint trigger: the only kind of trigger that can be deferred
    AFTER INSERT OR UPDATE ON workplace
    DEFERRABLE INITIALLY DEFERRED                 -- checked at COMMIT, not after each statement
    FOR EACH ROW EXECUTE FUNCTION check_new_workplace_type();

-- office added (or moved to another address): that workplace must not also be a warehouse
DROP TRIGGER IF EXISTS office_new_type ON office;
CREATE CONSTRAINT TRIGGER office_new_type
    AFTER INSERT OR UPDATE ON office
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION check_new_workplace_type();

-- office removed (or moved): the old workplace must still have a type
DROP TRIGGER IF EXISTS office_old_type ON office;
CREATE CONSTRAINT TRIGGER office_old_type
    AFTER DELETE OR UPDATE ON office
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION check_old_workplace_type();

-- warehouse added (or moved): that workplace must not also be an office
DROP TRIGGER IF EXISTS warehouse_new_type ON warehouse;
CREATE CONSTRAINT TRIGGER warehouse_new_type
    AFTER INSERT OR UPDATE ON warehouse
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION check_new_workplace_type();

-- warehouse removed (or moved): the old workplace must still have a type
DROP TRIGGER IF EXISTS warehouse_old_type ON warehouse;
CREATE CONSTRAINT TRIGGER warehouse_old_type
    AFTER DELETE OR UPDATE ON warehouse
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION check_old_workplace_type();


-- ------------------------------------------------------------------
-- EXTRA-B: every order contains at least one product
--
--   * check_new_order_products: a new order (NEW.order_no) must have a line
--   * check_old_order_products: an order that lost a line (OLD.order_no)
--                               must still have at least one
-- ------------------------------------------------------------------
CREATE OR REPLACE FUNCTION check_new_order_products() RETURNS TRIGGER AS
$$
BEGIN
    -- the check runs at COMMIT: the order may have been deleted meanwhile
    IF EXISTS (SELECT 1 FROM "order" WHERE order_no = NEW.order_no)
       AND NOT EXISTS (SELECT 1 FROM contains WHERE order_no = NEW.order_no) THEN
        RAISE EXCEPTION 'EXTRA-B violated: order % does not contain any product', NEW.order_no;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION check_old_order_products() RETURNS TRIGGER AS
$$
BEGIN
    -- if the order itself was deleted, there is nothing left to check
    IF EXISTS (SELECT 1 FROM "order" WHERE order_no = OLD.order_no)
       AND NOT EXISTS (SELECT 1 FROM contains WHERE order_no = OLD.order_no) THEN
        RAISE EXCEPTION 'EXTRA-B violated: order % does not contain any product', OLD.order_no;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- new order: it must have at least one line in contains
DROP TRIGGER IF EXISTS order_new_products ON "order";
CREATE CONSTRAINT TRIGGER order_new_products
    AFTER INSERT OR UPDATE OF order_no ON "order"
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION check_new_order_products();

-- order line removed or moved to another order: the old order must keep one
DROP TRIGGER IF EXISTS contains_old_products ON contains;
CREATE CONSTRAINT TRIGGER contains_old_products
    AFTER DELETE OR UPDATE OF order_no ON contains
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION check_old_order_products();
