"""
test_database_schema.py — Automated checks for the Phase 4 database layer.

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Every test builds a brand-new database inside a temporary folder that is
deleted afterward, so the real data/swollenhippo_crm.db is NEVER touched.

What is covered:
  * Automatic creation, and re-running setup without losing data
  * All tables, primary keys, foreign keys, indexes, and triggers exist
  * Foreign keys are ON for every connection
  * CHECK / NOT NULL / UNIQUE rules on every table (valid AND invalid data)
  * The allowed-value lists in config.py match the schema
  * Delete-blocking and history-locking triggers
  * runTransaction() rolls back everything when one statement fails

All sample values are fictional (example.com emails, 555 phone numbers).
"""

import os
import sqlite3
import tempfile
import unittest
import uuid

import config
from database import schema
from database.db_manager import getConnection, initializeDatabase, runTransaction

# ---------------------------------------------------------------------------
# Fixed, parameterized INSERT statements used by the test helpers.
# Each helper fills in sensible fictional defaults; a test overrides only the
# one value it wants to break.
# ---------------------------------------------------------------------------

tplCustomerColumns = (
    "customer_id", "first_name", "last_name", "company_name", "email", "phone",
    "street_address", "city", "state", "zip_code", "customer_type",
    "customer_status", "date_created",
)
strInsertCustomerSql = (
    "INSERT INTO customers (customer_id, first_name, last_name, company_name, email, "
    "phone, street_address, city, state, zip_code, customer_type, customer_status, "
    "date_created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
)

tplNoteColumns = (
    "note_id", "customer_id", "note_timestamp", "employee_name", "note_category", "note_text",
)
strInsertNoteSql = (
    "INSERT INTO customer_notes (note_id, customer_id, note_timestamp, employee_name, "
    "note_category, note_text) VALUES (?, ?, ?, ?, ?, ?);"
)

tplQuoteColumns = (
    "quote_id", "quote_number", "customer_id", "project_name", "project_description",
    "service_type", "quote_amount_cents", "quote_date", "estimated_completion_date",
    "quote_status", "internal_notes", "date_created", "decision_date",
)
strInsertQuoteSql = (
    "INSERT INTO quotes (quote_id, quote_number, customer_id, project_name, "
    "project_description, service_type, quote_amount_cents, quote_date, "
    "estimated_completion_date, quote_status, internal_notes, date_created, decision_date) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
)

tplOrderColumns = (
    "order_id", "order_number", "quote_id", "customer_id", "project_name",
    "project_description", "service_type", "order_amount_cents",
    "estimated_completion_date", "order_status", "date_created", "last_status_change",
)
strInsertOrderSql = (
    "INSERT INTO orders (order_id, order_number, quote_id, customer_id, project_name, "
    "project_description, service_type, order_amount_cents, estimated_completion_date, "
    "order_status, date_created, last_status_change) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
)

tplHistoryColumns = (
    "order_id", "previous_status", "new_status", "changed_at", "employee_name", "change_reason",
)
strInsertHistorySql = (
    "INSERT INTO order_status_history (order_id, previous_status, new_status, changed_at, "
    "employee_name, change_reason) VALUES (?, ?, ?, ?, ?, ?);"
)

tplShipmentColumns = (
    "shipment_id", "order_id", "shipping_date", "carrier", "carrier_other_name",
    "tracking_number", "shipping_cost_cents", "ship_street", "ship_city", "ship_state",
    "ship_zip", "shipping_notes", "date_created", "date_updated",
)
strInsertShipmentSql = (
    "INSERT INTO shipments (shipment_id, order_id, shipping_date, carrier, "
    "carrier_other_name, tracking_number, shipping_cost_cents, ship_street, ship_city, "
    "ship_state, ship_zip, shipping_notes, date_created, date_updated) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
)

strTimestamp = "2026-12-01 09:30:00"


