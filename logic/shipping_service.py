"""
shipping_service.py — Business rules for shipping an order.

Rules (approved in docs/PLAN.md and Phase 1 decisions):
  * Shipping details can be entered or edited ONLY while the order is
    Ready To Ship. After the order is Shipped they are locked (read-only).
  * One shipment per order.
  * Required: shipping date, carrier (+ carrier name if "Other"), tracking
    number for EVERY carrier (e.g. "N/A - Local Pickup"), cost of $0.00 or
    more, and a full valid address. Shipping notes are optional.
  * Ship date cannot be earlier than the date the order was accepted.
    A future ship date is allowed but triggers a "Save anyway?" warning.
  * An order cannot be marked Shipped until these details are saved
    (order_service calls getMissingShippingInfo() before allowing it).

Money: the cost box text -> fltShippingCost (dollars) -> intShippingCostCents.
"""

import logging
import sqlite3
import uuid
from datetime import date

import config
from database import order_repository, shipment_repository
from database.db_manager import runTransaction
from logic.errors import BusinessRuleError, DatabaseError, NotFoundError, ValidationError
from validation import validators

objLogger = logging.getLogger(__name__)

# Labels used in "missing information" messages.
dctRequiredShippingLabels = {
    "shipping_date": "Shipping Date",
    "carrier": "Carrier",
    "tracking_number": "Tracking Number",
    "shipping_cost_cents": "Shipping Cost",
    "ship_street": "Street Address",
    "ship_city": "City",
    "ship_state": "State",
    "ship_zip": "ZIP Code",
}


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def getOrderForShipping(strOrderId, strDatabasePath=None):
    """Return the order (with customer address), or raise NotFoundError."""
    try:
        dctOrder = order_repository.getOrderById(strOrderId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading order %s for shipping", strOrderId)
        raise DatabaseError()
    if dctOrder is None:
        raise NotFoundError("That order could not be found. Please search for it again.")
    return dctOrder


def getShipment(strOrderId, strDatabasePath=None):
    """Return the saved shipping details for an order, or None if none are saved yet."""
    try:
        return shipment_repository.getShipmentByOrderId(strOrderId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading shipment for order %s", strOrderId)
        raise DatabaseError()


def canEditShipping(dctOrder):
    """Shipping details may only be entered or changed while the order is Ready To Ship."""
    return dctOrder["order_status"] == "Ready To Ship"


def getDefaultShippingAddress(dctOrder):
    """Pre-fill the form with the customer's address (the employee can change it)."""
    return {
        "ship_street": dctOrder["street_address"],
        "ship_city": dctOrder["city"],
        "ship_state": dctOrder["state"],
        "ship_zip": dctOrder["zip_code"],
    }


def searchShippingOrders(strSearchText="", strStatusFilter="", strDatabasePath=None):
    """Orders that are Ready To Ship, Shipped, or Delivered, with any shipping details."""
    strStatus = validators.cleanText(strStatusFilter)
    if strStatus not in ("", "Ready To Ship", "Shipped", "Delivered"):
        strStatus = ""
    try:
        return shipment_repository.searchShippingOrders(
            validators.cleanText(strSearchText), strStatus, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while searching shipments")
        raise DatabaseError()


def formatCarrier(dctShipment):
    """'UPS' or 'Other — Local courier' for display."""
    if not dctShipment or not dctShipment.get("carrier"):
        return ""
    if dctShipment["carrier"] == "Other" and dctShipment.get("carrier_other_name"):
        return "Other — " + dctShipment["carrier_other_name"]
    return dctShipment["carrier"]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validateShipmentInput(dctInput, dctOrder):
    """
    Check every shipping field and return a cleaned dictionary.
    Raises ValidationError listing every problem (keyed by field name).

    dctInput keys (raw form text): shipping_date, carrier, carrier_other_name,
    tracking_number, shipping_cost, ship_street, ship_city, ship_state,
    ship_zip, shipping_notes.
    """
    dctClean = {}
    dctErrors = {}

    # Ship date: real MM/DD/YYYY date, not before the order was accepted.
    strShipDate, strError = validators.validateDate(dctInput.get("shipping_date"), "Shipping Date")
    if strError:
        dctErrors["shipping_date"] = strError
    else:
        strAcceptedDate = dctOrder["date_created"][:10]          # "YYYY-MM-DD HH:MM:SS" -> date part
        if strShipDate < strAcceptedDate:
            dctErrors["shipping_date"] = (
                "Shipping Date cannot be earlier than the date the order was accepted ({})."
                .format(validators.formatIsoDateForDisplay(strAcceptedDate)))
        else:
            dctClean["shipping_date"] = strShipDate

    # Carrier, plus a carrier name when "Other" is chosen.
    strCarrier, strError = validators.validateChoice(dctInput.get("carrier"), config.tplCarriers, "Carrier")
    if strError:
        dctErrors["carrier"] = strError
    else:
        dctClean["carrier"] = strCarrier
    if strCarrier == "Other":
        strOtherName, strError = validators.validateRequiredText(
            dctInput.get("carrier_other_name"), "Carrier Name")
        if strError:
            dctErrors["carrier_other_name"] = strError + " (required when the carrier is Other)"
        else:
            dctClean["carrier_other_name"] = strOtherName
    else:
        dctClean["carrier_other_name"] = None       # only stored for "Other"

    # Tracking number: required for EVERY carrier.
    strTracking, strError = validators.validateRequiredText(
        dctInput.get("tracking_number"), "Tracking Number")
    if strError:
        dctErrors["tracking_number"] = (strError + " For hand delivery or pickup, enter "
                                        "\"N/A - Local Pickup\".")
    else:
        dctClean["tracking_number"] = strTracking

    # Cost: $0.00 allowed; text -> fltShippingCost -> intShippingCostCents.
    fltShippingCost, strError = validators.validateMoney(
        dctInput.get("shipping_cost"), "Shipping Cost", blnAllowZero=True)
    if strError:
        dctErrors["shipping_cost"] = strError
    else:
        intShippingCostCents = validators.convertDollarsToCents(fltShippingCost)
        dctClean["shipping_cost_cents"] = intShippingCostCents

    # Address and notes.
    for strKey, tplResult in (
        ("ship_street", validators.validateRequiredText(dctInput.get("ship_street"), "Street Address")),
        ("ship_city", validators.validateRequiredText(dctInput.get("ship_city"), "City")),
        ("ship_state", validators.validateState(dctInput.get("ship_state"))),
        ("ship_zip", validators.validateZipCode(dctInput.get("ship_zip"))),
        ("shipping_notes", validators.validateOptionalText(dctInput.get("shipping_notes"), "Shipping Notes")),
    ):
        objValue, strError = tplResult
        if strError:
            dctErrors[strKey] = strError
        else:
            dctClean[strKey] = objValue

    if dctErrors:
        raise ValidationError(dctErrors)
    return dctClean


def getShipmentWarnings(strOrderId, dctInput, strDatabasePath=None):
    """Validate (raising ValidationError if invalid) and return warnings, e.g. a future date."""
    dctOrder = getOrderForShipping(strOrderId, strDatabasePath)
    dctClean = validateShipmentInput(dctInput, dctOrder)
    lstWarnings = []
    if dctClean["shipping_date"] > date.today().strftime(config.strDbDateFormat):
        lstWarnings.append("The Shipping Date ({}) is in the future.".format(
            validators.formatIsoDateForDisplay(dctClean["shipping_date"])))
    return lstWarnings


# ---------------------------------------------------------------------------
# Saving
# ---------------------------------------------------------------------------

def saveShipment(strOrderId, dctInput, strDatabasePath=None):
    """
    Create or update the shipping details for an order that is Ready To Ship.
    Returns True if a new shipment was created, False if an existing one was updated.
    """
    dctOrder = getOrderForShipping(strOrderId, strDatabasePath)
    if not canEditShipping(dctOrder):
        raise BusinessRuleError(lockedMessage(dctOrder))
    dctShipment = validateShipmentInput(dctInput, dctOrder)
    strNow = validators.getCurrentTimestamp()
    dctShipment["date_updated"] = strNow

    try:
        with runTransaction(strDatabasePath) as objConn:
            # Re-check the status INSIDE the transaction, so a shipment can't be
            # changed at the same moment the order is being marked Shipped.
            if shipment_repository.getOrderStatusInTransaction(objConn, strOrderId) != "Ready To Ship":
                raise BusinessRuleError(lockedMessage(dctOrder))
            if shipment_repository.updateShipmentInTransaction(objConn, strOrderId, dctShipment) == 1:
                return False
            dctShipment.update({"shipment_id": str(uuid.uuid4()), "order_id": strOrderId,
                                "date_created": strNow})
            shipment_repository.insertShipmentInTransaction(objConn, dctShipment)
            return True
    except sqlite3.IntegrityError:
        objLogger.exception("Shipment for order %s rejected by a database rule", strOrderId)
        raise BusinessRuleError("The shipping details could not be saved because they break a "
                                "database rule. Please review the form and try again.")
    except sqlite3.Error:
        objLogger.exception("Database error while saving shipment for order %s", strOrderId)
        raise DatabaseError()


def lockedMessage(dctOrder):
    if dctOrder["order_status"] in ("Shipped", "Delivered"):
        return ("Order {} is {}. Its shipping details are locked and can only be viewed."
                .format(dctOrder["order_number"], dctOrder["order_status"]))
    return ("Shipping details can only be entered when the order is Ready To Ship "
            "(order {} is {}).".format(dctOrder["order_number"], dctOrder["order_status"]))


def getMissingShippingInfo(strOrderId, strDatabasePath=None):
    """
    Return a list of missing required shipping items (empty list = ready to ship).
    Used by order_service before allowing Ready To Ship -> Shipped.
    """
    dctShipment = getShipment(strOrderId, strDatabasePath)
    if dctShipment is None:
        return ["Shipping details have not been saved yet"]
    lstMissing = []
    for strKey, strLabel in dctRequiredShippingLabels.items():
        objValue = dctShipment.get(strKey)
        if objValue is None or (isinstance(objValue, str) and not objValue.strip()):
            lstMissing.append(strLabel)
    if dctShipment.get("carrier") == "Other" and not (dctShipment.get("carrier_other_name") or "").strip():
        lstMissing.append("Carrier Name")
    return lstMissing
