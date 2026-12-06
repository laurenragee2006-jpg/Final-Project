"""
test_quotes.py — Tests for quote rules and the quote-to-order hand-off (Phase 6).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Each test uses a fresh temporary database (deleted afterward). Fictional data only.
"""

import os
import tempfile
import unittest
import uuid
from datetime import date, datetime, timedelta
from unittest import mock

import config
from database import order_repository
from database.db_manager import getConnection, initializeDatabase
from logic import customer_service, quote_service
from logic.errors import BusinessRuleError, NotFoundError, ValidationError

intYear = datetime.now().year


def buildQuoteInput(strCustomerId, **dctOverrides):
    """Raw form input for a valid quote; override any field."""
    dctInput = {
        "customer_id": strCustomerId,
        "project_name": "Bracket Prototype",
        "project_description": "Three PETG mounting brackets, 20% infill.",
        "service_type": "Rapid Prototyping",
        "quote_amount": "$1,250.50",
        "quote_date": "12/01/2026",
        "estimated_completion_date": "12/15/2026",
        "internal_notes": "",
    }
    dctInput.update(dctOverrides)
    return dctInput


class QuoteTestCase(unittest.TestCase):

    def setUp(self):
        self.objTempDir = tempfile.TemporaryDirectory()
        self.strDb = os.path.join(self.objTempDir.name, "test_crm.db")
        initializeDatabase(self.strDb)
        self.strCustomerId = customer_service.createCustomer({
            "first_name": "Taylor", "last_name": "O'Neil", "company_name": "Hippo Test Fixtures",
            "email": "taylor@example.com", "phone": "931-555-0177",
            "street_address": "7 Demo Ave", "city": "Cookeville", "state": "TN",
            "zip_code": "38501", "customer_type": "Business"}, self.strDb)

    def tearDown(self):
        self.objTempDir.cleanup()

    def createQuote(self, **dctOverrides):
        return quote_service.createQuote(buildQuoteInput(self.strCustomerId, **dctOverrides), self.strDb)

    def countRows(self, strSql, tplParams=()):
        objConn = getConnection(self.strDb)
        try:
            return objConn.execute(strSql, tplParams).fetchone()[0]
        finally:
            objConn.close()


# ===========================================================================
# Creating and validating quotes
# ===========================================================================

