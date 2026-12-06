"""
dashboard_repository.py — Read-only queries behind the Operational Dashboard.

getDashboardCounts() gathers every number on the dashboard in ONE SQL
statement, so all six cards describe the same moment in time (they can't
disagree because a record changed between two separate queries).
"""

from database.db_manager import fetchAllRows, fetchOneRow


def getDashboardCounts(strDatabasePath=None):
    """
    Return a dictionary of live counts, for example:
        {"intActiveCustomers": 5, "intInactiveCustomers": 1, "intPendingQuotes": 2, ...}
    Every status value is passed through a ? placeholder.
    """
    strSql = (
        "SELECT "
        "(SELECT COUNT(*) FROM customers WHERE customer_status = ?) AS intActiveCustomers, "
        "(SELECT COUNT(*) FROM customers WHERE customer_status = ?) AS intInactiveCustomers, "
        "(SELECT COUNT(*) FROM quotes WHERE quote_status = ?) AS intPendingQuotes, "
        "(SELECT COUNT(*) FROM orders WHERE order_status = ?) AS intAcceptedOrders, "
        "(SELECT COUNT(*) FROM orders WHERE order_status = ?) AS intScheduledOrders, "
        "(SELECT COUNT(*) FROM orders WHERE order_status = ?) AS intInProgressOrders, "
        "(SELECT COUNT(*) FROM orders WHERE order_status = ?) AS intReadyToShipOrders, "
        "(SELECT COUNT(*) FROM orders AS o WHERE o.order_status = ? "
        "   AND NOT EXISTS (SELECT 1 FROM shipments AS s WHERE s.order_id = o.order_id)) "
        "   AS intReadyMissingShipping, "
        "(SELECT COUNT(*) FROM orders WHERE order_status = ?) AS intShippedOrders;"
    )
    tplParams = ("Active", "Inactive", "Pending", "Accepted", "Scheduled", "In-Progress",
                 "Ready To Ship", "Ready To Ship", "Shipped")
    return fetchOneRow(strSql, tplParams, strDatabasePath)


def listRecentStatusChanges(intLimit=8, strDatabasePath=None):
    """Return the most recent order status changes (newest first) for the activity table."""
    strSql = (
        "SELECT h.history_id, h.order_id, h.previous_status, h.new_status, h.changed_at, "
        "h.employee_name, o.order_number, o.project_name, c.first_name, c.last_name, "
        "c.company_name "
        "FROM order_status_history AS h "
        "JOIN orders AS o ON o.order_id = h.order_id "
        "JOIN customers AS c ON c.customer_id = o.customer_id "
        "ORDER BY h.changed_at DESC, h.history_id DESC LIMIT ?;"
    )
    return fetchAllRows(strSql, (intLimit,), strDatabasePath)


def countAllRecords(strDatabasePath=None):
    """Total rows in every table (used by the seed script's "is it empty?" check)."""
    strSql = (
        "SELECT "
        "(SELECT COUNT(*) FROM customers) AS customers, "
        "(SELECT COUNT(*) FROM customer_notes) AS customer_notes, "
        "(SELECT COUNT(*) FROM quotes) AS quotes, "
        "(SELECT COUNT(*) FROM orders) AS orders, "
        "(SELECT COUNT(*) FROM order_status_history) AS order_status_history, "
        "(SELECT COUNT(*) FROM shipments) AS shipments;"
    )
    return fetchOneRow(strSql, (), strDatabasePath)


def countByStatus(strDatabasePath=None):
    """Quote and order counts per status, for the seed/verification reports."""
    lstQuotes = fetchAllRows(
        "SELECT quote_status AS status, COUNT(*) AS total FROM quotes "
        "GROUP BY quote_status ORDER BY quote_status;", (), strDatabasePath)
    lstOrders = fetchAllRows(
        "SELECT order_status AS status, COUNT(*) AS total FROM orders "
        "GROUP BY order_status ORDER BY order_status;", (), strDatabasePath)
    return lstQuotes, lstOrders