def buildValues(tplColumns, dctDefaults, dctOverrides):
    """Merge overrides into defaults and return values in column order."""
    dctRow = dict(dctDefaults)
    dctRow.update(dctOverrides)
    return dctRow, tuple(dctRow[strColumn] for strColumn in tplColumns)


class DatabaseTestCase(unittest.TestCase):
    """Base class: gives every test its own fresh temporary database."""

    def setUp(self):
        self.objTempDir = tempfile.TemporaryDirectory()
        self.strDbPath = os.path.join(self.objTempDir.name, "test_crm.db")
        self.blnCreated = initializeDatabase(self.strDbPath)
        self.objConn = getConnection(self.strDbPath)
        self.intNumberCounter = 0

    def tearDown(self):
        self.objConn.close()
        self.objTempDir.cleanup()

    # ---- helpers that insert one valid fictional row -----------------------

    def nextNumber(self):
        """Return 1, 2, 3, ... so readable IDs never collide within a test."""
        self.intNumberCounter += 1
        return self.intNumberCounter

    def insertCustomer(self, **dctOverrides):
        intNumber = self.nextNumber()
        dctDefaults = {
            "customer_id": str(uuid.uuid4()),
            "first_name": "Avery",
            "last_name": "Testperson",
            "company_name": None,
            "email": "avery{}@example.com".format(intNumber),
            "phone": "(931) 555-0100",
            "street_address": "100 Sample Street",
            "city": "Cookeville",
            "state": "TN",
            "zip_code": "38501",
            "customer_type": "Individual",
            "customer_status": "Active",
            "date_created": strTimestamp,
        }
        dctRow, tplValues = buildValues(tplCustomerColumns, dctDefaults, dctOverrides)
        self.objConn.execute(strInsertCustomerSql, tplValues)
        return dctRow

    def insertNote(self, strCustomerId, **dctOverrides):
        dctDefaults = {
            "note_id": str(uuid.uuid4()),
            "customer_id": strCustomerId,
            "note_timestamp": strTimestamp,
            "employee_name": "Jordan Sample",
            "note_category": "General Note",
            "note_text": "Discussed prototype timeline.",
        }
        dctRow, tplValues = buildValues(tplNoteColumns, dctDefaults, dctOverrides)
        self.objConn.execute(strInsertNoteSql, tplValues)
        return dctRow

    def insertQuote(self, strCustomerId, **dctOverrides):
        dctDefaults = {
            "quote_id": str(uuid.uuid4()),
            "quote_number": "Q-2026-{:04d}".format(self.nextNumber()),
            "customer_id": strCustomerId,
            "project_name": "Bracket Prototype",
            "project_description": "Three PETG mounting brackets.",
            "service_type": "Rapid Prototyping",
            "quote_amount_cents": 123450,
            "quote_date": "2026-12-01",
            "estimated_completion_date": "2026-12-15",
            "quote_status": "Pending",
            "internal_notes": None,
            "date_created": strTimestamp,
            "decision_date": None,
        }
        dctRow, tplValues = buildValues(tplQuoteColumns, dctDefaults, dctOverrides)
        self.objConn.execute(strInsertQuoteSql, tplValues)
        return dctRow

    def insertOrder(self, dctQuote, **dctOverrides):
        dctDefaults = {
            "order_id": str(uuid.uuid4()),
            "order_number": "O-2026-{:04d}".format(self.nextNumber()),
            "quote_id": dctQuote["quote_id"],
            "customer_id": dctQuote["customer_id"],
            "project_name": dctQuote["project_name"],
            "project_description": dctQuote["project_description"],
            "service_type": dctQuote["service_type"],
            "order_amount_cents": dctQuote["quote_amount_cents"],
            "estimated_completion_date": dctQuote["estimated_completion_date"],
            "order_status": "Accepted",
            "date_created": strTimestamp,
            "last_status_change": strTimestamp,
        }
        dctRow, tplValues = buildValues(tplOrderColumns, dctDefaults, dctOverrides)
        self.objConn.execute(strInsertOrderSql, tplValues)
        return dctRow

    def insertHistory(self, strOrderId, **dctOverrides):
        dctDefaults = {
            "order_id": strOrderId,
            "previous_status": None,
            "new_status": "Accepted",
            "changed_at": strTimestamp,
            "employee_name": "Jordan Sample",
            "change_reason": None,
        }
        dctRow, tplValues = buildValues(tplHistoryColumns, dctDefaults, dctOverrides)
        self.objConn.execute(strInsertHistorySql, tplValues)
        return dctRow

    def insertShipment(self, strOrderId, **dctOverrides):
        dctDefaults = {
            "shipment_id": str(uuid.uuid4()),
            "order_id": strOrderId,
            "shipping_date": "2026-12-10",
            "carrier": "UPS",
            "carrier_other_name": None,
            "tracking_number": "1Z999AA10123456784",
            "shipping_cost_cents": 1599,
            "ship_street": "100 Sample Street",
            "ship_city": "Cookeville",
            "ship_state": "TN",
            "ship_zip": "38501",
            "shipping_notes": None,
            "date_created": strTimestamp,
            "date_updated": strTimestamp,
        }
        dctRow, tplValues = buildValues(tplShipmentColumns, dctDefaults, dctOverrides)
        self.objConn.execute(strInsertShipmentSql, tplValues)
        return dctRow

    def createOrderChain(self):
        """Insert a customer, an Accepted quote, and its order; return the order row."""
        dctCustomer = self.insertCustomer()
        dctQuote = self.insertQuote(dctCustomer["customer_id"], quote_status="Accepted",
                                    decision_date=strTimestamp)
        return self.insertOrder(dctQuote)

    def assertRejected(self, objInsert, *lstArgs, **dctKwargs):
        """Assert the database refuses the row (CHECK, NOT NULL, UNIQUE, FK, or trigger)."""
        with self.assertRaises(sqlite3.IntegrityError):
            objInsert(*lstArgs, **dctKwargs)


