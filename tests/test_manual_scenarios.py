"""
test_manual_scenarios.py — Automated versions of manual test scenarios MT01–MT20 (Phase 9).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Each scenario runs against a brand-new TEMPORARY database, so the seeded
data/swollenhippo_crm.db is never touched.

MT mapping (from the phase ranges in prompts/SwollenHippo_CRM_Prompts.md:
MT01–MT08 customers/notes, MT09–MT12 + MT17 quotes, MT13–MT16 + MT18 orders/
shipping, MT19–MT20 dashboard and persistence):
    MT01 add valid customers                 MT11 quote amount validation
    MT02 missing required fields             MT12 quote date validation
    MT03 invalid email/phone/ZIP/state       MT13 valid forward transitions + history
    MT04 duplicate email blocked             MT14 invalid transitions blocked
    MT05 search name/company/email           MT15 Shipped blocked until shipping saved
    MT06 edit customer                       MT16 shipping saved, locked, viewable
    MT07 deactivate / reactivate (soft)      MT17 edit, accept -> order, decline
    MT08 notes: many, newest first           MT18 cancel order with reason
    MT09 create quote for active customer    MT19 dashboard counts stay accurate
    MT10 block quotes for inactive/missing   MT20 data persists; failures roll back

The final class, TestEdgeCaseProbes, holds edge cases found during the Phase 9
audit. DEFECT-01, DEFECT-02, and DEFECT-03 have all been fixed (approved 2026-12-05).
"""

import os
import sqlite3
import tempfile
import unittest
import uuid
from datetime import date, timedelta
from unittest import mock

import config
from database import order_repository
from database.db_manager import getConnection, initializeDatabase
from logic import customer_service, note_service, order_service, quote_service, shipping_service
from logic.errors import BusinessRuleError, DatabaseError, NotFoundError, ValidationError

strToday = date.today().strftime("%m/%d/%Y")
tplInjectionStrings = ("' OR 1=1 --", "x'); DROP TABLE customers; --", "%", "_", "\\", '" OR ""="')


def fmt(objDate):
    return objDate.strftime("%m/%d/%Y")


class ScenarioTestCase(unittest.TestCase):
    """Fresh temporary database + helpers for every scenario."""

    def setUp(self):
        self.objTempDir = tempfile.TemporaryDirectory()
        self.strDb = os.path.join(self.objTempDir.name, "scenario.db")
        initializeDatabase(self.strDb)
        self.intEmailCounter = 0

    def tearDown(self):
        self.objTempDir.cleanup()

    def customerInput(self, **dctOverrides):
        self.intEmailCounter += 1
        dctInput = {"first_name": "Avery", "last_name": "Testperson", "company_name": "",
                    "email": "avery{}@example.com".format(self.intEmailCounter), "phone": "931-555-0100",
                    "street_address": "100 Sample Street", "city": "Cookeville", "state": "TN",
                    "zip_code": "38501", "customer_type": "Individual"}
        dctInput.update(dctOverrides)
        return dctInput

    def createCustomer(self, **dctOverrides):
        return customer_service.createCustomer(self.customerInput(**dctOverrides), self.strDb)

    def quoteInput(self, strCustomerId, **dctOverrides):
        dctInput = {"customer_id": strCustomerId, "project_name": "Bracket Prototype",
                    "project_description": "Three PETG brackets.", "service_type": "Rapid Prototyping",
                    "quote_amount": "1,250.50", "quote_date": strToday,
                    "estimated_completion_date": fmt(date.today() + timedelta(days=10)), "internal_notes": ""}
        dctInput.update(dctOverrides)
        return dctInput

    def createQuote(self, strCustomerId, **dctOverrides):
        return quote_service.createQuote(self.quoteInput(strCustomerId, **dctOverrides), self.strDb)[0]

    def createOrder(self, strCustomerId=None):
        strCustomerId = strCustomerId or self.createCustomer()
        return quote_service.acceptQuote(self.createQuote(strCustomerId), "Pat Employee", self.strDb)[0]

    def advance(self, strOrderId, *tplStatuses):
        for strStatus in tplStatuses:
            order_service.changeOrderStatus(strOrderId, strStatus, "Pat Employee", "", self.strDb)

    def shippingInput(self, **dctOverrides):
        dctInput = {"shipping_date": strToday, "carrier": "UPS", "carrier_other_name": "",
                    "tracking_number": "1Z999AA10123456784", "shipping_cost": "15.99",
                    "ship_street": "100 Sample Street", "ship_city": "Cookeville", "ship_state": "TN",
                    "ship_zip": "38501", "shipping_notes": ""}
        dctInput.update(dctOverrides)
        return dctInput

    def status(self, strOrderId):
        return order_service.getOrder(strOrderId, self.strDb)["order_status"]

    def countRows(self, strSql):
        objConn = getConnection(self.strDb)
        try:
            return objConn.execute(strSql).fetchone()[0]
        finally:
            objConn.close()


