"""
order_repository.py — SQL for the orders and order_status_history tables.

Reads (fetch...) open their own connection. Writes named "...InTransaction"
take an objConn that is already inside db_manager.runTransaction(), so a
service can save several steps as ONE all-or-nothing unit, for example:
    accept quote + create order + first history row      (quote_service)
    change order status + add status-history row          (order_service)

There is intentionally NO delete function, and status history rows are never
updated (a database trigger blocks both as a second safeguard).
"""

from database.customer_repository import escapeLikeText
from database.db_manager import fetchAllRows, fetchOneRow

# Orders in these statuses are finished; every other status counts as "open".
tplClosedOrderStatuses = ("Delivered", "Cancelled")


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def listOrdersForCustomer(strCustomerId, strDatabasePath=None):
    """Return one customer's orders, newest first (read-only)."""
    strSql = (
        "SELECT order_id, order_number, project_name, service_type, order_amount_cents, "
        "estimated_completion_date, order_status, date_created "
        "FROM orders WHERE customer_id = ? "
        "ORDER BY date_created DESC, order_number DESC;"
    )
    return fetchAllRows(strSql, (strCustomerId,), strDatabasePath)


def countOpenOrdersForCustomer(strCustomerId, strDatabasePath=None):
    """Return how many of this customer's orders are not yet Delivered or Cancelled."""
    strSql = (
        "SELECT COUNT(*) AS intOpenOrders FROM orders "
        "WHERE customer_id = ? AND order_status NOT IN (?, ?);"
    )
    tplParams = (strCustomerId,) + tplClosedOrderStatuses
    return fetchOneRow(strSql, tplParams, strDatabasePath)["intOpenOrders"]


def getOrderByQuoteId(strQuoteId, strDatabasePath=None):
    """Return the order created from a quote (or None if the quote has no order)."""
    strSql = (
        "SELECT order_id, order_number, order_status, date_created "
        "FROM orders WHERE quote_id = ?;"
    )
    return fetchOneRow(strSql, (strQuoteId,), strDatabasePath)


def getOrderById(strOrderId, strDatabasePath=None):
    """Return one order with its customer's details and quote number, or None."""
    strSql = (
        "SELECT o.order_id, o.order_number, o.quote_id, o.customer_id, o.project_name, "
        "o.project_description, o.service_type, o.order_amount_cents, "
        "o.estimated_completion_date, o.order_status, o.date_created, o.last_status_change, "
        "q.quote_number, c.first_name, c.last_name, c.company_name, c.email, c.phone, "
        "c.street_address, c.city, c.state, c.zip_code, c.customer_status "
        "FROM orders AS o "
        "JOIN customers AS c ON c.customer_id = o.customer_id "
        "JOIN quotes AS q ON q.quote_id = o.quote_id "
        "WHERE o.order_id = ?;"
    )
    return fetchOneRow(strSql, (strOrderId,), strDatabasePath)


def searchOrders(strSearchText="", tplStatuses=(), strDatabasePath=None):
    """
    Find orders whose order number, project name, customer name, or company
    CONTAINS the search text (case-insensitive).

    tplStatuses limits the results to one or two statuses, e.g. ("In-Progress",)
    or ("Accepted", "Scheduled"). An empty tuple means all statuses.
    Most recently changed first.
    """
    if len(tplStatuses) > 2:
        raise ValueError("searchOrders supports at most two statuses at once.")
    # Pad to exactly two values so the SQL text never changes:
    # ("In-Progress",) -> ("In-Progress", "In-Progress")
    tplTwoStatuses = (tuple(tplStatuses) * 2)[:2] if tplStatuses else ("", "")
    strPattern = "%" + escapeLikeText(strSearchText.strip()) + "%"   # a VALUE, not SQL
    strSql = (
        "SELECT o.order_id, o.order_number, o.customer_id, o.project_name, o.service_type, "
        "o.order_amount_cents, o.estimated_completion_date, o.order_status, o.date_created, "
        "o.last_status_change, c.first_name, c.last_name, c.company_name "
        "FROM orders AS o JOIN customers AS c ON c.customer_id = o.customer_id "
        "WHERE (? = 0 OR o.order_status = ? OR o.order_status = ?) "
        "AND (o.order_number LIKE ? ESCAPE '\\' "
        "     OR o.project_name LIKE ? ESCAPE '\\' "
        "     OR c.first_name LIKE ? ESCAPE '\\' "
        "     OR c.last_name LIKE ? ESCAPE '\\' "
        "     OR (c.first_name || ' ' || c.last_name) LIKE ? ESCAPE '\\' "
        "     OR c.company_name LIKE ? ESCAPE '\\') "
        "ORDER BY o.last_status_change DESC, o.order_number DESC;"
    )
    tplParams = (1 if tplStatuses else 0,) + tplTwoStatuses + (strPattern,) * 6
    return fetchAllRows(strSql, tplParams, strDatabasePath)