# ===========================================================================
# 1. Creation, persistence, and structure
# ===========================================================================

class TestDatabaseCreation(DatabaseTestCase):

    def testDatabaseFileIsCreatedAutomatically(self):
        self.assertTrue(self.blnCreated)
        self.assertTrue(os.path.exists(self.strDbPath))

    def testReinitializeKeepsExistingData(self):
        self.insertCustomer(first_name="Persist")
        blnCreatedAgain = initializeDatabase(self.strDbPath)
        self.assertFalse(blnCreatedAgain)
        intCount = self.objConn.execute("SELECT COUNT(*) FROM customers;").fetchone()[0]
        self.assertEqual(intCount, 1)

    def testAllTablesExist(self):
        lstTables = [tplRow["name"] for tplRow in self.objConn.execute(
            "SELECT name FROM sqlite_master WHERE type = ?;", ("table",))]
        for strTable in schema.tplExpectedTables:
            self.assertIn(strTable, lstTables)

    def testAllIndexesAndTriggersExist(self):
        lstIndexes = [tplRow["name"] for tplRow in self.objConn.execute(
            "SELECT name FROM sqlite_master WHERE type = ?;", ("index",))]
        lstTriggers = [tplRow["name"] for tplRow in self.objConn.execute(
            "SELECT name FROM sqlite_master WHERE type = ?;", ("trigger",))]
        for strIndex in schema.tplExpectedIndexes:
            self.assertIn(strIndex, lstIndexes)
        for strTrigger in schema.tplExpectedTriggers:
            self.assertIn(strTrigger, lstTriggers)

    def testForeignKeysAreOnForEveryConnection(self):
        for _ in range(3):
            objConn = getConnection(self.strDbPath)
            try:
                self.assertEqual(objConn.execute("PRAGMA foreign_keys;").fetchone()[0], 1)
            finally:
                objConn.close()

    def testPrimaryKeys(self):
        dctExpected = {
            "customers": "customer_id",
            "customer_notes": "note_id",
            "quotes": "quote_id",
            "orders": "order_id",
            "order_status_history": "history_id",
            "shipments": "shipment_id",
        }
        for strTable, strPkColumn in dctExpected.items():
            lstPk = [tplRow["name"] for tplRow in self.objConn.execute(
                "SELECT name FROM pragma_table_info(?) WHERE pk > 0;", (strTable,))]
            self.assertEqual(lstPk, [strPkColumn], strTable)

    def testForeignKeysUseRestrict(self):
        tplExpected = (
            ("customer_notes", "customer_id", "customers"),
            ("quotes", "customer_id", "customers"),
            ("orders", "quote_id", "quotes"),
            ("orders", "customer_id", "customers"),
            ("order_status_history", "order_id", "orders"),
            ("shipments", "order_id", "orders"),
        )
        for strTable, strColumn, strParent in tplExpected:
            lstMatches = self.objConn.execute(
                "SELECT on_delete FROM pragma_foreign_key_list(?) "
                "WHERE \"from\" = ? AND \"table\" = ?;", (strTable, strColumn, strParent)
            ).fetchall()
            self.assertEqual(len(lstMatches), 1, "{}.{}".format(strTable, strColumn))
            self.assertEqual(lstMatches[0]["on_delete"], "RESTRICT")

    def testIntegrityCheckPasses(self):
        self.assertEqual(self.objConn.execute("PRAGMA integrity_check;").fetchone()[0], "ok")

    def testTransactionRollsBackEverythingOnError(self):
        strGoodId = str(uuid.uuid4())
        with self.assertRaises(sqlite3.IntegrityError):
            with runTransaction(self.strDbPath) as objTxConn:
                objTxConn.execute(strInsertCustomerSql, (
                    strGoodId, "Riley", "Rollback", None, "riley@example.com", "(931) 555-0111",
                    "1 Sample Way", "Cookeville", "TN", "38501", "Individual", "Active",
                    strTimestamp))
                # Second statement breaks a rule (bad customer type) -> whole block undone.
                objTxConn.execute(strInsertCustomerSql, (
                    str(uuid.uuid4()), "Bad", "Row", None, "bad@example.com", "(931) 555-0112",
                    "2 Sample Way", "Cookeville", "TN", "38501", "Robot", "Active", strTimestamp))
        intCount = self.objConn.execute(
            "SELECT COUNT(*) FROM customers WHERE customer_id = ?;", (strGoodId,)).fetchone()[0]
        self.assertEqual(intCount, 0)


