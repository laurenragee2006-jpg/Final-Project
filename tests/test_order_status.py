"""
test_order_status.py — Tests for the order lifecycle and status history (Phase 7).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Each test uses a fresh temporary database (deleted afterward). Fictional data only.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from unittest import mock

from database import order_repository
from database.db_manager import getConnection, initializeDatabase
from logic import customer_service, order_service, quote_service, shipping_service, status_rules
from logic.errors import BusinessRuleError, NotFoundError, ValidationError

strToday = date.today().strftime("%m/%d/%Y")


class OrderTestCase(unittest.TestCase):

    def setUp(self):
        self.objTempDir = tempfile.TemporaryDirectory()
        self.strDb = os.path.join(self.objTempDir.name, "test_crm.db")
        initializeDatabase(self.strDb)
        self.strCustomerId = customer_service.createCustomer({
            "first_name": "Taylor", "last_name": "O'Neil", "company_name": "Hippo Test Fixtures",
            "email": "taylor@example.com", "phone": "931-555-0177", "street_address": "7 Demo Ave",
            "city": "Cookeville", "state": "TN", "zip_code": "38501", "customer_type": "Business"},
            self.strDb)

    def tearDown(self):
        self.objTempDir.cleanup()

    def createOrder(self, strProject="Drone Arm"):
        strQuoteId, _ = quote_service.createQuote({
            "customer_id": self.strCustomerId, "project_name": strProject,
            "project_description": "Fictional test project.", "service_type": "Rapid Prototyping",
            "quote_amount": "1250.50", "quote_date": strToday,
            "estimated_completion_date": strToday, "internal_notes": ""}, self.strDb)
        return quote_service.acceptQuote(strQuoteId, "Casey Example", self.strDb)[0]

    def change(self, strOrderId, strStatus, strNotes="", strEmployee="Jordan Sample"):
        return order_service.changeOrderStatus(strOrderId, strStatus, strEmployee, strNotes, self.strDb)

    def status(self, strOrderId):
        return order_service.getOrder(strOrderId, self.strDb)["order_status"]

    def saveShipment(self, strOrderId, **dctOverrides):
        dctInput = {"shipping_date": strToday, "carrier": "UPS", "carrier_other_name": "",
                    "tracking_number": "1Z999AA10123456784", "shipping_cost": "15.99",
                    "ship_street": "7 Demo Ave", "ship_city": "Cookeville", "ship_state": "TN",
                    "ship_zip": "38501", "shipping_notes": ""}
        dctInput.update(dctOverrides)
        return shipping_service.saveShipment(strOrderId, dctInput, self.strDb)


# ===========================================================================
# The rules table itself
# ===========================================================================

class TestStatusRules(unittest.TestCase):

    def testForwardPathAndFinalStatuses(self):
        self.assertEqual(status_rules.getAllowedNextStatuses("Accepted"), ("Scheduled", "Cancelled"))
        self.assertEqual(status_rules.getAllowedNextStatuses("Shipped"), ("Delivered",))
        self.assertEqual(status_rules.getAllowedNextStatuses("Delivered"), ())
        self.assertEqual(status_rules.getAllowedNextStatuses("Cancelled"), ())
        self.assertEqual(status_rules.getNextForwardStatus("In-Progress"), "Ready To Ship")
        self.assertIsNone(status_rules.getNextForwardStatus("Delivered"))

    def testEveryPairOfStatuses(self):
        """Exhaustively check all 7 x 7 combinations against the approved table."""
        tplAll = ("Accepted", "Scheduled", "In-Progress", "Ready To Ship", "Shipped", "Delivered", "Cancelled")
        tplAllowedPairs = (("Accepted", "Scheduled"), ("Scheduled", "In-Progress"),
                      ("In-Progress", "Ready To Ship"), ("Ready To Ship", "Shipped"),
                      ("Shipped", "Delivered"), ("Accepted", "Cancelled"), ("Scheduled", "Cancelled"),
                      ("In-Progress", "Cancelled"), ("Ready To Ship", "Cancelled"))
        for strFrom in tplAll:
            for strTo in tplAll:
                self.assertEqual(status_rules.canTransition(strFrom, strTo),
                                 (strFrom, strTo) in tplAllowedPairs, (strFrom, strTo))

    def testExplanationsAreHelpful(self):
        self.assertIn("backward", status_rules.explainBlockedTransition("In-Progress", "Accepted"))
        self.assertIn("next step is Scheduled", status_rules.explainBlockedTransition("Accepted", "Shipped"))
        self.assertIn("cannot be cancelled", status_rules.explainBlockedTransition("Shipped", "Cancelled"))
        self.assertIn("final", status_rules.explainBlockedTransition("Delivered", "Shipped"))


# ===========================================================================
# Changing status through the service
# ===========================================================================

class TestChangeOrderStatus(OrderTestCase):

    def testFullLifecycleWithHistory(self):
        strOrderId = self.createOrder()
        for strStatus in ("Scheduled", "In-Progress", "Ready To Ship"):
            self.change(strOrderId, strStatus, "Moving on")
        self.saveShipment(strOrderId)
        self.change(strOrderId, "Shipped")
        self.change(strOrderId, "Delivered", strEmployee="Riley Sample")
        self.assertEqual(self.status(strOrderId), "Delivered")

        lstHistory = order_service.getStatusHistory(strOrderId, self.strDb)
        self.assertEqual([(dctRow["previous_status"], dctRow["new_status"]) for dctRow in lstHistory],
                         [(None, "Accepted"), ("Accepted", "Scheduled"), ("Scheduled", "In-Progress"),
                          ("In-Progress", "Ready To Ship"), ("Ready To Ship", "Shipped"),
                          ("Shipped", "Delivered")])
        self.assertEqual(lstHistory[-1]["employee_name"], "Riley Sample")
        self.assertEqual(lstHistory[1]["change_reason"], "Moving on")
        self.assertIsNone(lstHistory[-1]["change_reason"])          # blank note -> NULL
        for dctRow in lstHistory:
            self.assertRegex(dctRow["changed_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    def testSkippingAndGoingBackwardAreBlocked(self):
        strOrderId = self.createOrder()
        with self.assertRaises(BusinessRuleError) as objContext:
            self.change(strOrderId, "In-Progress")                  # skip Scheduled
        self.assertIn("next step is Scheduled", objContext.exception.strMessage)
        self.change(strOrderId, "Scheduled")
        self.change(strOrderId, "In-Progress")
        with self.assertRaises(BusinessRuleError):
            self.change(strOrderId, "Scheduled")                    # backward
        with self.assertRaises(BusinessRuleError):
            self.change(strOrderId, "In-Progress")                  # same status
        self.assertEqual(self.status(strOrderId), "In-Progress")
        self.assertEqual(len(order_service.getStatusHistory(strOrderId, self.strDb)), 3)

    def testEmployeeNameRequiredAndStatusMustBeValid(self):
        strOrderId = self.createOrder()
        with self.assertRaises(ValidationError) as objContext:
            self.change(strOrderId, "Scheduled", strEmployee="   ")
        self.assertIn("employee_name", objContext.exception.dctFieldErrors)
        with self.assertRaises(ValidationError):
            self.change(strOrderId, "In Progress")                  # not a real status
        self.assertEqual(self.status(strOrderId), "Accepted")

    def testMissingOrderRaisesNotFound(self):
        with self.assertRaises(NotFoundError):
            self.change("no-such-order", "Scheduled")

    def testHistoryAndOrderAreSavedTogether(self):
        strOrderId = self.createOrder()
        with mock.patch.object(order_repository, "insertStatusHistoryInTransaction",
                               side_effect=sqlite3.OperationalError("simulated failure")):
            with self.assertLogs("logic.order_service", level="ERROR"):
                with self.assertRaises(Exception):
                    self.change(strOrderId, "Scheduled")
        self.assertEqual(self.status(strOrderId), "Accepted")      # rolled back
        self.assertEqual(len(order_service.getStatusHistory(strOrderId, self.strDb)), 1)

    def testSearchAndFilter(self):
        strFirst = self.createOrder("Drone Arm")
        strSecond = self.createOrder("Gear Housing")
        self.change(strSecond, "Scheduled")

        def ids(strText="", strStatus=""):
            return {dctRow["order_id"] for dctRow in order_service.searchOrders(strText, strStatus, self.strDb)}
        strFirstNumber = order_service.getOrder(strFirst, self.strDb)["order_number"]
        self.assertEqual(ids(), {strFirst, strSecond})
        self.assertEqual(ids("GEAR"), {strSecond})
        self.assertEqual(ids(strFirstNumber.lower()), {strFirst})
        self.assertEqual(ids("hippo test"), {strFirst, strSecond})
        self.assertEqual(ids("taylor o'"), {strFirst, strSecond})
        self.assertEqual(ids("", "Scheduled"), {strSecond})
        self.assertEqual(ids("' OR 1=1 --"), set())
        self.assertEqual(ids("%"), set())


# ===========================================================================
# Cancellation
# ===========================================================================

class TestCancellation(OrderTestCase):

    def testCancelAllowedFromEveryEarlyStatus(self):
        for strStopAt in ("Accepted", "Scheduled", "In-Progress", "Ready To Ship"):
            strOrderId = self.createOrder()
            for strStatus in ("Scheduled", "In-Progress", "Ready To Ship"):
                if self.status(strOrderId) == strStopAt:
                    break
                self.change(strOrderId, strStatus)
            self.change(strOrderId, "Cancelled", "Customer postponed the project.")
            self.assertEqual(self.status(strOrderId), "Cancelled")
            dctLast = order_service.getStatusHistory(strOrderId, self.strDb)[-1]
            self.assertEqual((dctLast["previous_status"], dctLast["change_reason"]),
                             (strStopAt, "Customer postponed the project."))

    def testCancelRequiresReason(self):
        strOrderId = self.createOrder()
        for strReason in ("", "    "):
            with self.assertRaises(ValidationError) as objContext:
                self.change(strOrderId, "Cancelled", strReason)
            self.assertIn("cancellation reason", objContext.exception.dctFieldErrors["notes"])
        self.assertEqual(self.status(strOrderId), "Accepted")

    def testShippedDeliveredAndCancelledCannotBeCancelledOrChanged(self):
        strOrderId = self.createOrder()
        for strStatus in ("Scheduled", "In-Progress", "Ready To Ship"):
            self.change(strOrderId, strStatus)
        self.saveShipment(strOrderId)
        self.change(strOrderId, "Shipped")
        with self.assertRaises(BusinessRuleError):
            self.change(strOrderId, "Cancelled", "Too late")
        self.change(strOrderId, "Delivered")
        for strStatus in ("Cancelled", "Shipped", "Accepted"):
            with self.assertRaises(BusinessRuleError):
                self.change(strOrderId, strStatus, "Nope")

        strCancelledId = self.createOrder()
        self.change(strCancelledId, "Cancelled", "Duplicate order")
        for strStatus in ("Scheduled", "Accepted", "Cancelled"):
            with self.assertRaises(BusinessRuleError):
                self.change(strCancelledId, strStatus, "Nope")

    def testOrdersAndHistoryCannotBeDeletedOrRewritten(self):
        strOrderId = self.createOrder()
        objConn = getConnection(self.strDb)
        try:
            for strSql in ("DELETE FROM orders WHERE order_id = ?;",
                           "DELETE FROM order_status_history WHERE order_id = ?;",
                           "UPDATE order_status_history SET new_status = 'Delivered' WHERE order_id = ?;"):
                with self.assertRaises(sqlite3.IntegrityError):
                    objConn.execute(strSql, (strOrderId,))
        finally:
            objConn.close()


if __name__ == "__main__":
    unittest.main()