# ===========================================================================
# Customers and notes (MT01–MT08)
# ===========================================================================

class TestCustomerScenarios(ScenarioTestCase):

    def testMT01_AddValidIndividualAndBusinessCustomers(self):
        strIndividual = self.createCustomer(last_name="O'Brien")
        strBusiness = self.createCustomer(customer_type="Business", company_name="Hippo Test Fixtures")
        dctIndividual = customer_service.getCustomer(strIndividual, self.strDb)
        self.assertEqual(str(uuid.UUID(strIndividual)), strIndividual)
        self.assertEqual((dctIndividual["last_name"], dctIndividual["customer_status"]), ("O'Brien", "Active"))
        self.assertTrue(dctIndividual["date_created"])
        self.assertEqual(customer_service.getCustomer(strBusiness, self.strDb)["company_name"], "Hippo Test Fixtures")

    def testMT02_MissingRequiredFieldsAreRejected(self):
        for strField in ("first_name", "last_name", "email", "phone", "street_address", "city", "state", "zip_code"):
            for strBlank in ("", "   ", "\t\n"):
                with self.assertRaises(ValidationError, msg=(strField, strBlank)) as objContext:
                    self.createCustomer(**{strField: strBlank})
                self.assertIn(strField, objContext.exception.dctFieldErrors)
        with self.assertRaises(ValidationError):
            self.createCustomer(customer_type="Business", company_name="  ")
        self.assertEqual(customer_service.searchCustomers("", True, self.strDb), [])

    def testMT03_InvalidFormatsAreRejectedAndValidOnesNormalized(self):
        for strField, strBad in (("email", "avery@"), ("email", "avery example.com"), ("phone", "555-0100"),
                                 ("phone", "931-555-01ab"), ("zip_code", "3850"), ("zip_code", "ABCDE"),
                                 ("state", "XX"), ("first_name", "A" * 101)):
            with self.assertRaises(ValidationError, msg=(strField, strBad)):
                self.createCustomer(**{strField: strBad})
        strId = self.createCustomer(email="MiXeD@Example.COM", phone="+1 (931) 555.0177", zip_code="385061234",
                                    state="tn")
        dctCustomer = customer_service.getCustomer(strId, self.strDb)
        self.assertEqual((dctCustomer["email"], dctCustomer["phone"], dctCustomer["zip_code"], dctCustomer["state"]),
                         ("mixed@example.com", "(931) 555-0177", "38506-1234", "TN"))

    def testMT04_DuplicateEmailIsBlockedOnCreateAndEdit(self):
        strFirst = self.createCustomer(email="same@example.com")
        with self.assertRaises(ValidationError):
            self.createCustomer(email="SAME@EXAMPLE.COM")
        strSecond = self.createCustomer(email="other@example.com")
        with self.assertRaises(ValidationError):
            customer_service.updateCustomer(strSecond, self.customerInput(email="Same@Example.com"), self.strDb)
        customer_service.updateCustomer(strFirst, self.customerInput(email="same@example.com"), self.strDb)

    def testMT05_SearchByNameCompanyAndEmail(self):
        strJordan = self.createCustomer(first_name="Jordan", last_name="O'Neil", email="jordan@widgets.example.com",
                                        customer_type="Business", company_name="Sample Widgets LLC")
        strAvery = self.createCustomer()

        def ids(strText, blnInactive=False):
            return {dctRow["customer_id"] for dctRow in customer_service.searchCustomers(strText, blnInactive, self.strDb)}
        self.assertEqual(ids("JORD"), {strJordan})
        self.assertEqual(ids("o'nei"), {strJordan})
        self.assertEqual(ids("jordan o'neil"), {strJordan})
        self.assertEqual(ids("widgets llc"), {strJordan})
        self.assertEqual(ids("@WIDGETS"), {strJordan})
        self.assertEqual(ids("  avery  "), {strAvery})
        for strInjection in tplInjectionStrings:
            self.assertEqual(ids(strInjection, True), set(), strInjection)
        self.assertEqual(len(ids("", True)), 2)                       # table untouched

    def testMT06_EditCustomerDetails(self):
        strId = self.createCustomer()
        customer_service.updateCustomer(strId, self.customerInput(city="Algood", customer_type="Business",
                                                                   company_name="New Co (Demo)"), self.strDb)
        dctCustomer = customer_service.getCustomer(strId, self.strDb)
        self.assertEqual((dctCustomer["city"], dctCustomer["customer_type"], dctCustomer["company_name"]),
                         ("Algood", "Business", "New Co (Demo)"))
        with self.assertRaises(ValidationError):
            customer_service.updateCustomer(strId, self.customerInput(phone="bad"), self.strDb)
        self.assertEqual(customer_service.getCustomer(strId, self.strDb)["city"], "Algood")   # failed edit saved nothing

    def testMT07_DeactivateIsSoftWithOpenOrderWarningAndNoDeletion(self):
        strId = self.createCustomer()
        self.createOrder(strId)
        self.assertEqual(customer_service.countOpenOrders(strId, self.strDb), 1)     # GUI warning count
        customer_service.setCustomerStatus(strId, "Inactive", self.strDb)
        self.assertEqual(customer_service.searchCustomers("", False, self.strDb), [])  # hidden by default
        self.assertEqual(len(customer_service.searchCustomers("", True, self.strDb)), 1)
        objConn = getConnection(self.strDb)
        try:
            with self.assertRaisesRegex(sqlite3.IntegrityError, "set them Inactive"):
                objConn.execute("DELETE FROM customers WHERE customer_id = ?;", (strId,))
        finally:
            objConn.close()
        customer_service.setCustomerStatus(strId, "Active", self.strDb)
        self.assertEqual(customer_service.getCustomer(strId, self.strDb)["customer_status"], "Active")

    def testMT08_NotesAreNeverOverwrittenAndNewestFirst(self):
        strId = self.createCustomer()
        for intIndex, strCategory in enumerate(config.tplNoteCategories):
            note_service.addNote(strId, {"employee_name": "Pat Employee", "note_category": strCategory,
                                         "note_text": "Note {} with O'Brien's \"quote\" & <tags>".format(intIndex)},
                                 self.strDb)
        lstNotes = note_service.listNotes(strId, self.strDb)
        self.assertEqual(len(lstNotes), 6)
        self.assertEqual([dctRow["note_category"] for dctRow in lstNotes], list(reversed(config.tplNoteCategories)))
        self.assertEqual(lstNotes[-1]["note_text"], "Note 0 with O'Brien's \"quote\" & <tags>")
        for strBad in ("", "   ", "x" * 5001):
            with self.assertRaises(ValidationError):
                note_service.addNote(strId, {"employee_name": "Pat", "note_category": "Email", "note_text": strBad},
                                     self.strDb)
        self.assertEqual(len(note_service.listNotes(strId, self.strDb)), 6)