# ===========================================================================
# 2. Customers
# ===========================================================================

class TestCustomerConstraints(DatabaseTestCase):

    def testValidIndividualAndBusiness(self):
        self.insertCustomer()
        self.insertCustomer(customer_type="Business", company_name="Sample Widgets LLC",
                            zip_code="38501-1234")

    def testApostropheNameIsStoredSafely(self):
        dctRow = self.insertCustomer(last_name="O'Brien")
        strStored = self.objConn.execute(
            "SELECT last_name FROM customers WHERE customer_id = ?;",
            (dctRow["customer_id"],)).fetchone()[0]
        self.assertEqual(strStored, "O'Brien")

    def testBusinessWithoutCompanyIsRejected(self):
        self.assertRejected(self.insertCustomer, customer_type="Business", company_name=None)
        self.assertRejected(self.insertCustomer, customer_type="Business", company_name="   ")

    def testDuplicateEmailIgnoringCaseIsRejected(self):
        self.insertCustomer(email="same@example.com")
        self.assertRejected(self.insertCustomer, email="SAME@Example.com")

    def testInvalidFieldsAreRejected(self):
        self.assertRejected(self.insertCustomer, first_name="   ")
        self.assertRejected(self.insertCustomer, last_name=None)
        self.assertRejected(self.insertCustomer, first_name="A" * 101)
        self.assertRejected(self.insertCustomer, phone="931-555-0100")
        self.assertRejected(self.insertCustomer, zip_code="3850")
        self.assertRejected(self.insertCustomer, zip_code="ABCDE")
        self.assertRejected(self.insertCustomer, state="tn")
        self.assertRejected(self.insertCustomer, state="TEN")
        self.assertRejected(self.insertCustomer, customer_type="Partner")
        self.assertRejected(self.insertCustomer, customer_status="Deleted")
        self.assertRejected(self.insertCustomer, date_created="12/01/2026")
        self.assertRejected(self.insertCustomer, date_created="2026-02-30 10:00:00")

    def testConfigValuesMatchSchema(self):
        for strType in config.tplCustomerTypes:
            self.insertCustomer(customer_type=strType, company_name="Sample Co")
        for strStatus in config.tplCustomerStatuses:
            self.insertCustomer(customer_status=strStatus)
        for strState in config.tplUsStates:
            self.insertCustomer(state=strState)


