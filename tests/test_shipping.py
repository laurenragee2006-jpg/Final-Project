"""
test_shipping.py — Tests for shipping rules and the "no Shipped without shipping
details" guard (Phase 7).

Run from the project folder:
    python3 -m unittest discover -s tests -t . -v
"""

import sqlite3
import unittest
from datetime import date, timedelta

from database.db_manager import getConnection
from logic import shipping_service
from logic.errors import BusinessRuleError, ValidationError
from tests.test_order_status import OrderTestCase


def fmt(objDate):
    return objDate.strftime("%m/%d/%Y")


class ShippingTestCase(OrderTestCase):

    def readyOrder(self):
        """Create an order and move it to Ready To Ship."""
        strOrderId = self.createOrder()
        for strStatus in ("Scheduled", "In-Progress", "Ready To Ship"):
            self.change(strOrderId, strStatus)
        return strOrderId


class TestShippingRules(ShippingTestCase):

    def testSaveStoresCleanValues(self):
        strOrderId = self.readyOrder()
        blnCreated = self.saveShipment(strOrderId, shipping_cost="$1,015.5", ship_state="tn",
                                       ship_zip="385011234", shipping_notes="  Leave at dock ")
        self.assertTrue(blnCreated)
        dctShipment = shipping_service.getShipment(strOrderId, self.strDb)
        self.assertEqual(dctShipment["shipping_cost_cents"], 101550)
        self.assertEqual((dctShipment["ship_state"], dctShipment["ship_zip"]), ("TN", "38501-1234"))
        self.assertEqual(dctShipment["shipping_date"], date.today().isoformat())
        self.assertEqual(dctShipment["shipping_notes"], "Leave at dock")
        self.assertIsNone(dctShipment["carrier_other_name"])

    def testSecondSaveUpdatesTheSameShipment(self):
        strOrderId = self.readyOrder()
        self.assertTrue(self.saveShipment(strOrderId))
        self.assertFalse(self.saveShipment(strOrderId, carrier="FedEx", tracking_number="7777"))
        objConn = getConnection(self.strDb)
        try:
            self.assertEqual(objConn.execute("SELECT COUNT(*) FROM shipments;").fetchone()[0], 1)
        finally:
            objConn.close()
        self.assertEqual(shipping_service.getShipment(strOrderId, self.strDb)["carrier"], "FedEx")

    def testZeroCostAllowedNegativeAndTextBlocked(self):
        strOrderId = self.readyOrder()
        self.saveShipment(strOrderId, shipping_cost="0")
        self.assertEqual(shipping_service.getShipment(strOrderId, self.strDb)["shipping_cost_cents"], 0)
        for strCost in ("-1", "-0.01", "abc", "12.345", ""):
            with self.assertRaises(ValidationError, msg=strCost) as objContext:
                self.saveShipment(strOrderId, shipping_cost=strCost)
            self.assertIn("shipping_cost", objContext.exception.dctFieldErrors)

    def testTrackingRequiredForEveryCarrierIncludingOther(self):
        strOrderId = self.readyOrder()
        for strCarrier in ("UPS", "FedEx", "USPS", "Other"):
            with self.assertRaises(ValidationError, msg=strCarrier) as objContext:
                self.saveShipment(strOrderId, carrier=strCarrier, carrier_other_name="Courier",
                                  tracking_number="   ")
            self.assertIn("N/A - Local Pickup", objContext.exception.dctFieldErrors["tracking_number"])
        self.saveShipment(strOrderId, carrier="Other", carrier_other_name="Hand delivery",
                          tracking_number="N/A - Local Pickup")
        dctShipment = shipping_service.getShipment(strOrderId, self.strDb)
        self.assertEqual(shipping_service.formatCarrier(dctShipment), "Other — Hand delivery")

    def testOtherCarrierRequiresName(self):
        strOrderId = self.readyOrder()
        with self.assertRaises(ValidationError) as objContext:
            self.saveShipment(strOrderId, carrier="Other", carrier_other_name="")
        self.assertIn("carrier_other_name", objContext.exception.dctFieldErrors)
        with self.assertRaises(ValidationError):
            self.saveShipment(strOrderId, carrier="DHL")

    def testShipDateRules(self):
        strOrderId = self.readyOrder()
        with self.assertRaises(ValidationError) as objContext:
            self.saveShipment(strOrderId, shipping_date=fmt(date.today() - timedelta(days=1)))
        self.assertIn("earlier than the date the order was accepted",
                      objContext.exception.dctFieldErrors["shipping_date"])
        for strBad in ("2026-12-01", "02/30/2027", ""):
            with self.assertRaises(ValidationError):
                self.saveShipment(strOrderId, shipping_date=strBad)
        # Future date: a warning, not an error.
        dctInput = {"shipping_date": fmt(date.today() + timedelta(days=3)), "carrier": "USPS",
                    "carrier_other_name": "", "tracking_number": "9400", "shipping_cost": "8",
                    "ship_street": "1 St", "ship_city": "Cookeville", "ship_state": "TN",
                    "ship_zip": "38501", "shipping_notes": ""}
        lstWarnings = shipping_service.getShipmentWarnings(strOrderId, dctInput, self.strDb)
        self.assertEqual(len(lstWarnings), 1)
        self.assertIn("in the future", lstWarnings[0])
        shipping_service.saveShipment(strOrderId, dctInput, self.strDb)

    def testAddressValidation(self):
        strOrderId = self.readyOrder()
        with self.assertRaises(ValidationError) as objContext:
            self.saveShipment(strOrderId, ship_street=" ", ship_city="", ship_state="XX", ship_zip="385")
        self.assertEqual(set(objContext.exception.dctFieldErrors),
                         {"ship_street", "ship_city", "ship_state", "ship_zip"})

    def testDefaultAddressComesFromCustomer(self):
        strOrderId = self.readyOrder()
        dctOrder = shipping_service.getOrderForShipping(strOrderId, self.strDb)
        self.assertEqual(shipping_service.getDefaultShippingAddress(dctOrder),
                         {"ship_street": "7 Demo Ave", "ship_city": "Cookeville",
                          "ship_state": "TN", "ship_zip": "38501"})


