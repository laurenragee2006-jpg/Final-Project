"""
db_manager.py — Opens database connections, runs transactions, and creates
the SwollenHippo CRM database on first launch.

Every other module talks to SQLite through the three functions here:

    getConnection()       -> open a connection with foreign keys turned ON
    runTransaction()      -> "all or nothing" block: commit on success,
                             roll back on any error, always close
    initializeDatabase()  -> create any missing tables/indexes/triggers
                             (safe to run on every launch; never wipes data)

Each function takes an optional strDatabasePath. The app leaves it empty to
use the real database from config.py; the tests pass a temporary file path so
real data is never touched.
"""

import logging
import os
import sqlite3
from contextlib import contextmanager

import config
from database import schema

# A named logger lets main.py send technical error details to
# data/crm_errors.log without showing them to employees.
objLogger = logging.getLogger(__name__)


def resolveDatabasePath(strDatabasePath=None):
    """Return the path to use: the one given, or the app's default from config.py."""
    if strDatabasePath:
        return strDatabasePath
    return config.strDatabasePath


def getConnection(strDatabasePath=None):
    """
    Open and return a new SQLite connection that is ready to use.

    What this sets up:
      * Creates the data/ folder if it does not exist yet.
      * isolation_level=None puts the connection in "manual" mode, so
        runTransaction() decides exactly when a transaction BEGINs and ENDs.
      * row_factory = sqlite3.Row lets code read columns by name
        (tplRow["first_name"]) instead of by position (tplRow[1]).
      * PRAGMA foreign_keys = ON makes SQLite enforce FOREIGN KEY rules.
        SQLite turns this OFF by default, and it applies per connection,
        so it must be run every time a connection is opened.
    """
    strPath = resolveDatabasePath(strDatabasePath)

    # Make sure the folder that will hold the .db file exists.
    strFolder = os.path.dirname(strPath)
    if strFolder:
        os.makedirs(strFolder, exist_ok=True)

    objConn = sqlite3.connect(strPath, timeout=5, isolation_level=None)
    objConn.row_factory = sqlite3.Row
    objConn.execute("PRAGMA foreign_keys = ON;")
    return objConn


@contextmanager
def runTransaction(strDatabasePath=None):
    """
    Run a group of database statements as ONE all-or-nothing unit.

    Usage:
        with runTransaction() as objConn:
            objConn.execute("UPDATE orders SET order_status = ? WHERE order_id = ?",
                            (strNewStatus, strOrderId))
            objConn.execute("INSERT INTO order_status_history (...) VALUES (?, ?, ...)",
                            (...))

    If every statement succeeds, the changes are saved (COMMIT).
    If ANY statement fails, every change in the block is undone (ROLLBACK),
    and the error is passed up so the caller can show a helpful message.
    The connection is always closed at the end.
    """
    objConn = getConnection(strDatabasePath)
    try:
        objConn.execute("BEGIN;")
        yield objConn
        objConn.execute("COMMIT;")
    except Exception:
        # Undo everything done inside this block, then re-raise the error.
        if objConn.in_transaction:
            objConn.execute("ROLLBACK;")
        raise
    finally:
        objConn.close()


def fetchAllRows(strSql, tplParams=(), strDatabasePath=None):
    """
    Run a read-only SELECT and return every matching row as a list of
    dictionaries, e.g. [{"customer_id": "...", "first_name": "Avery"}, ...].

    strSql must use ? placeholders; tplParams supplies the values in order.
    Dictionaries are easier for the GUI to use than sqlite3.Row objects and
    stay valid after the connection is closed.
    """
    objConn = getConnection(strDatabasePath)
    try:
        lstRows = objConn.execute(strSql, tplParams).fetchall()
        return [dict(objRow) for objRow in lstRows]
    finally:
        objConn.close()


def fetchOneRow(strSql, tplParams=(), strDatabasePath=None):
    """Run a read-only SELECT and return the first row as a dictionary, or None."""
    objConn = getConnection(strDatabasePath)
    try:
        objRow = objConn.execute(strSql, tplParams).fetchone()
        return dict(objRow) if objRow is not None else None
    finally:
        objConn.close()


def initializeDatabase(strDatabasePath=None):
    """
    Create the database file and every missing table, index, and trigger.

    Because every statement in schema.py uses "IF NOT EXISTS", running this
    on a database that already has data changes nothing and deletes nothing.

    Returns:
        blnCreatedNewFile (bool): True if the .db file did not exist before
        this call (first launch), False if an existing database was reused.

    Raises:
        sqlite3.Error if the database cannot be created. The error is also
        written to the log so main.py can show a friendly message and exit.
    """
    strPath = resolveDatabasePath(strDatabasePath)
    blnCreatedNewFile = not os.path.exists(strPath)

    try:
        # All CREATE statements run in one transaction: either the whole
        # schema is built, or nothing is (no half-built database).
        with runTransaction(strPath) as objConn:
            for strStatement in schema.tplSchemaStatements:
                objConn.execute(strStatement)
    except sqlite3.Error:
        objLogger.exception("Database initialization failed for %s", strPath)
        raise

    return blnCreatedNewFile


# Allows running "python3 -m database.db_manager" from the project folder to
# create (or confirm) the real database without starting the GUI.
if __name__ == "__main__":
    blnIsNew = initializeDatabase()
    if blnIsNew:
        print("Created new database at:", config.strDatabasePath)
    else:
        print("Database already existed; schema confirmed at:", config.strDatabasePath)