# ===========================================================================
# 3. Customer notes
# ===========================================================================

class TestNoteConstraints(DatabaseTestCase):

    def setUp(self):
        super().setUp()
        self.strCustomerId = self.insertCustomer()["customer_id"]

    def testEveryCategoryFromConfigIsAccepted(self):
        for strCategory in config.tplNoteCategories:
            self.insertNote(self.strCustomerId, note_category=strCategory)
        intCount = self.objConn.execute(
            "SELECT COUNT(*) FROM customer_notes WHERE customer_id = ?;",
            (self.strCustomerId,)).fetchone()[0]
        self.assertEqual(intCount, len(config.tplNoteCategories))

    def testInvalidNotesAreRejected(self):
        self.assertRejected(self.insertNote, self.strCustomerId, note_category="Text Message")
        self.assertRejected(self.insertNote, self.strCustomerId, note_text="   ")
        self.assertRejected(self.insertNote, self.strCustomerId,
                            note_text="x" * (config.intMaxLongTextLength + 1))
        self.assertRejected(self.insertNote, self.strCustomerId, employee_name="")

    def testNoteForNonexistentCustomerIsRejected(self):
        self.assertRejected(self.insertNote, str(uuid.uuid4()))


# ===========================================================================
# 4. Quotes
# ===========================================================================

class TestQuoteConstraints(DatabaseTestCase):

    def setUp(self):
        super().setUp()
        self.strCustomerId = self.insertCustomer()["customer_id"]

    def testEveryServiceAndStatusFromConfigIsAccepted(self):
        for strService in config.tplServiceTypes:
            self.insertQuote(self.strCustomerId, service_type=strService)
        for strStatus in config.tplQuoteStatuses:
            self.insertQuote(self.strCustomerId, quote_status=strStatus)

    def testInvalidMoneyIsRejected(self):
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_amount_cents=0)
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_amount_cents=-500)
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_amount_cents=12.5)
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_amount_cents="abc")

    def testInvalidDatesAreRejected(self):
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_date="2026-02-30")
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_date="12/01/2026")
        self.assertRejected(self.insertQuote, self.strCustomerId,
                            quote_date="2026-12-15", estimated_completion_date="2026-12-01")

    def testInvalidValuesAreRejected(self):
        self.assertRejected(self.insertQuote, self.strCustomerId, service_type="Welding")
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_status="Outstanding")
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_number="Q-26-1")
        self.assertRejected(self.insertQuote, self.strCustomerId, project_name="  ")

    def testDuplicateQuoteNumberIsRejected(self):
        self.insertQuote(self.strCustomerId, quote_number="Q-2026-0500")
        self.assertRejected(self.insertQuote, self.strCustomerId, quote_number="Q-2026-0500")

    def testQuoteForNonexistentCustomerIsRejected(self):
        self.assertRejected(self.insertQuote, str(uuid.uuid4()))


# ===========================================================================
# 5. Orders
# ===========================================================================

