"""
verify_database.py — Prints a health report for the REAL CRM database.

Run from the project folder:
    python3 scripts/verify_database.py

What it does:
  1. Calls initializeDatabase(), which creates data/swollenhippo_crm.db on the
     first run (or confirms the schema on later runs, without touching data).
  2. Lists every table with its columns, primary key, and foreign keys.
  3. Lists the indexes and delete-blocking triggers.
  4. Confirms foreign keys are ON and runs SQLite's built-in integrity checks.
  5. Prints the row count of every table.
  6. Prints quote and order counts by status.

It only READS the database after step 1; it never inserts test rows.
"""

import os
import sys

# Let this script import config.py and the database package even though it
# lives in the scripts/ subfolder: add the project folder to Python's search path.
strProjectRoot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if strProjectRoot not in sys.path:
    sys.path.insert(0, strProjectRoot)

import sqlite3  # noqa: E402

import config  # noqa: E402
from database import dashboard_repository, schema  # noqa: E402
from database.db_manager import getConnection, initializeDatabase  # noqa: E402

# Fixed row-count queries, one per table. Table names cannot be passed as
# ? placeholders in SQL, so each query is written out in full instead of
# being built with string formatting.
dctRowCountQueries = {
    "customers": "SELECT COUNT(*) FROM customers;",
    "customer_notes": "SELECT COUNT(*) FROM customer_notes;",
    "quotes": "SELECT COUNT(*) FROM quotes;",
    "orders": "SELECT COUNT(*) FROM orders;",
    "order_status_history": "SELECT COUNT(*) FROM order_status_history;",
    "shipments": "SELECT COUNT(*) FROM shipments;",
}


def printHeading(strTitle):
    """Print a section heading so the report is easy to scan."""
    print()
    print("=" * 70)
    print(strTitle)
    print("=" * 70)


def verifyDatabase(strDatabasePath=None):
    """Build/confirm the database, then print the report. Returns True if healthy."""
    blnIsHealthy = True

    # Step 1: create or confirm the database.
    blnCreatedNewFile = initializeDatabase(strDatabasePath)
    strPath = strDatabasePath or config.strDatabasePath
    printHeading("1. Database file")
    print("Path:", strPath)
    print("Status:", "CREATED on this run" if blnCreatedNewFile else "already existed (schema confirmed)")
    print("Size: {:,} bytes".format(os.path.getsize(strPath)))

    objConn = getConnection(strDatabasePath)
    try:
        # Step 2: tables, columns, keys.
        printHeading("2. Tables, columns, and keys")
        lstTables = [tplRow["name"] for tplRow in objConn.execute(
            "SELECT name FROM sqlite_master WHERE type = ? AND name NOT LIKE ? ORDER BY name;",
            ("table", "sqlite_%"))]
        for strTable in schema.tplExpectedTables:
            if strTable not in lstTables:
                print("MISSING TABLE:", strTable)
                blnIsHealthy = False
                continue

            # pragma_table_info(?) is SQLite's table-valued version of
            # PRAGMA table_info, which DOES accept a ? placeholder.
            lstColumns = objConn.execute(
                "SELECT name, type, \"notnull\", pk FROM pragma_table_info(?);", (strTable,)
            ).fetchall()
            lstPrimaryKey = [tplCol["name"] for tplCol in lstColumns if tplCol["pk"]]
            lstForeignKeys = objConn.execute(
                "SELECT \"from\", \"table\", \"to\", on_delete FROM pragma_foreign_key_list(?);",
                (strTable,)
            ).fetchall()

            print("\n[{}]  {} columns".format(strTable, len(lstColumns)))
            print("  PRIMARY KEY:", ", ".join(lstPrimaryKey))
            for tplCol in lstColumns:
                strNotNull = "NOT NULL" if tplCol["notnull"] or tplCol["pk"] else "NULL ok"
                print("    - {:<28} {:<8} {}".format(tplCol["name"], tplCol["type"], strNotNull))
            for tplFk in lstForeignKeys:
                print("  FOREIGN KEY: {} -> {}({})  ON DELETE {}".format(
                    tplFk["from"], tplFk["table"], tplFk["to"], tplFk["on_delete"]))

        # Step 3: indexes and triggers.
        printHeading("3. Indexes and triggers")
        lstIndexes = [tplRow["name"] for tplRow in objConn.execute(
            "SELECT name FROM sqlite_master WHERE type = ? AND name LIKE ? ORDER BY name;",
            ("index", "idx_%"))]
        lstTriggers = [tplRow["name"] for tplRow in objConn.execute(
            "SELECT name FROM sqlite_master WHERE type = ? ORDER BY name;", ("trigger",))]
        for strIndex in schema.tplExpectedIndexes:
            blnFound = strIndex in lstIndexes
            blnIsHealthy = blnIsHealthy and blnFound
            print("  Index   {:<36} {}".format(strIndex, "OK" if blnFound else "MISSING"))
        for strTrigger in schema.tplExpectedTriggers:
            blnFound = strTrigger in lstTriggers
            blnIsHealthy = blnIsHealthy and blnFound
            print("  Trigger {:<36} {}".format(strTrigger, "OK" if blnFound else "MISSING"))

        # Step 4: built-in safety checks.
        printHeading("4. Integrity checks")
        intForeignKeysOn = objConn.execute("PRAGMA foreign_keys;").fetchone()[0]
        strIntegrity = objConn.execute("PRAGMA integrity_check;").fetchone()[0]
        lstFkViolations = objConn.execute("PRAGMA foreign_key_check;").fetchall()
        print("  PRAGMA foreign_keys      :", "ON" if intForeignKeysOn == 1 else "OFF")
        print("  PRAGMA integrity_check   :", strIntegrity)
        print("  PRAGMA foreign_key_check :", "no violations" if not lstFkViolations
              else "{} violation(s)".format(len(lstFkViolations)))
        blnIsHealthy = (blnIsHealthy and intForeignKeysOn == 1
                        and strIntegrity == "ok" and not lstFkViolations)

        # Step 5: row counts.
        printHeading("5. Row counts")
        for strTable, strQuery in dctRowCountQueries.items():
            intCount = objConn.execute(strQuery).fetchone()[0]
            print("  {:<22} {}".format(strTable, intCount))

        # Step 6: status breakdown (shows the seed data covers every status).
        printHeading("6. Quotes and orders by status")
        lstQuotes, lstOrders = dashboard_repository.countByStatus(strDatabasePath)
        print("  Quotes:", ", ".join("{} {}".format(dctRow["status"], dctRow["total"]) for dctRow in lstQuotes) or "none")
        print("  Orders:", ", ".join("{} {}".format(dctRow["status"], dctRow["total"]) for dctRow in lstOrders) or "none")
    finally:
        objConn.close()

    printHeading("RESULT: " + ("PASS - database is healthy" if blnIsHealthy else "FAIL - see above"))
    return blnIsHealthy


if __name__ == "__main__":
    try:
        blnResult = verifyDatabase()
        sys.exit(0 if blnResult else 1)
    except sqlite3.Error as objError:
        print("Database error:", objError)
        sys.exit(1)
