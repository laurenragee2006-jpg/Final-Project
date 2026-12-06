"""
shipment_repository.py — All SQL for the shipments table.

One shipment per order (the order_id column is UNIQUE). Shipments are never
deleted: there is no delete function, and a database trigger blocks DELETE.
Whether a shipment may still be EDITED (only while the order is Ready To Ship)
is decided by logic/shipping_service.py before these functions are called.
"""

from database.customer_repository import escapeLikeText
from database.db_manager import fetchAllRows, fetchOneRow

def getShipmentByOrderId(strOrderId, strDatabasePath=None):
    """Return the shipment for an order, or None if no shipping details are saved yet."""
    strSql = (
        "SELECT shipment_id, order_id, shipping_date, carrier, carrier_other_name, "
        "tracking_number, shipping_cost_cents, ship_street, ship_city, ship_state, ship_zip, "
        "shipping_notes, date_created, date_updated "
        "FROM shipments WHERE order_id = ?;"
    )
    return fetchOneRow(strSql, (strOrderId,), strDatabasePath)


def searchShippingOrders(strSearchText="", strStatusFilter="", strDatabasePath=None):
    """
    List orders that are Ready To Ship, Shipped, or Delivered, together with
    their shipping details (if any have been saved yet). LEFT JOIN keeps
    Ready To Ship orders that have no shipment row yet.

    Search matches order number, project, customer name, company, or tracking number.
    strStatusFilter = "" means all three statuses.
    """
    strPattern = "%" + escapeLikeText(strSearchText.strip()) + "%"   # a VALUE, not SQL
    strSql = (
        "SELECT o.order_id, o.order_number, o.project_name, o.order_status, "
        "o.last_status_change, c.first_name, c.last_name, c.company_name, "
        "s.shipment_id, s.shipping_date, s.carrier, s.carrier_other_name, s.tracking_number, "
        "s.shipping_cost_cents "
        "FROM orders AS o "
        "JOIN customers AS c ON c.customer_id = o.customer_id "
        "LEFT JOIN shipments AS s ON s.order_id = o.order_id "
        "WHERE o.order_status IN (?, ?, ?) "
        "AND (? = '' OR o.order_status = ?) "
        "AND (o.order_number LIKE ? ESCAPE '\\' "
        "     OR o.project_name LIKE ? ESCAPE '\\' "
        "     OR c.first_name LIKE ? ESCAPE '\\' "
        "     OR c.last_name LIKE ? ESCAPE '\\' "
        "     OR (c.first_name || ' ' || c.last_name) LIKE ? ESCAPE '\\' "
        "     OR c.company_name LIKE ? ESCAPE '\\' "
        "     OR s.tracking_number LIKE ? ESCAPE '\\') "
        "ORDER BY CASE o.order_status WHEN 'Ready To Ship' THEN 0 WHEN 'Shipped' THEN 1 ELSE 2 END, "
        "o.last_status_change DESC;"
    )
    tplParams = ("Ready To Ship", "Shipped", "Delivered", strStatusFilter, strStatusFilter) + \
        (strPattern,) * 7
    return fetchAllRows(strSql, tplParams, strDatabasePath)


# ---------------------------------------------------------------------------
# Writes (must be called inside db_manager.runTransaction())
# ---------------------------------------------------------------------------

def getOrderStatusInTransaction(objConn, strOrderId):
    """Read an order's CURRENT status inside the transaction (or None if missing)."""
    objRow = objConn.execute("SELECT order_status FROM orders WHERE order_id = ?;",
                             (strOrderId,)).fetchone()
    return objRow["order_status"] if objRow else None


def insertShipmentInTransaction(objConn, dctShipment):
    """Insert the first (and only) shipment row for an order."""
    strSql = (
        "INSERT INTO shipments (shipment_id, order_id, shipping_date, carrier, "
        "carrier_other_name, tracking_number, shipping_cost_cents, ship_street, ship_city, "
        "ship_state, ship_zip, shipping_notes, date_created, date_updated) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
    )
    objConn.execute(strSql, (
        dctShipment["shipment_id"], dctShipment["order_id"], dctShipment["shipping_date"],
        dctShipment["carrier"], dctShipment["carrier_other_name"], dctShipment["tracking_number"],
        dctShipment["shipping_cost_cents"], dctShipment["ship_street"], dctShipment["ship_city"],
        dctShipment["ship_state"], dctShipment["ship_zip"], dctShipment["shipping_notes"],
        dctShipment["date_created"], dctShipment["date_updated"],
    ))


def updateShipmentInTransaction(objConn, strOrderId, dctShipment):
    """Replace the editable shipping details for an order. Returns rows changed."""
    strSql = (
        "UPDATE shipments SET shipping_date = ?, carrier = ?, carrier_other_name = ?, "
        "tracking_number = ?, shipping_cost_cents = ?, ship_street = ?, ship_city = ?, "
        "ship_state = ?, ship_zip = ?, shipping_notes = ?, date_updated = ? "
        "WHERE order_id = ?;"
    )
    objCursor = objConn.execute(strSql, (
        dctShipment["shipping_date"], dctShipment["carrier"], dctShipment["carrier_other_name"],
        dctShipment["tracking_number"], dctShipment["shipping_cost_cents"],
        dctShipment["ship_street"], dctShipment["ship_city"], dctShipment["ship_state"],
        dctShipment["ship_zip"], dctShipment["shipping_notes"], dctShipment["date_updated"],
        strOrderId,
    ))
    return objCursor.rowcount
