"""
test_customers_notes.py — Tests for the customer and note services (Phase 5).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Each test uses a fresh temporary database that is deleted afterward, so the
real data/swollenhippo_crm.db is never touched. All data is fictional.
"""

import os
import sqlite3
import tempfile
import unittest
import uuid

import config
from database.db_manager import getConnection, initializeDatabase
from logic import customer_service, note_service
from logic.errors import BusinessRuleError, NotFoundError, ValidationError


def buildCustomerInput(**dctOverrides):
    """Raw form input for a valid fictional customer; override any field."""
    dctInput = {
        "first_name": "Avery",
        "last_name": "Testperson",
        "company_name": "",
        "email": "avery@example.com",
        "phone": "931-555-0100",
        "street_address": "100 Sample Street",
        "city": "Cookeville",
        "state": "tn",
        "zip_code": "38501",
        "customer_type": "Individual",
    }
    dctInput.update(dctOverrides)
    return dctInput


class ServiceTestCase(unittest.TestCase):

    def setUp(self):
        self.objTempDir = tempfile.TemporaryDirectory()
        self.strDbPath = os.path.join(self.objTempDir.name, "test_crm.db")
        initializeDatabase(self.strDbPath)

    def tearDown(self):
        self.objTempDir.cleanup()

    def createCustomer(self, **dctOverrides):
        return customer_service.createCustomer(buildCustomerInput(**dctOverrides), self.strDbPath)


# ===========================================================================
# Creating and editing customers
# ===========================================================================

class TestCreateAndUpdateCustomer(ServiceTestCase):

    def testCreateCleansAndStoresCustomer(self):
        strId = self.createCustomer(email="  Avery@Example.COM ", phone="(931)555.0100")
        dctCustomer = customer_service.getCustomer(strId, self.strDbPath)
        self.assertEqual(str(uuid.UUID(strId)), strId)              # a real UUID
        self.assertEqual(dctCustomer["email"], "avery@example.com")
        self.assertEqual(dctCustomer["phone"], "(931) 555-0100")
        self.assertEqual(dctCustomer["state"], "TN")
        self.assertEqual(dctCustomer["customer_status"], "Active")
        self.assertIsNone(dctCustomer["company_name"])             # blank -> NULL
        self.assertTrue(dctCustomer["date_created"])

    def testAllProblemsAreReportedTogether(self):
        with self.assertRaises(ValidationError) as objContext:
            self.createCustomer(first_name="", email="not-an-email", phone="123",
                                zip_code="ABCDE", state="XX")
        self.assertEqual(set(objContext.exception.dctFieldErrors),
                         {"first_name", "email", "phone", "zip_code", "state"})

    def testBusinessRequiresCompany(self):
        with self.assertRaises(ValidationError) as objContext:
            self.createCustomer(customer_type="Business", company_name="   ")
        self.assertIn("company_name", objContext.exception.dctFieldErrors)
        self.createCustomer(customer_type="Business", company_name="Sample Widgets LLC",
                            email="biz@example.com")

    def testDuplicateEmailIgnoringCaseIsRejected(self):
        self.createCustomer(email="same@example.com")
        with self.assertRaises(ValidationError) as objContext:
            self.createCustomer(email="SAME@example.com", first_name="Other")
        self.assertIn("email", objContext.exception.dctFieldErrors)

    def testUpdateCustomer(self):
        strId = self.createCustomer()
        customer_service.updateCustomer(
            strId, buildCustomerInput(last_name="O'Brien", city="Algood",
                                      customer_type="Business", company_name="Hippo Test Co"),
            self.strDbPath)
        dctCustomer = customer_service.getCustomer(strId, self.strDbPath)
        self.assertEqual(dctCustomer["last_name"], "O'Brien")
        self.assertEqual(dctCustomer["city"], "Algood")
        self.assertEqual(dctCustomer["company_name"], "Hippo Test Co")
        self.assertEqual(dctCustomer["customer_status"], "Active")   # unchanged by edits

    def testUpdateMayKeepOwnEmailButNotTakeAnother(self):
        strFirstId = self.createCustomer(email="first@example.com")
        self.createCustomer(email="second@example.com")
        customer_service.updateCustomer(strFirstId, buildCustomerInput(email="First@Example.com"),
                                        self.strDbPath)
        with self.assertRaises(ValidationError):
            customer_service.updateCustomer(
                strFirstId, buildCustomerInput(email="second@example.com"), self.strDbPath)

    def testMissingCustomerRaisesNotFound(self):
        strFakeId = str(uuid.uuid4())
        with self.assertRaises(NotFoundError):
            customer_service.getCustomer(strFakeId, self.strDbPath)
        with self.assertRaises(NotFoundError):
            customer_service.updateCustomer(strFakeId, buildCustomerInput(), self.strDbPath)
        with self.assertRaises(NotFoundError):
            customer_service.setCustomerStatus(strFakeId, "Inactive", self.strDbPath)