class TestCreateQuote(QuoteTestCase):

    def testCreateStoresCleanValues(self):
        strQuoteId, strNumber = self.createQuote(internal_notes="  Rush if possible ")
        dctQuote = quote_service.getQuote(strQuoteId, self.strDb)
        self.assertEqual(str(uuid.UUID(strQuoteId)), strQuoteId)
        self.assertEqual(strNumber, "Q-{}-0001".format(intYear))
        self.assertEqual(dctQuote["quote_amount_cents"], 125050)          # stored as cents
        self.assertEqual(dctQuote["quote_date"], "2026-12-01")            # stored ISO
        self.assertEqual(dctQuote["estimated_completion_date"], "2026-12-15")
        self.assertEqual(dctQuote["quote_status"], "Pending")
        self.assertEqual(dctQuote["internal_notes"], "Rush if possible")
        self.assertIsNone(dctQuote["decision_date"])
        self.assertEqual(quote_service.formatQuoteCustomer(dctQuote),
                         "Taylor O'Neil (Hippo Test Fixtures)")

    def testQuoteNumbersCountUp(self):
        lstNumbers = [self.createQuote()[1] for _ in range(3)]
        self.assertEqual(lstNumbers, ["Q-{}-{:04d}".format(intYear, intNumber) for intNumber in (1, 2, 3)])

    def testMoneyConversionHasNoRoundingErrors(self):
        strQuoteId, _ = self.createQuote(quote_amount="19.99")
        self.assertEqual(quote_service.getQuote(strQuoteId, self.strDb)["quote_amount_cents"], 1999)

    def testInvalidAmountsRejected(self):
        for strAmount in ("0", "0.00", "-5", "abc", "12.345", ""):
            with self.assertRaises(ValidationError, msg=strAmount) as objContext:
                self.createQuote(quote_amount=strAmount)
            self.assertIn("quote_amount", objContext.exception.dctFieldErrors)

    def testInvalidDatesRejected(self):
        for strDate in ("2026-12-01", "02/30/2026", "13/01/2026", ""):
            with self.assertRaises(ValidationError, msg=strDate) as objContext:
                self.createQuote(quote_date=strDate)
            self.assertIn("quote_date", objContext.exception.dctFieldErrors)

    def testCompletionBeforeQuoteDateRejected(self):
        with self.assertRaises(ValidationError) as objContext:
            self.createQuote(quote_date="12/15/2026", estimated_completion_date="12/14/2026")
        self.assertIn("cannot be before", objContext.exception.dctFieldErrors["estimated_completion_date"])
        self.createQuote(quote_date="12/15/2026", estimated_completion_date="12/15/2026")  # same day OK

    def testAllProblemsReportedTogether(self):
        with self.assertRaises(ValidationError) as objContext:
            quote_service.createQuote({"customer_id": "", "project_name": " ",
                                       "project_description": "", "service_type": "Welding",
                                       "quote_amount": "-1", "quote_date": "x",
                                       "estimated_completion_date": "y"}, self.strDb)
        self.assertEqual(set(objContext.exception.dctFieldErrors),
                         {"customer_id", "project_name", "project_description", "service_type",
                          "quote_amount", "quote_date", "estimated_completion_date"})

    def testEveryServiceTypeWorks(self):
        for strService in config.tplServiceTypes:
            self.createQuote(service_type=strService)
        self.assertEqual(len(quote_service.searchQuotes("", "", self.strDb)), 6)

    def testMissingOrInactiveCustomerBlocked(self):
        with self.assertRaises(ValidationError) as objContext:
            quote_service.createQuote(buildQuoteInput(str(uuid.uuid4())), self.strDb)
        self.assertIn("no longer exists", objContext.exception.dctFieldErrors["customer_id"])
        customer_service.setCustomerStatus(self.strCustomerId, "Inactive", self.strDb)
        with self.assertRaises(ValidationError) as objContext:
            self.createQuote()
        self.assertIn("Inactive", objContext.exception.dctFieldErrors["customer_id"])
        self.assertEqual(self.countRows("SELECT COUNT(*) FROM quotes;"), 0)

    def testFutureQuoteDateIsAWarningNotAnError(self):
        strFuture = (date.today() + timedelta(days=10)).strftime("%m/%d/%Y")
        strLater = (date.today() + timedelta(days=20)).strftime("%m/%d/%Y")
        dctInput = buildQuoteInput(self.strCustomerId, quote_date=strFuture,
                                   estimated_completion_date=strLater)
        lstWarnings = quote_service.getQuoteWarnings(dctInput, self.strDb)
        self.assertEqual(len(lstWarnings), 1)
        self.assertIn("in the future", lstWarnings[0])
        quote_service.createQuote(dctInput, self.strDb)                  # still allowed
        strToday = date.today().strftime("%m/%d/%Y")
        self.assertEqual(quote_service.getQuoteWarnings(
            buildQuoteInput(self.strCustomerId, quote_date=strToday,
                            estimated_completion_date=strLater), self.strDb), [])


# ===========================================================================
# Editing and searching
# ===========================================================================