class TestOrderConstraints(DatabaseTestCase):

    def setUp(self):
        super().setUp()
        self.strCustomerId = self.insertCustomer()["customer_id"]

    def testEveryStatusFromConfigIsAccepted(self):
        for strStatus in config.tplOrderStatuses:
            dctQuote = self.insertQuote(self.strCustomerId, quote_status="Accepted")
            self.insertOrder(dctQuote, order_status=strStatus)

    def testOneOrderPerQuote(self):
        dctQuote = self.insertQuote(self.strCustomerId, quote_status="Accepted")
        self.insertOrder(dctQuote)
        self.assertRejected(self.insertOrder, dctQuote)

    def testOrderForNonexistentQuoteIsRejected(self):
        dctFakeQuote = {
            "quote_id": str(uuid.uuid4()), "customer_id": self.strCustomerId,
            "project_name": "Ghost", "project_description": "No quote exists.",
            "service_type": "Product Design", "quote_amount_cents": 1000,
            "estimated_completion_date": "2026-12-31",
        }
        self.assertRejected(self.insertOrder, dctFakeQuote)

    def testInvalidOrderValuesAreRejected(self):
        dctQuote = self.insertQuote(self.strCustomerId, quote_status="Accepted")
        self.assertRejected(self.insertOrder, dctQuote, order_status="In Progress")
        self.assertRejected(self.insertOrder, dctQuote, order_amount_cents=-1)
        self.assertRejected(self.insertOrder, dctQuote, order_number="ORDER-1")


# ===========================================================================
# 6. Order status history
# ===========================================================================

class TestStatusHistoryConstraints(DatabaseTestCase):

    def setUp(self):
        super().setUp()
        self.strOrderId = self.createOrderChain()["order_id"]

    def testFirstRowWithNoPreviousStatusIsAccepted(self):
        self.insertHistory(self.strOrderId)

    def testCancellationRequiresReason(self):
        self.assertRejected(self.insertHistory, self.strOrderId, previous_status="Scheduled",
                            new_status="Cancelled", change_reason=None)
        self.assertRejected(self.insertHistory, self.strOrderId, previous_status="Scheduled",
                            new_status="Cancelled", change_reason="   ")
        self.insertHistory(self.strOrderId, previous_status="Scheduled",
                           new_status="Cancelled", change_reason="Customer postponed project.")

    def testEmployeeNameAndStatusesAreRequired(self):
        self.assertRejected(self.insertHistory, self.strOrderId, employee_name="  ")
        self.assertRejected(self.insertHistory, self.strOrderId, new_status="Lost")
        self.assertRejected(self.insertHistory, self.strOrderId, previous_status="Unknown")

    def testHistoryForNonexistentOrderIsRejected(self):
        self.assertRejected(self.insertHistory, str(uuid.uuid4()))

    def testHistoryCannotBeUpdatedOrDeleted(self):
        self.insertHistory(self.strOrderId)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "cannot be changed"):
            self.objConn.execute(
                "UPDATE order_status_history SET new_status = ? WHERE order_id = ?;",
                ("Delivered", self.strOrderId))
        with self.assertRaisesRegex(sqlite3.IntegrityError, "cannot be deleted"):
            self.objConn.execute(
                "DELETE FROM order_status_history WHERE order_id = ?;", (self.strOrderId,))


# ===========================================================================
# 7. Shipments
# ===========================================================================