class TestShippingGuards(ShippingTestCase):

    def testShippingOnlyEditableWhenReadyToShip(self):
        strOrderId = self.createOrder()
        for strStatus in (None, "Scheduled", "In-Progress"):
            if strStatus:
                self.change(strOrderId, strStatus)
            with self.assertRaises(BusinessRuleError) as objContext:
                self.saveShipment(strOrderId)
            self.assertIn("only be entered when the order is Ready To Ship", objContext.exception.strMessage)

    def testCannotShipWithoutSavedShippingDetails(self):
        strOrderId = self.readyOrder()
        with self.assertRaises(BusinessRuleError) as objContext:
            self.change(strOrderId, "Shipped")
        self.assertIn("Save the shipping details first", objContext.exception.strMessage)
        self.assertEqual(self.status(strOrderId), "Ready To Ship")
        self.saveShipment(strOrderId)
        self.change(strOrderId, "Shipped")
        self.assertEqual(self.status(strOrderId), "Shipped")

    def testShipmentLockedAfterShippedButStillReadable(self):
        strOrderId = self.readyOrder()
        self.saveShipment(strOrderId, tracking_number="ORIGINAL")
        self.change(strOrderId, "Shipped")
        with self.assertRaises(BusinessRuleError) as objContext:
            self.saveShipment(strOrderId, tracking_number="CHANGED")
        self.assertIn("locked", objContext.exception.strMessage)
        self.change(strOrderId, "Delivered")
        with self.assertRaises(BusinessRuleError):
            self.saveShipment(strOrderId, tracking_number="CHANGED")
        self.assertEqual(shipping_service.getShipment(strOrderId, self.strDb)["tracking_number"], "ORIGINAL")

    def testCancelledOrderKeepsShipmentReadOnly(self):
        strOrderId = self.readyOrder()
        self.saveShipment(strOrderId)
        self.change(strOrderId, "Cancelled", "Customer cancelled before pickup.")
        with self.assertRaises(BusinessRuleError):
            self.saveShipment(strOrderId)
        self.assertIsNotNone(shipping_service.getShipment(strOrderId, self.strDb))

    def testShippingListShowsOnlyShippingStages(self):
        strEarly = self.createOrder()                                # Accepted: not listed
        strReady = self.readyOrder()                                 # listed, no shipment yet
        strShipped = self.readyOrder()
        self.saveShipment(strShipped, tracking_number="TRACK-123")
        self.change(strShipped, "Shipped")
        lstRows = shipping_service.searchShippingOrders("", "", self.strDb)
        self.assertEqual([dctRow["order_id"] for dctRow in lstRows], [strReady, strShipped])   # Ready To Ship first
        self.assertIsNone(lstRows[0]["shipment_id"])
        self.assertNotIn(strEarly, [dctRow["order_id"] for dctRow in lstRows])
        self.assertEqual([dctRow["order_id"] for dctRow in shipping_service.searchShippingOrders("track-1", "", self.strDb)],
                         [strShipped])
        self.assertEqual([dctRow["order_id"] for dctRow in shipping_service.searchShippingOrders("", "Shipped", self.strDb)],
                         [strShipped])

    def testShipmentsCannotBeDeleted(self):
        strOrderId = self.readyOrder()
        self.saveShipment(strOrderId)
        objConn = getConnection(self.strDb)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                objConn.execute("DELETE FROM shipments WHERE order_id = ?;", (strOrderId,))
        finally:
            objConn.close()


if __name__ == "__main__":
    unittest.main()