# ===========================================================================
# Quotes (MT09–MT12, MT17)
# ===========================================================================

class TestQuoteScenarios(ScenarioTestCase):

    def testMT09_CreateQuoteForActiveCustomer(self):
        strCustomerId = self.createCustomer()
        strQuoteId, strNumber = quote_service.createQuote(self.quoteInput(strCustomerId), self.strDb)
        dctQuote = quote_service.getQuote(strQuoteId, self.strDb)
        self.assertRegex(strNumber, r"^Q-\d{4}-0001$")
        self.assertEqual((dctQuote["quote_amount_cents"], dctQuote["quote_status"]), (125050, "Pending"))
        self.assertEqual(dctQuote["quote_date"], date.today().isoformat())

    def testMT10_QuotesBlockedForInactiveOrMissingCustomers(self):
        strCustomerId = self.createCustomer()
        customer_service.setCustomerStatus(strCustomerId, "Inactive", self.strDb)
        for strId in (strCustomerId, str(uuid.uuid4()), "", "' OR 1=1 --"):
            with self.assertRaises(ValidationError, msg=strId) as objContext:
                self.createQuote(strId)
            self.assertIn("customer_id", objContext.exception.dctFieldErrors)
        self.assertEqual(self.countRows("SELECT COUNT(*) FROM quotes;"), 0)

    def testMT11_QuoteAmountValidation(self):
        strCustomerId = self.createCustomer()
        for strAmount in ("0", "0.00", "-1", "-0.01", "abc", "12.345", "1,23", "", "   ", "$"):
            with self.assertRaises(ValidationError, msg=strAmount) as objContext:
                self.createQuote(strCustomerId, quote_amount=strAmount)
            self.assertIn("quote_amount", objContext.exception.dctFieldErrors)
        for strAmount, intCents in (("0.01", 1), ("19.99", 1999), ("$1,000,000.10", 100000010)):
            strQuoteId = self.createQuote(strCustomerId, quote_amount=strAmount)
            self.assertEqual(quote_service.getQuote(strQuoteId, self.strDb)["quote_amount_cents"], intCents)

    def testMT12_QuoteDateValidation(self):
        strCustomerId = self.createCustomer()
        for dctBad in ({"quote_date": "2026-12-01"}, {"quote_date": "02/30/2026"}, {"quote_date": "13/01/2026"},
                       {"estimated_completion_date": ""},
                       {"quote_date": strToday, "estimated_completion_date": fmt(date.today() - timedelta(days=1))}):
            with self.assertRaises(ValidationError, msg=dctBad):
                self.createQuote(strCustomerId, **dctBad)
        dctFuture = self.quoteInput(strCustomerId, quote_date=fmt(date.today() + timedelta(days=3)),
                                    estimated_completion_date=fmt(date.today() + timedelta(days=9)))
        self.assertEqual(len(quote_service.getQuoteWarnings(dctFuture, self.strDb)), 1)   # warning, not error

    def testMT17_EditPendingAcceptIntoOrderAndDecline(self):
        strCustomerId = self.createCustomer()
        strQuoteId = self.createQuote(strCustomerId)
        quote_service.updateQuote(strQuoteId, self.quoteInput(strCustomerId, project_name="Bracket v2",
                                                              quote_amount="2000"), self.strDb)
        strOrderId, strOrderNumber = quote_service.acceptQuote(strQuoteId, "Pat Employee", self.strDb)
        dctQuote = quote_service.getQuote(strQuoteId, self.strDb)
        dctOrder = order_service.getOrder(strOrderId, self.strDb)
        self.assertEqual(dctQuote["quote_status"], "Accepted")
        self.assertRegex(strOrderNumber, r"^O-\d{4}-0001$")
        self.assertEqual((dctOrder["project_name"], dctOrder["order_amount_cents"], dctOrder["quote_id"],
                          dctOrder["order_status"]), ("Bracket v2", 200000, strQuoteId, "Accepted"))
        self.assertEqual(len(order_service.getStatusHistory(strOrderId, self.strDb)), 1)
        with self.assertRaises(BusinessRuleError):
            quote_service.updateQuote(strQuoteId, self.quoteInput(strCustomerId), self.strDb)

        strDeclinedId = self.createQuote(strCustomerId)
        quote_service.declineQuote(strDeclinedId, self.strDb)
        for objAction in (lambda: quote_service.acceptQuote(strDeclinedId, "Pat", self.strDb),
                           lambda: quote_service.declineQuote(strDeclinedId, self.strDb),
                           lambda: quote_service.updateQuote(strDeclinedId, self.quoteInput(strCustomerId), self.strDb)):
            with self.assertRaises(BusinessRuleError):
                objAction()
        self.assertIsNone(quote_service.getOrderForQuote(strDeclinedId, self.strDb))