class TestShipmentConstraints(DatabaseTestCase):

    def setUp(self):
        super().setUp()
        self.strOrderId = self.createOrderChain()["order_id"]

    def testValidShipmentAndZeroCost(self):
        self.insertShipment(self.strOrderId, shipping_cost_cents=0)

    def testEveryCarrierFromConfigIsAccepted(self):
        for strCarrier in config.tplCarriers:
            strOrderId = self.createOrderChain()["order_id"]
            self.insertShipment(strOrderId, carrier=strCarrier,
                                carrier_other_name="Local courier" if strCarrier == "Other" else None)

    def testOtherCarrierRules(self):
        # Allowed: Other + carrier name + "N/A - Local Pickup" tracking text.
        self.insertShipment(self.strOrderId, carrier="Other",
                            carrier_other_name="Hand delivery",
                            tracking_number="N/A - Local Pickup")
        strSecondOrderId = self.createOrderChain()["order_id"]
        # Rejected: Other without a carrier name.
        self.assertRejected(self.insertShipment, strSecondOrderId, carrier="Other",
                            carrier_other_name=None)
        # Rejected: tracking number missing/blank, even for Other.
        self.assertRejected(self.insertShipment, strSecondOrderId, carrier="Other",
                            carrier_other_name="Hand delivery", tracking_number=None)
        self.assertRejected(self.insertShipment, strSecondOrderId, carrier="Other",
                            carrier_other_name="Hand delivery", tracking_number="   ")

    def testInvalidShipmentValuesAreRejected(self):
        self.assertRejected(self.insertShipment, self.strOrderId, shipping_cost_cents=-100)
        self.assertRejected(self.insertShipment, self.strOrderId, carrier="DHL")
        self.assertRejected(self.insertShipment, self.strOrderId, shipping_date="2026-13-01")
        self.assertRejected(self.insertShipment, self.strOrderId, ship_zip="385")
        self.assertRejected(self.insertShipment, self.strOrderId, ship_state="Tn")
        self.assertRejected(self.insertShipment, self.strOrderId, ship_street="")

    def testOneShipmentPerOrder(self):
        self.insertShipment(self.strOrderId)
        self.assertRejected(self.insertShipment, self.strOrderId)

    def testShipmentForNonexistentOrderIsRejected(self):
        self.assertRejected(self.insertShipment, str(uuid.uuid4()))


# ===========================================================================
# 8. Delete-blocking triggers
# ===========================================================================

class TestDeleteBlockingTriggers(DatabaseTestCase):

    def setUp(self):
        super().setUp()
        dctCustomer = self.insertCustomer()
        self.strCustomerId = dctCustomer["customer_id"]
        self.strNoteId = self.insertNote(self.strCustomerId)["note_id"]
        dctQuote = self.insertQuote(self.strCustomerId, quote_status="Accepted")
        self.strQuoteId = dctQuote["quote_id"]
        self.strOrderId = self.insertOrder(dctQuote)["order_id"]

    def testCustomerDeleteIsBlockedWithFriendlyMessage(self):
        with self.assertRaisesRegex(sqlite3.IntegrityError, "set them Inactive"):
            self.objConn.execute("DELETE FROM customers WHERE customer_id = ?;",
                                 (self.strCustomerId,))
        intCount = self.objConn.execute("SELECT COUNT(*) FROM customers;").fetchone()[0]
        self.assertEqual(intCount, 1)

    def testNoteQuoteAndOrderDeletesAreBlocked(self):
        tplDeletes = (
            ("DELETE FROM customer_notes WHERE note_id = ?;", self.strNoteId),
            ("DELETE FROM quotes WHERE quote_id = ?;", self.strQuoteId),
            ("DELETE FROM orders WHERE order_id = ?;", self.strOrderId),
        )
        for strSql, strId in tplDeletes:
            with self.assertRaisesRegex(sqlite3.IntegrityError, "cannot be deleted"):
                self.objConn.execute(strSql, (strId,))

    def testShipmentDeleteIsBlocked(self):
        strShipmentId = self.insertShipment(self.strOrderId)["shipment_id"]
        with self.assertRaisesRegex(sqlite3.IntegrityError, "cannot be deleted"):
            self.objConn.execute("DELETE FROM shipments WHERE shipment_id = ?;", (strShipmentId,))
        intCount = self.objConn.execute("SELECT COUNT(*) FROM shipments;").fetchone()[0]
        self.assertEqual(intCount, 1)

    def testDeactivatingCustomerIsAllowed(self):
        self.objConn.execute("UPDATE customers SET customer_status = ? WHERE customer_id = ?;",
                             ("Inactive", self.strCustomerId))
        strStatus = self.objConn.execute(
            "SELECT customer_status FROM customers WHERE customer_id = ?;",
            (self.strCustomerId,)).fetchone()[0]
        self.assertEqual(strStatus, "Inactive")


if __name__ == "__main__":
    unittest.main()
