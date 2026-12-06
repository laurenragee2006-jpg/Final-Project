"""
order_service.py — Business rules for orders and their status history.

Orders are created only by accepting a quote (quote_service.acceptQuote).
After that, the only thing that changes on an order is its STATUS, and every
change follows logic/status_rules.py:

    Accepted → Scheduled → In-Progress → Ready To Ship → Shipped → Delivered
    (Cancel from Accepted / Scheduled / In-Progress / Ready To Ship; reason required)

changeOrderStatus() is the ONE function that changes a status. In a single
transaction it updates the order AND appends a row to order_status_history
(previous status, new status, time, employee, notes/reason). If either step
fails, both are rolled back, so the history always matches the order.

Orders and history are never deleted or edited.
"""

import logging
import sqlite3

import config
from database import dashboard_repository, order_repository
from database.db_manager import runTransaction
from logic import shipping_service, status_rules
from logic.errors import BusinessRuleError, DatabaseError, NotFoundError, ValidationError
from validation import validators

objLogger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def getOrder(strOrderId, strDatabasePath=None):
    """Return one order (with customer and quote details), or raise NotFoundError."""
    try:
        dctOrder = order_repository.getOrderById(strOrderId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading order %s", strOrderId)
        raise DatabaseError()
    if dctOrder is None:
        raise NotFoundError("That order could not be found. Please search for it again.")
    return dctOrder


def searchOrders(strSearchText="", strStatusFilter="", strDatabasePath=None):
    """
    Search by order number, project, customer name, or company.
    strStatusFilter may be "" (all), one status, or a named group such as
    "Accepted + Scheduled" (see status_rules.dctOrderFilterGroups).
    """
    strStatus = validators.cleanText(strStatusFilter)
    if strStatus in status_rules.dctOrderFilterGroups:
        tplStatuses = status_rules.dctOrderFilterGroups[strStatus]
    elif strStatus in config.tplOrderStatuses:
        tplStatuses = (strStatus,)
    else:
        tplStatuses = ()            # blank or unknown filter -> all statuses
    try:
        return order_repository.searchOrders(validators.cleanText(strSearchText), tplStatuses,
                                             strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while searching orders")
        raise DatabaseError()


def getStatusHistory(strOrderId, strDatabasePath=None):
    """Return every status change for an order, oldest first."""
    try:
        return order_repository.listStatusHistory(strOrderId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading history for order %s", strOrderId)
        raise DatabaseError()


def getDashboardMetrics(strDatabasePath=None):
    """
    Live numbers for the Operational Dashboard, read in one query:
        intActiveCustomers / intInactiveCustomers
        intPendingQuotes                         (Outstanding Quotes)
        intAcceptedOrders + intScheduledOrders   (Accepted Orders card = intAcceptedTotal)
        intInProgressOrders                      (Orders in Production)
        intReadyToShipOrders, intReadyMissingShipping
        intShippedOrders
    """
    try:
        dctCounts = dashboard_repository.getDashboardCounts(strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading dashboard metrics")
        raise DatabaseError()
    dctCounts["intAcceptedTotal"] = dctCounts["intAcceptedOrders"] + dctCounts["intScheduledOrders"]
    return dctCounts


def getRecentActivity(intLimit=8, strDatabasePath=None):
    """The newest order status changes, for the dashboard's activity table."""
    try:
        return dashboard_repository.listRecentStatusChanges(intLimit, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading recent activity")
        raise DatabaseError()


def formatOrderCustomer(dctOrder):
    """'Taylor O'Neil (Hippo Test Fixtures)' for lists and headers."""
    strName = "{} {}".format(dctOrder["first_name"], dctOrder["last_name"])
    if dctOrder.get("company_name"):
        strName += " ({})".format(dctOrder["company_name"])
    return strName


# ---------------------------------------------------------------------------
# Status changes
# ---------------------------------------------------------------------------

def changeOrderStatus(strOrderId, strNewStatus, strEmployeeName, strNotes="", strDatabasePath=None):
    """
    Move an order to strNewStatus, following the approved rules.

    strEmployeeName  required for every change (recorded in the history)
    strNotes         optional note; REQUIRED as the reason when cancelling

    Raises ValidationError (bad input), BusinessRuleError (rule broken, e.g.
    skipping a step or shipping without shipping details), NotFoundError,
    or DatabaseError. Returns the new status on success.
    """
    # 1. Check the typed input.
    dctErrors = {}
    strEmployee, strError = validators.validateRequiredText(strEmployeeName, "Employee Name")
    if strError:
        dctErrors["employee_name"] = strError
    strNewStatus = validators.cleanText(strNewStatus)
    if strNewStatus not in config.tplOrderStatuses:
        dctErrors["new_status"] = "Please choose a valid status."
    strNote, strError = validators.validateOptionalText(strNotes, "Notes")
    if strError:
        dctErrors["notes"] = strError
    elif strNewStatus == "Cancelled" and not strNote:
        dctErrors["notes"] = "A cancellation reason is required. Explain why the order is cancelled."
    if dctErrors:
        raise ValidationError(dctErrors)

    # 2. Check the lifecycle rules against the order's current status.
    dctOrder = getOrder(strOrderId, strDatabasePath)
    strCurrentStatus = dctOrder["order_status"]
    if not status_rules.canTransition(strCurrentStatus, strNewStatus):
        raise BusinessRuleError(status_rules.explainBlockedTransition(strCurrentStatus, strNewStatus))

    # 3. Shipping guard: Shipped requires saved, complete shipping details.
    if strNewStatus == "Shipped":
        lstMissing = shipping_service.getMissingShippingInfo(strOrderId, strDatabasePath)
        if lstMissing:
            raise BusinessRuleError(
                "Order {} cannot be marked Shipped yet. Save the shipping details first.\n\n"
                "Missing: {}".format(dctOrder["order_number"], ", ".join(lstMissing)))

    # 4. Save the change and its history row together (all or nothing).
    strNow = validators.getCurrentTimestamp()
    try:
        with runTransaction(strDatabasePath) as objConn:
            intChanged = order_repository.updateOrderStatusInTransaction(
                objConn, strOrderId, strCurrentStatus, strNewStatus, strNow)
            if intChanged != 1:
                # The order changed after we loaded it (e.g. in another window).
                raise BusinessRuleError("This order was changed by someone else. Please reopen "
                                        "it and try again.")
            order_repository.insertStatusHistoryInTransaction(objConn, {
                "order_id": strOrderId,
                "previous_status": strCurrentStatus,
                "new_status": strNewStatus,
                "changed_at": strNow,
                "employee_name": strEmployee,
                "change_reason": strNote,
            })
    except sqlite3.IntegrityError:
        objLogger.exception("Status change for order %s rejected by a database rule", strOrderId)
        raise BusinessRuleError("The status change could not be saved because it breaks a "
                                "database rule. No changes were made.")
    except sqlite3.Error:
        objLogger.exception("Database error while changing status of order %s", strOrderId)
        raise DatabaseError()
    return strNewStatus