# ===========================================================================
# Orders and shipping (MT13–MT16, MT18)
# ===========================================================================

class TestOrderScenarios(ScenarioTestCase):

    def testMT13_ValidForwardTransitionsRecordHistory(self):
        strOrderId = self.createOrder()
        self.advance(strOrderId, "Scheduled", "In-Progress", "Ready To Ship")
        shipping_service.saveShipment(strOrderId, self.shippingInput(), self.strDb)
        self.advance(strOrderId, "Shipped", "Delivered")
        lstHistory = order_service.getStatusHistory(strOrderId, self.strDb)
        self.assertEqual([(dctRow["previous_status"], dctRow["new_status"]) for dctRow in lstHistory],
                         [(None, "Accepted"), ("Accepted", "Scheduled"), ("Scheduled", "In-Progress"),
                          ("In-Progress", "Ready To Ship"), ("Ready To Ship", "Shipped"), ("Shipped", "Delivered")])
        self.assertTrue(all(dctRow["employee_name"] and dctRow["changed_at"] for dctRow in lstHistory))

    def testMT14_InvalidTransitionsAreBlocked(self):
        strOrderId = self.createOrder()
        for strBad in ("In-Progress", "Ready To Ship", "Shipped", "Delivered", "Accepted"):
            with self.assertRaises(BusinessRuleError, msg=strBad):
                order_service.changeOrderStatus(strOrderId, strBad, "Pat", "", self.strDb)
        self.advance(strOrderId, "Scheduled", "In-Progress")
        for strBad in ("Scheduled", "Accepted", "Shipped"):
            with self.assertRaises(BusinessRuleError, msg=strBad):
                order_service.changeOrderStatus(strOrderId, strBad, "Pat", "", self.strDb)
        with self.assertRaises(ValidationError):
            order_service.changeOrderStatus(strOrderId, "Ready To Ship", "   ", "", self.strDb)   # name required
        self.assertEqual(self.status(strOrderId), "In-Progress")
        self.assertEqual(len(order_service.getStatusHistory(strOrderId, self.strDb)), 3)

    def testMT15_ShippedBlockedUntilShippingSaved(self):
        strOrderId = self.createOrder()
        self.advance(strOrderId, "Scheduled", "In-Progress")
        with self.assertRaises(BusinessRuleError):
            shipping_service.saveShipment(strOrderId, self.shippingInput(), self.strDb)   # not Ready To Ship yet
        self.advance(strOrderId, "Ready To Ship")
        with self.assertRaisesRegex(BusinessRuleError, "Save the shipping details first"):
            self.advance(strOrderId, "Shipped")
        for strCarrier in config.tplCarriers:
            with self.assertRaises(ValidationError, msg=strCarrier):
                shipping_service.saveShipment(strOrderId, self.shippingInput(
                    carrier=strCarrier, carrier_other_name="Courier", tracking_number="  "), self.strDb)
        with self.assertRaises(ValidationError):
            shipping_service.saveShipment(strOrderId, self.shippingInput(carrier="Other", carrier_other_name=""),
                                          self.strDb)
        for strCost in ("-1", "abc"):
            with self.assertRaises(ValidationError):
                shipping_service.saveShipment(strOrderId, self.shippingInput(shipping_cost=strCost), self.strDb)
        self.assertEqual(self.status(strOrderId), "Ready To Ship")

    def testMT16_ShippingSavedLockedAndViewable(self):
        strOrderId = self.createOrder()
        self.advance(strOrderId, "Scheduled", "In-Progress", "Ready To Ship")
        shipping_service.saveShipment(strOrderId, self.shippingInput(
            carrier="Other", carrier_other_name="Hand delivery", tracking_number="N/A - Local Pickup",
            shipping_cost="0"), self.strDb)
        self.advance(strOrderId, "Shipped")
        with self.assertRaisesRegex(BusinessRuleError, "locked"):
            shipping_service.saveShipment(strOrderId, self.shippingInput(tracking_number="CHANGED"), self.strDb)
        dctShipment = shipping_service.getShipment(strOrderId, self.strDb)
        self.assertEqual((dctShipment["tracking_number"], dctShipment["shipping_cost_cents"]),
                         ("N/A - Local Pickup", 0))
        self.assertEqual(shipping_service.formatCarrier(dctShipment), "Other — Hand delivery")
        lstShipping = shipping_service.searchShippingOrders("local pickup", "", self.strDb)
        self.assertEqual([dctRow["order_id"] for dctRow in lstShipping], [strOrderId])
        for strInjection in tplInjectionStrings:
            self.assertEqual(shipping_service.searchShippingOrders(strInjection, "", self.strDb), [], strInjection)

    def testMT18_CancelOrderRequiresReasonAndIsFinal(self):
        strOrderId = self.createOrder()
        self.advance(strOrderId, "Scheduled")
        for strReason in ("", "   "):
            with self.assertRaises(ValidationError):
                order_service.changeOrderStatus(strOrderId, "Cancelled", "Pat", strReason, self.strDb)
        order_service.changeOrderStatus(strOrderId, "Cancelled", "Pat", "Customer's budget was cut.", self.strDb)
        self.assertEqual(order_service.getStatusHistory(strOrderId, self.strDb)[-1]["change_reason"],
                         "Customer's budget was cut.")
        for strNext in ("Scheduled", "In-Progress", "Cancelled"):
            with self.assertRaises(BusinessRuleError):
                order_service.changeOrderStatus(strOrderId, strNext, "Pat", "x", self.strDb)

        strShippedId = self.createOrder()
        self.advance(strShippedId, "Scheduled", "In-Progress", "Ready To Ship")
        shipping_service.saveShipment(strShippedId, self.shippingInput(), self.strDb)
        self.advance(strShippedId, "Shipped")
        with self.assertRaises(BusinessRuleError):
            order_service.changeOrderStatus(strShippedId, "Cancelled", "Pat", "Too late", self.strDb)


