#!/usr/bin/python3
# ==================================================================
# connection to the PostgreSQL database 
#
# Imported by every .cgi script:
#     import db
#     connection = db.connect()
#
# Same pattern as the course (W05, "Creating a Connection"):
# a DSN string built from the credentials, given to psycopg2.connect().
# ==================================================================
import psycopg2

# --- Credentials: replace with your own IST data --------------------
IST_ID   = 'ist1XXXXXX'              # your IST username
PASSWORD = 'your_db_password'        # your database password
HOST     = 'db.tecnico.ulisboa.pt'
PORT     = 5432
DB_NAME  = IST_ID                    # at IST, the database has the same name as the user

DSN = 'host={} port={} user={} password={} dbname={}'.format(
    HOST, PORT, IST_ID, PASSWORD, DB_NAME)


def connect():
    """Open a new connection to the database.

    autocommit is False, so nothing is saved until the script calls
    connection.commit(); on error it calls connection.rollback().
    This lets us group related statements in one transaction.
    """
    connection = psycopg2.connect(DSN)
    connection.autocommit = False
    return connection