# ===========================================================================
# Searching
# ===========================================================================

class TestCustomerSearch(ServiceTestCase):

    def setUp(self):
        super().setUp()
        self.strAveryId = self.createCustomer(first_name="Avery", last_name="Testperson",
                                              email="avery@example.com")
        self.strJordanId = self.createCustomer(
            first_name="Jordan", last_name="O'Brien", email="jordan@sample-widgets.example.com",
            customer_type="Business", company_name="Sample Widgets LLC")
        self.strRileyId = self.createCustomer(first_name="Riley", last_name="Quinn",
                                              email="riley@example.com")
        customer_service.setCustomerStatus(self.strRileyId, "Inactive", self.strDbPath)

    def search(self, strText, blnIncludeInactive=False):
        lstRows = customer_service.searchCustomers(strText, blnIncludeInactive, self.strDbPath)
        return {dctRow["customer_id"] for dctRow in lstRows}

    def testEmptySearchListsActiveCustomersOnly(self):
        self.assertEqual(self.search(""), {self.strAveryId, self.strJordanId})
        self.assertEqual(self.search("", True), {self.strAveryId, self.strJordanId, self.strRileyId})

    def testPartialCaseInsensitiveMatches(self):
        self.assertEqual(self.search("AVE"), {self.strAveryId})            # first name
        self.assertEqual(self.search("o'bri"), {self.strJordanId})         # last name w/ apostrophe
        self.assertEqual(self.search("jordan o'"), {self.strJordanId})     # full name
        self.assertEqual(self.search("widgets"), {self.strJordanId})       # company
        self.assertEqual(self.search("RILEY@EX", True), {self.strRileyId})  # email, inactive
        self.assertEqual(self.search("riley"), set())                      # inactive hidden

    def testSqlInjectionAndWildcardsAreTreatedAsPlainText(self):
        self.assertEqual(self.search("' OR 1=1 --"), set())
        self.assertEqual(self.search("%"), set())
        self.assertEqual(self.search("_"), set())
        self.assertEqual(self.search("x'); DROP TABLE customers; --"), set())
        # The table is still there and intact.
        self.assertEqual(len(self.search("", True)), 3)


# ===========================================================================
# Active / Inactive (soft delete)
# ===========================================================================

class TestCustomerStatus(ServiceTestCase):

    def testDeactivateAndReactivate(self):
        strId = self.createCustomer()
        customer_service.setCustomerStatus(strId, "Inactive", self.strDbPath)
        self.assertEqual(customer_service.getCustomer(strId, self.strDbPath)["customer_status"],
                         "Inactive")
        customer_service.setCustomerStatus(strId, "Active", self.strDbPath)
        self.assertEqual(customer_service.getCustomer(strId, self.strDbPath)["customer_status"],
                         "Active")

    def testSameStatusAndInvalidStatusAreRejected(self):
        strId = self.createCustomer()
        with self.assertRaises(BusinessRuleError):
            customer_service.setCustomerStatus(strId, "Active", self.strDbPath)
        with self.assertRaises(ValidationError):
            customer_service.setCustomerStatus(strId, "Deleted", self.strDbPath)

    def testOpenOrderCountForDeactivationWarning(self):
        strId = self.createCustomer()
        self.assertEqual(customer_service.countOpenOrders(strId, self.strDbPath), 0)

        # Insert fictional quotes/orders directly (quote screens arrive in Phase 6).
        objConn = getConnection(self.strDbPath)
        try:
            for intNumber, strStatus in enumerate(("In-Progress", "Shipped", "Delivered",
                                                    "Cancelled"), start=1):
                strQuoteId = str(uuid.uuid4())
                objConn.execute(
                    "INSERT INTO quotes (quote_id, quote_number, customer_id, project_name, "
                    "project_description, service_type, quote_amount_cents, quote_date, "
                    "estimated_completion_date, quote_status, internal_notes, date_created, "
                    "decision_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (strQuoteId, "Q-2026-{:04d}".format(intNumber), strId, "Test Part",
                     "Fictional test part.", "Rapid Prototyping", 5000, "2026-12-01",
                     "2026-12-20", "Accepted", None, "2026-12-01 09:00:00",
                     "2026-12-01 10:00:00"))
                objConn.execute(
                    "INSERT INTO orders (order_id, order_number, quote_id, customer_id, "
                    "project_name, project_description, service_type, order_amount_cents, "
                    "estimated_completion_date, order_status, date_created, last_status_change) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (str(uuid.uuid4()), "O-2026-{:04d}".format(intNumber), strQuoteId, strId,
                     "Test Part", "Fictional test part.", "Rapid Prototyping", 5000,
                     "2026-12-20", strStatus, "2026-12-01 10:00:00", "2026-12-01 10:00:00"))
        finally:
            objConn.close()

        # In-Progress and Shipped are open; Delivered and Cancelled are closed.
        self.assertEqual(customer_service.countOpenOrders(strId, self.strDbPath), 2)
        dctActivity = customer_service.getCustomerActivity(strId, self.strDbPath)
        self.assertEqual(len(dctActivity["quotes"]), 4)
        self.assertEqual(len(dctActivity["orders"]), 4)
        # Deactivating with open orders is allowed (the GUI shows a warning first).
        customer_service.setCustomerStatus(strId, "Inactive", self.strDbPath)

    def testCustomersCannotBeDeleted(self):
        strId = self.createCustomer()
        objConn = getConnection(self.strDbPath)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                objConn.execute("DELETE FROM customers WHERE customer_id = ?;", (strId,))
        finally:
            objConn.close()
        self.assertTrue(customer_service.getCustomer(strId, self.strDbPath))