# ===========================================================================
# Dashboard and persistence (MT19–MT20)
# ===========================================================================

class TestDashboardAndPersistenceScenarios(ScenarioTestCase):

    def testMT19_DashboardCountsStayAccurate(self):
        def metrics():
            dctAll = order_service.getDashboardMetrics(self.strDb)
            return (dctAll["intActiveCustomers"], dctAll["intInactiveCustomers"], dctAll["intPendingQuotes"],
                    dctAll["intAcceptedTotal"], dctAll["intInProgressOrders"], dctAll["intReadyToShipOrders"],
                    dctAll["intShippedOrders"])
        self.assertEqual(metrics(), (0, 0, 0, 0, 0, 0, 0))
        strCustomerId = self.createCustomer()
        self.createQuote(strCustomerId)
        self.assertEqual(metrics(), (1, 0, 1, 0, 0, 0, 0))
        strOrderId = self.createOrder(strCustomerId)
        self.assertEqual(metrics(), (1, 0, 1, 1, 0, 0, 0))
        self.advance(strOrderId, "Scheduled")
        self.assertEqual(metrics(), (1, 0, 1, 1, 0, 0, 0))                  # Scheduled still "Accepted Orders"
        self.advance(strOrderId, "In-Progress")
        self.assertEqual(metrics(), (1, 0, 1, 0, 1, 0, 0))
        self.advance(strOrderId, "Ready To Ship")
        self.assertEqual(metrics(), (1, 0, 1, 0, 0, 1, 0))
        shipping_service.saveShipment(strOrderId, self.shippingInput(), self.strDb)
        self.advance(strOrderId, "Shipped")
        self.assertEqual(metrics(), (1, 0, 1, 0, 0, 0, 1))
        self.advance(strOrderId, "Delivered")
        customer_service.setCustomerStatus(strCustomerId, "Inactive", self.strDb)
        self.assertEqual(metrics(), (0, 1, 1, 0, 0, 0, 0))

    def testMT20_DataPersistsAcrossRestartsAndFailuresRollBack(self):
        strCustomerId = self.createCustomer(last_name="Persist")
        strOrderId = self.createOrder(strCustomerId)
        # "Restart": run startup initialization again on the same file.
        self.assertFalse(initializeDatabase(self.strDb))
        self.assertEqual(customer_service.getCustomer(strCustomerId, self.strDb)["last_name"], "Persist")
        self.assertEqual(self.status(strOrderId), "Accepted")
        # A failure in the middle of a status change leaves nothing half-saved.
        with mock.patch.object(order_repository, "insertStatusHistoryInTransaction",
                               side_effect=sqlite3.OperationalError("simulated disk failure")):
            with self.assertLogs("logic.order_service", level="ERROR"):
                with self.assertRaises(DatabaseError):
                    order_service.changeOrderStatus(strOrderId, "Scheduled", "Pat", "", self.strDb)
        self.assertEqual(self.status(strOrderId), "Accepted")
        # A database failure becomes a friendly DatabaseError, not a crash.
        with mock.patch("database.customer_repository.insertCustomerInTransaction",
                        side_effect=sqlite3.OperationalError("attempt to write a readonly database")):
            with self.assertLogs("logic.customer_service", level="ERROR"):
                with self.assertRaises(DatabaseError):
                    self.createCustomer()
        with self.assertRaises(NotFoundError):
            order_service.getOrder("missing", self.strDb)


