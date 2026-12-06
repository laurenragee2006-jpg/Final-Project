"""
test_dashboard.py — Tests for the live dashboard metrics and the sample-data
seed script (Phase 8).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v

Each test uses a temporary database; the real one is never touched.
"""

import io
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date

from database import dashboard_repository, shipment_repository
from database.db_manager import fetchAllRows, initializeDatabase
from logic import customer_service, order_service, shipping_service, status_rules
from logic.errors import ValidationError
from scripts import seed_data


class DashboardTestCase(unittest.TestCase):

    def setUp(self):
        self.objTempDir = tempfile.TemporaryDirectory()
        self.strDb = os.path.join(self.objTempDir.name, "test_crm.db")

    def tearDown(self):
        self.objTempDir.cleanup()


class TestDashboardMetrics(DashboardTestCase):

    def testEmptyDatabaseShowsZeros(self):
        initializeDatabase(self.strDb)
        dctMetrics = order_service.getDashboardMetrics(self.strDb)
        for strKey in ("intActiveCustomers", "intInactiveCustomers", "intPendingQuotes", "intAcceptedTotal",
                       "intInProgressOrders", "intReadyToShipOrders", "intShippedOrders"):
            self.assertEqual(dctMetrics[strKey], 0, strKey)
        self.assertEqual(order_service.getRecentActivity(8, self.strDb), [])

    def testSeededDatabaseMatchesTheApprovedCardDefinitions(self):
        seed_data.seedDatabase(self.strDb)
        dctMetrics = order_service.getDashboardMetrics(self.strDb)
        self.assertEqual(dctMetrics["intActiveCustomers"], 5)          # Total Customers card
        self.assertEqual(dctMetrics["intInactiveCustomers"], 1)        # "(1 inactive)" note
        self.assertEqual(dctMetrics["intPendingQuotes"], 2)            # Outstanding Quotes
        self.assertEqual(dctMetrics["intAcceptedTotal"], 2)            # Accepted + Scheduled
        self.assertEqual(dctMetrics["intInProgressOrders"], 1)         # Orders in Production
        self.assertEqual(dctMetrics["intReadyToShipOrders"], 2)        # Awaiting Shipment
        self.assertEqual(dctMetrics["intReadyMissingShipping"], 1)     # ...one still needs details
        self.assertEqual(dctMetrics["intShippedOrders"], 1)            # Shipped

    def testMetricsUpdateAfterChanges(self):
        """The dashboard reads live data, so every change shows up on the next load."""
        seed_data.seedDatabase(self.strDb)
        dctBefore = order_service.getDashboardMetrics(self.strDb)
        strInProgressId = order_service.searchOrders("", "In-Progress", self.strDb)[0]["order_id"]
        order_service.changeOrderStatus(strInProgressId, "Ready To Ship", "Pat Employee", "", self.strDb)
        dctAfter = order_service.getDashboardMetrics(self.strDb)
        self.assertEqual(dctAfter["intInProgressOrders"], dctBefore["intInProgressOrders"] - 1)
        self.assertEqual(dctAfter["intReadyToShipOrders"], dctBefore["intReadyToShipOrders"] + 1)
        self.assertEqual(dctAfter["intReadyMissingShipping"], dctBefore["intReadyMissingShipping"] + 1)

        strActiveId = customer_service.searchCustomers("avery", False, self.strDb)[0]["customer_id"]
        customer_service.setCustomerStatus(strActiveId, "Inactive", self.strDb)
        dctLater = order_service.getDashboardMetrics(self.strDb)
        self.assertEqual((dctLater["intActiveCustomers"], dctLater["intInactiveCustomers"]), (4, 2))

        lstRecent = order_service.getRecentActivity(3, self.strDb)
        self.assertEqual(lstRecent[0]["order_id"], strInProgressId)    # newest change first
        self.assertEqual(lstRecent[0]["new_status"], "Ready To Ship")
        self.assertEqual(len(lstRecent), 3)

    def testAcceptedGroupFilterMatchesTheCard(self):
        seed_data.seedDatabase(self.strDb)
        lstOrders = order_service.searchOrders("", status_rules.strAcceptedGroupFilter, self.strDb)
        self.assertEqual(sorted(dctRow["order_status"] for dctRow in lstOrders), ["Accepted", "Scheduled"])
        self.assertEqual(len(order_service.searchOrders("", "Bogus", self.strDb)), 9)   # unknown -> all