class TestEditAndSearch(QuoteTestCase):

    def testPendingQuoteCanBeEdited(self):
        strQuoteId, _ = self.createQuote()
        quote_service.updateQuote(strQuoteId, buildQuoteInput(
            self.strCustomerId, project_name="Bracket v2", quote_amount="2000",
            service_type="Product Design"), self.strDb)
        dctQuote = quote_service.getQuote(strQuoteId, self.strDb)
        self.assertEqual((dctQuote["project_name"], dctQuote["quote_amount_cents"],
                          dctQuote["service_type"], dctQuote["quote_status"]),
                         ("Bracket v2", 200000, "Product Design", "Pending"))

    def testAcceptedAndDeclinedQuotesAreLocked(self):
        strAcceptedId, _ = self.createQuote()
        strDeclinedId, _ = self.createQuote()
        quote_service.acceptQuote(strAcceptedId, "Casey Example", self.strDb)
        quote_service.declineQuote(strDeclinedId, self.strDb)
        for strQuoteId in (strAcceptedId, strDeclinedId):
            with self.assertRaises(BusinessRuleError):
                quote_service.updateQuote(strQuoteId, buildQuoteInput(
                    self.strCustomerId, project_name="Changed"), self.strDb)
            with self.assertRaises(BusinessRuleError):
                quote_service.acceptQuote(strQuoteId, "Casey Example", self.strDb)
            with self.assertRaises(BusinessRuleError):
                quote_service.declineQuote(strQuoteId, self.strDb)
            self.assertEqual(quote_service.getQuote(strQuoteId, self.strDb)["project_name"],
                             "Bracket Prototype")

    def testMissingQuoteRaisesNotFound(self):
        for objAction in (lambda: quote_service.getQuote("nope", self.strDb),
                           lambda: quote_service.declineQuote("nope", self.strDb),
                           lambda: quote_service.acceptQuote("nope", "Casey", self.strDb)):
            with self.assertRaises(NotFoundError):
                objAction()

    def testSearchAndFilter(self):
        strFirstId, strFirstNumber = self.createQuote(project_name="Drone Housing")
        strSecondId, _ = self.createQuote(project_name="Gear Set")
        quote_service.declineQuote(strSecondId, self.strDb)

        def ids(strText="", strStatus=""):
            return {dctRow["quote_id"] for dctRow in quote_service.searchQuotes(strText, strStatus, self.strDb)}
        self.assertEqual(ids(), {strFirstId, strSecondId})
        self.assertEqual(ids("drone"), {strFirstId})                    # project, any case
        self.assertEqual(ids(strFirstNumber.lower()), {strFirstId})      # quote number
        self.assertEqual(ids("hippo test"), {strFirstId, strSecondId})   # company
        self.assertEqual(ids("taylor o'"), {strFirstId, strSecondId})    # full name
        self.assertEqual(ids("", "Declined"), {strSecondId})             # status filter
        self.assertEqual(ids("drone", "Declined"), set())
        self.assertEqual(ids("' OR 1=1 --"), set())
        self.assertEqual(ids("%"), set())


# ===========================================================================
# Accepting a quote -> order
# ===========================================================================