# ===========================================================================
# Notes
# ===========================================================================

class TestCustomerNotes(ServiceTestCase):

    def setUp(self):
        super().setUp()
        self.strCustomerId = self.createCustomer()

    def addNote(self, strText, strCategory="General Note", strEmployee="Jordan Sample"):
        return note_service.addNote(
            self.strCustomerId,
            {"employee_name": strEmployee, "note_category": strCategory, "note_text": strText},
            self.strDbPath)

    def testNotesAreAddedWithIdAndTimestampAndListedNewestFirst(self):
        for intNumber in range(1, 6):
            self.addNote("Note number {}".format(intNumber))
        lstNotes = note_service.listNotes(self.strCustomerId, self.strDbPath)
        self.assertEqual([dctNote["note_text"] for dctNote in lstNotes],
                         ["Note number 5", "Note number 4", "Note number 3",
                          "Note number 2", "Note number 1"])
        for dctNote in lstNotes:
            uuid.UUID(dctNote["note_id"])
            self.assertRegex(dctNote["note_timestamp"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    def testNewestFirstUsesTimestampBeforeInsertOrder(self):
        objConn = getConnection(self.strDbPath)
        try:
            # An older note inserted AFTER a newer one must still appear second.
            for strTimestamp, strText in (("2026-12-01 10:00:00", "Newer"),
                                          ("2026-11-01 10:00:00", "Older")):
                objConn.execute(
                    "INSERT INTO customer_notes (note_id, customer_id, note_timestamp, "
                    "employee_name, note_category, note_text) VALUES (?, ?, ?, ?, ?, ?);",
                    (str(uuid.uuid4()), self.strCustomerId, strTimestamp, "Jordan Sample",
                     "Email", strText))
        finally:
            objConn.close()
        lstTexts = [dctNote["note_text"]
                    for dctNote in note_service.listNotes(self.strCustomerId, self.strDbPath)]
        self.assertEqual(lstTexts, ["Newer", "Older"])

    def testEveryCategoryWorks(self):
        for strCategory in config.tplNoteCategories:
            self.addNote("Category check", strCategory)
        self.assertEqual(len(note_service.listNotes(self.strCustomerId, self.strDbPath)),
                         len(config.tplNoteCategories))

    def testInvalidNotesAreRejected(self):
        with self.assertRaises(ValidationError) as objContext:
            self.addNote("   ", strCategory="Text Message", strEmployee="")
        self.assertEqual(set(objContext.exception.dctFieldErrors),
                         {"note_text", "note_category", "employee_name"})
        with self.assertRaises(ValidationError):
            self.addNote("x" * 5001)
        self.assertEqual(note_service.listNotes(self.strCustomerId, self.strDbPath), [])

    def testNoteForMissingCustomerIsRejected(self):
        with self.assertRaises(NotFoundError):
            note_service.addNote(str(uuid.uuid4()), {"employee_name": "Jordan Sample",
                                                     "note_category": "Email",
                                                     "note_text": "Hello"}, self.strDbPath)

    def testInactiveCustomersCanStillReceiveNotes(self):
        customer_service.setCustomerStatus(self.strCustomerId, "Inactive", self.strDbPath)
        self.addNote("Called after deactivation.", "Phone Call")
        self.assertEqual(len(note_service.listNotes(self.strCustomerId, self.strDbPath)), 1)

    def testSpecialCharactersAreStoredExactly(self):
        strText = "Customer said: \"Let's use PETG\"; budget < $500 & rush; DROP TABLE x; --"
        self.addNote(strText)
        self.assertEqual(note_service.listNotes(self.strCustomerId, self.strDbPath)[0]["note_text"],
                         strText)


if __name__ == "__main__":
    unittest.main()