class TestSeedData(DashboardTestCase):

    def testCoversEveryRequiredRecordType(self):
        dctCounts = seed_data.seedDatabase(self.strDb)
        self.assertGreaterEqual(dctCounts["customers"], 5)
        self.assertGreaterEqual(dctCounts["customer_notes"], 10)
        self.assertGreaterEqual(dctCounts["quotes"] + dctCounts["orders"], 8)
        lstQuotes, lstOrders = dashboard_repository.countByStatus(self.strDb)
        self.assertEqual({dctRow["status"] for dctRow in lstQuotes}, {"Pending", "Declined", "Accepted"})
        self.assertEqual({dctRow["status"] for dctRow in lstOrders},
                         {"Accepted", "Scheduled", "In-Progress", "Ready To Ship", "Shipped", "Delivered",
                          "Cancelled"})
        lstCustomers = customer_service.searchCustomers("", True, self.strDb)
        self.assertEqual({dctRow["customer_type"] for dctRow in lstCustomers}, {"Individual", "Business"})
        self.assertEqual(sum(dctRow["customer_status"] == "Inactive" for dctRow in lstCustomers), 1)

    def testReadyToShipBothWithAndWithoutShipping(self):
        seed_data.seedDatabase(self.strDb)
        lstReady = order_service.searchOrders("", "Ready To Ship", self.strDb)
        lstHasShipment = [shipment_repository.getShipmentByOrderId(dctRow["order_id"], self.strDb) is not None
                          for dctRow in lstReady]
        self.assertEqual(sorted(lstHasShipment), [False, True])
        for strStatus in ("Shipped", "Delivered"):
            for dctOrder in order_service.searchOrders("", strStatus, self.strDb):
                self.assertEqual(shipping_service.getMissingShippingInfo(dctOrder["order_id"], self.strDb), [])

    def testEveryHistoryFollowsTheApprovedRules(self):
        seed_data.seedDatabase(self.strDb)
        for dctOrder in order_service.searchOrders("", "", self.strDb):
            lstHistory = order_service.getStatusHistory(dctOrder["order_id"], self.strDb)
            self.assertIsNone(lstHistory[0]["previous_status"])
            self.assertEqual(lstHistory[0]["new_status"], "Accepted")
            for dctPrevious, dctNext in zip(lstHistory, lstHistory[1:]):
                self.assertEqual(dctNext["previous_status"], dctPrevious["new_status"])
                self.assertTrue(status_rules.canTransition(dctNext["previous_status"], dctNext["new_status"]))
                self.assertGreater(dctNext["changed_at"], dctPrevious["changed_at"])
            self.assertEqual(lstHistory[-1]["new_status"], dctOrder["order_status"])
            self.assertEqual(lstHistory[-1]["changed_at"], dctOrder["last_status_change"])
            if dctOrder["order_status"] == "Cancelled":
                self.assertTrue(lstHistory[-1]["change_reason"])

    def testDatesAreValidAndNotInTheFuture(self):
        seed_data.seedDatabase(self.strDb)
        strNow = seed_data.stamp(seed_data.datetime.now())
        for dctRow in fetchAllRows("SELECT changed_at FROM order_status_history;", (), self.strDb):
            self.assertLessEqual(dctRow["changed_at"], strNow)
        lstShipments = fetchAllRows(
            "SELECT s.shipping_date, o.date_created FROM shipments AS s "
            "JOIN orders AS o ON o.order_id = s.order_id;", (), self.strDb)
        for dctRow in lstShipments:
            self.assertGreaterEqual(dctRow["shipping_date"], dctRow["date_created"][:10])
            self.assertLessEqual(dctRow["shipping_date"], date.today().isoformat())
        lstNotes = fetchAllRows("SELECT note_timestamp, note_category FROM customer_notes;", (), self.strDb)
        self.assertGreaterEqual(len({dctRow["note_category"] for dctRow in lstNotes}), 6)
        self.assertEqual(len({dctRow["note_timestamp"] for dctRow in lstNotes}), len(lstNotes))

    def testContactDetailsAreFictional(self):
        seed_data.seedDatabase(self.strDb)
        for dctCustomer in customer_service.searchCustomers("", True, self.strDb):
            self.assertTrue(dctCustomer["email"].endswith("example.com"), dctCustomer["email"])
            self.assertRegex(dctCustomer["phone"], r"^\(931\) 555-01\d\d$")
            self.assertTrue(re.search(r"Sample|Demo|Placeholder|Fictional|Example", dctCustomer["street_address"]),
                            dctCustomer["street_address"])

    def testSeedRefusesWhenDataExists(self):
        initializeDatabase(self.strDb)
        customer_service.createCustomer({
            "first_name": "Real", "last_name": "Record", "company_name": "", "email": "real@example.com",
            "phone": "9315550199", "street_address": "1 Sample St", "city": "Cookeville", "state": "TN",
            "zip_code": "38501", "customer_type": "Individual"}, self.strDb)
        with self.assertRaises(seed_data.SeedAbortedError):
            seed_data.seedDatabase(self.strDb)
        self.assertEqual(dashboard_repository.countAllRecords(self.strDb)["customers"], 1)
        with redirect_stdout(io.StringIO()):                                # keep test output tidy
            self.assertEqual(seed_data.main(["--db", self.strDb]), 1)      # command line refuses too

    def testResetBacksUpInsteadOfDeleting(self):
        seed_data.seedDatabase(self.strDb)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(seed_data.main(["--db", self.strDb, "--reset", "--yes"]), 0)
        lstBackups = [strName for strName in os.listdir(self.objTempDir.name) if ".backup-" in strName]
        self.assertEqual(len(lstBackups), 1)
        strBackup = os.path.join(self.objTempDir.name, lstBackups[0])
        self.assertEqual(dashboard_repository.countAllRecords(strBackup)["customers"], 6)   # old data kept
        self.assertEqual(dashboard_repository.countAllRecords(self.strDb)["customers"], 6)  # fresh seed

    def testSeededDataPassesTheAppsOwnValidation(self):
        """Every seeded customer can be re-saved through the normal edit rules unchanged."""
        seed_data.seedDatabase(self.strDb)
        for dctCustomer in customer_service.searchCustomers("", True, self.strDb):
            try:
                customer_service.validateCustomerInput(dctCustomer)
            except ValidationError as objError:
                self.fail("{}: {}".format(dctCustomer["email"], objError.strMessage))


if __name__ == "__main__":
    unittest.main()