class TestAcceptQuote(QuoteTestCase):

    def testAcceptCreatesLinkedOrderWithCopiedDetails(self):
        strQuoteId, strQuoteNumber = self.createQuote(internal_notes="Internal only")
        strOrderId, strOrderNumber = quote_service.acceptQuote(strQuoteId, "  Casey Example ", self.strDb)

        dctQuote = quote_service.getQuote(strQuoteId, self.strDb)
        self.assertEqual(dctQuote["quote_status"], "Accepted")
        self.assertTrue(dctQuote["decision_date"])
        self.assertEqual(strOrderNumber, "O-{}-0001".format(intYear))
        self.assertNotEqual(strOrderId, strQuoteId)                      # distinct IDs

        objConn = getConnection(self.strDb)
        try:
            dctOrder = dict(objConn.execute("SELECT * FROM orders WHERE order_id = ?;",
                                            (strOrderId,)).fetchone())
        finally:
            objConn.close()
        self.assertEqual(dctOrder["quote_id"], strQuoteId)              # linked by foreign key
        self.assertEqual(dctOrder["customer_id"], self.strCustomerId)
        self.assertEqual(dctOrder["order_status"], "Accepted")
        for strQuoteKey, strOrderKey in (("project_name", "project_name"),
                                         ("project_description", "project_description"),
                                         ("service_type", "service_type"),
                                         ("quote_amount_cents", "order_amount_cents"),
                                         ("estimated_completion_date", "estimated_completion_date")):
            self.assertEqual(dctQuote[strQuoteKey], dctOrder[strOrderKey], strQuoteKey)

        lstHistory = order_repository.listStatusHistory(strOrderId, self.strDb)
        self.assertEqual(len(lstHistory), 1)
        self.assertIsNone(lstHistory[0]["previous_status"])
        self.assertEqual(lstHistory[0]["new_status"], "Accepted")
        self.assertEqual(lstHistory[0]["employee_name"], "Casey Example")
        self.assertIn(strQuoteNumber, lstHistory[0]["change_reason"])
        self.assertEqual(quote_service.getOrderForQuote(strQuoteId, self.strDb)["order_number"],
                         strOrderNumber)

    def testOrderNumbersCountUpSeparatelyFromQuotes(self):
        for _ in range(2):
            self.createQuote()                                           # Q-0001, Q-0002 unused
        lstOrderNumbers = []
        for _ in range(2):
            strQuoteId, _ = self.createQuote()
            lstOrderNumbers.append(quote_service.acceptQuote(strQuoteId, "Casey", self.strDb)[1])
        self.assertEqual(lstOrderNumbers, ["O-{}-0001".format(intYear), "O-{}-0002".format(intYear)])

    def testAcceptRequiresEmployeeName(self):
        strQuoteId, _ = self.createQuote()
        with self.assertRaises(ValidationError):
            quote_service.acceptQuote(strQuoteId, "   ", self.strDb)
        self.assertEqual(quote_service.getQuote(strQuoteId, self.strDb)["quote_status"], "Pending")

    def testAcceptBlockedWhenCustomerInactive(self):
        strQuoteId, _ = self.createQuote()
        customer_service.setCustomerStatus(self.strCustomerId, "Inactive", self.strDb)
        with self.assertRaises(BusinessRuleError) as objContext:
            quote_service.acceptQuote(strQuoteId, "Casey Example", self.strDb)
        self.assertIn("Reactivate", objContext.exception.strMessage)
        self.assertEqual(quote_service.getQuote(strQuoteId, self.strDb)["quote_status"], "Pending")
        self.assertEqual(self.countRows("SELECT COUNT(*) FROM orders;"), 0)
        # Reactivating makes it possible again.
        customer_service.setCustomerStatus(self.strCustomerId, "Active", self.strDb)
        quote_service.acceptQuote(strQuoteId, "Casey Example", self.strDb)

    def testFailureMidwayRollsBackEverything(self):
        strQuoteId, _ = self.createQuote()
        # Simulate the history write failing AFTER the quote update and order insert.
        import sqlite3
        with mock.patch.object(order_repository, "insertStatusHistoryInTransaction",
                               side_effect=sqlite3.OperationalError("simulated disk error")):
            with self.assertLogs("logic.quote_service", level="ERROR"):
                with self.assertRaises(Exception):
                    quote_service.acceptQuote(strQuoteId, "Casey Example", self.strDb)
        self.assertEqual(quote_service.getQuote(strQuoteId, self.strDb)["quote_status"], "Pending")
        self.assertEqual(self.countRows("SELECT COUNT(*) FROM orders;"), 0)
        self.assertEqual(self.countRows("SELECT COUNT(*) FROM order_status_history;"), 0)

    def testDeclineIsFinalAndCreatesNoOrder(self):
        strQuoteId, _ = self.createQuote()
        quote_service.declineQuote(strQuoteId, self.strDb)
        dctQuote = quote_service.getQuote(strQuoteId, self.strDb)
        self.assertEqual(dctQuote["quote_status"], "Declined")
        self.assertTrue(dctQuote["decision_date"])
        self.assertIsNone(quote_service.getOrderForQuote(strQuoteId, self.strDb))

    def testQuotesCannotBeDeleted(self):
        import sqlite3
        strQuoteId, _ = self.createQuote()
        objConn = getConnection(self.strDb)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                objConn.execute("DELETE FROM quotes WHERE quote_id = ?;", (strQuoteId,))
        finally:
            objConn.close()


if __name__ == "__main__":
    unittest.main()