def listStatusHistory(strOrderId, strDatabasePath=None):
    """Return an order's status history, oldest first (the order it happened in)."""
    strSql = (
        "SELECT history_id, previous_status, new_status, changed_at, employee_name, "
        "change_reason FROM order_status_history WHERE order_id = ? "
        "ORDER BY history_id ASC;"
    )
    return fetchAllRows(strSql, (strOrderId,), strDatabasePath)


# ---------------------------------------------------------------------------
# Writes (must be called inside db_manager.runTransaction())
# ---------------------------------------------------------------------------

def getNextOrderNumberInTransaction(objConn, intYear):
    """Return the next readable order number for a year, e.g. "O-2026-0003"."""
    strPrefix = "O-{}-".format(intYear)
    objRow = objConn.execute(
        "SELECT order_number FROM orders WHERE order_number LIKE ? "
        "ORDER BY order_number DESC LIMIT 1;", (strPrefix + "%",)
    ).fetchone()
    intNext = 1 if objRow is None else int(objRow["order_number"][-4:]) + 1
    if intNext > 9999:
        raise ValueError("The yearly order number limit (9999) has been reached.")
    return "{}{:04d}".format(strPrefix, intNext)


def insertOrderInTransaction(objConn, dctOrder):
    """Insert one new order row. dctOrder must contain every column."""
    strSql = (
        "INSERT INTO orders (order_id, order_number, quote_id, customer_id, project_name, "
        "project_description, service_type, order_amount_cents, estimated_completion_date, "
        "order_status, date_created, last_status_change) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
    )
    objConn.execute(strSql, (
        dctOrder["order_id"], dctOrder["order_number"], dctOrder["quote_id"],
        dctOrder["customer_id"], dctOrder["project_name"], dctOrder["project_description"],
        dctOrder["service_type"], dctOrder["order_amount_cents"],
        dctOrder["estimated_completion_date"], dctOrder["order_status"],
        dctOrder["date_created"], dctOrder["last_status_change"],
    ))


def updateOrderStatusInTransaction(objConn, strOrderId, strFromStatus, strToStatus, strChangedAt):
    """
    Move an order from strFromStatus to strToStatus.
    The "AND order_status = ?" condition makes this safe: if the order is no
    longer in strFromStatus (someone else changed it), nothing is updated and
    0 is returned, so the caller can stop instead of skipping a step.
    """
    strSql = (
        "UPDATE orders SET order_status = ?, last_status_change = ? "
        "WHERE order_id = ? AND order_status = ?;"
    )
    objCursor = objConn.execute(strSql, (strToStatus, strChangedAt, strOrderId, strFromStatus))
    return objCursor.rowcount


def insertStatusHistoryInTransaction(objConn, dctHistory):
    """Append one row to the order's status history (rows are never changed)."""
    strSql = (
        "INSERT INTO order_status_history (order_id, previous_status, new_status, changed_at, "
        "employee_name, change_reason) VALUES (?, ?, ?, ?, ?, ?);"
    )
    objConn.execute(strSql, (
        dctHistory["order_id"], dctHistory["previous_status"], dctHistory["new_status"],
        dctHistory["changed_at"], dctHistory["employee_name"], dctHistory["change_reason"],
    ))