# ===========================================================================
# Edge-case probes from the Phase 9 audit
# ===========================================================================

class TestEdgeCaseProbes(ScenarioTestCase):

    def testVeryLongAndSpecialSearchInput(self):
        self.createCustomer(last_name="O'Brien")
        self.assertEqual(customer_service.searchCustomers("x" * 10000, True, self.strDb), [])
        self.assertEqual(len(customer_service.searchCustomers("o'brien", True, self.strDb)), 1)
        for objSearch in (lambda strText: quote_service.searchQuotes(strText, "", self.strDb),
                          lambda strText: order_service.searchOrders(strText, "", self.strDb)):
            for strInjection in tplInjectionStrings + ("x" * 10000,):
                self.assertEqual(objSearch(strInjection), [])

    def testEmojiAndAccentsAreStoredExactly(self):
        strId = self.createCustomer(first_name="José", last_name="Ðorđević-Muñoz")
        note_service.addNote(strId, {"employee_name": "Pat", "note_category": "Email",
                                     "note_text": "Great work 👍 — naïve café"}, self.strDb)
        self.assertEqual(note_service.listNotes(strId, self.strDb)[0]["note_text"], "Great work 👍 — naïve café")

    def testDEFECT01_NonAsciiDigitsInZipGiveAClearZipError(self):
        """DEFECT-01 (FIXED): full-width ZIP digits are converted to 38501; digits from other
        writing systems get a clear ZIP error, never a misleading email message."""
        strId = self.createCustomer(zip_code="３８５０１")
        self.assertEqual(customer_service.getCustomer(strId, self.strDb)["zip_code"], "38501")
        with self.assertRaises(ValidationError) as objContext:
            self.createCustomer(zip_code="٣٨٥٠١")
        self.assertEqual(set(objContext.exception.dctFieldErrors), {"zip_code"})

    def testDEFECT01_OnlyARealDuplicateEmailIsBlamedOnTheEmail(self):
        """DEFECT-01 (FIXED): a database rule failure that is NOT the unique email gets a general message."""
        with mock.patch("database.customer_repository.insertCustomerInTransaction",
                        side_effect=sqlite3.IntegrityError("CHECK constraint failed: zip_code")):
            with self.assertLogs("logic.customer_service", level="ERROR"):
                with self.assertRaises(BusinessRuleError) as objContext:
                    self.createCustomer()
        self.assertNotIn("email", objContext.exception.strMessage.lower())
        with mock.patch("database.customer_repository.insertCustomerInTransaction",
                        side_effect=sqlite3.IntegrityError("UNIQUE constraint failed: customers.email")):
            with self.assertLogs("logic.customer_service", level="ERROR"):
                with self.assertRaises(ValidationError) as objContext:
                    self.createCustomer()
        self.assertIn("email", objContext.exception.dctFieldErrors)

    def testDEFECT02_HugeMoneyAmountsGiveAValidationError(self):
        """DEFECT-02 (FIXED): amounts above $9,999,999.99 now give a clear validation error."""
        strCustomerId = self.createCustomer()
        with self.assertRaises(ValidationError):
            self.createQuote(strCustomerId, quote_amount="99999999999999999999")
        strOrderId = self.createOrder(strCustomerId)
        self.advance(strOrderId, "Scheduled", "In-Progress", "Ready To Ship")
        with self.assertRaises(ValidationError):
            shipping_service.saveShipment(strOrderId, self.shippingInput(shipping_cost="99999999999999999999"),
                                          self.strDb)

    def testDEFECT03_UnrealisticYearsGiveAClearDateError(self):
        """DEFECT-03 (FIXED): years outside 2000-2099 now give a clear date error."""
        strCustomerId = self.createCustomer()
        with self.assertRaises(ValidationError) as objContext:
            self.createQuote(strCustomerId, quote_date="01/01/0001", estimated_completion_date="01/02/0001")
        self.assertIn("quote_date", objContext.exception.dctFieldErrors)


if __name__ == "__main__":
    unittest.main()
