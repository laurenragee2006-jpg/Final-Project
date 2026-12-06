"""
quote_repository.py — All SQL for the quotes table.

Two kinds of functions live here:
  * Stand-alone reads (fetch...): open their own connection, e.g. the quote list.
  * "InTransaction" writes: take an objConn that is ALREADY inside
    db_manager.runTransaction(). The quote service uses these to group several
    steps into one all-or-nothing unit, for example:
        accept quote  +  create order  +  write first history row
    If any step fails, every step is rolled back together.

There is intentionally NO delete function: quotes are kept forever, and a
database trigger blocks DELETE as a second safeguard.
"""

from database.customer_repository import escapeLikeText
from database.db_manager import fetchAllRows, fetchOneRow


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def listQuotesForCustomer(strCustomerId, strDatabasePath=None):
    """Return one customer's quotes, newest first (customer detail screen)."""
    strSql = (
        "SELECT quote_id, quote_number, project_name, service_type, quote_amount_cents, "
        "quote_date, estimated_completion_date, quote_status "
        "FROM quotes WHERE customer_id = ? "
        "ORDER BY date_created DESC, quote_number DESC;"
    )
    return fetchAllRows(strSql, (strCustomerId,), strDatabasePath)


def getQuoteById(strQuoteId, strDatabasePath=None):
    """Return one quote plus its customer's name and status, or None if not found."""
    strSql = (
        "SELECT q.quote_id, q.quote_number, q.customer_id, q.project_name, "
        "q.project_description, q.service_type, q.quote_amount_cents, q.quote_date, "
        "q.estimated_completion_date, q.quote_status, q.internal_notes, q.date_created, "
        "q.decision_date, c.first_name, c.last_name, c.company_name, c.email, "
        "c.customer_status "
        "FROM quotes AS q JOIN customers AS c ON c.customer_id = q.customer_id "
        "WHERE q.quote_id = ?;"
    )
    return fetchOneRow(strSql, (strQuoteId,), strDatabasePath)


def searchQuotes(strSearchText="", strStatusFilter="", strDatabasePath=None):
    """
    Find quotes whose quote number, project name, customer name, or company
    CONTAINS the search text (case-insensitive), optionally limited to one
    status. An empty strStatusFilter means "all statuses". Newest first.
    """
    # The LIKE pattern is a VALUE passed through a ? placeholder (not SQL text).
    strPattern = "%" + escapeLikeText(strSearchText.strip()) + "%"
    strSql = (
        "SELECT q.quote_id, q.quote_number, q.customer_id, q.project_name, q.service_type, "
        "q.quote_amount_cents, q.quote_date, q.estimated_completion_date, q.quote_status, "
        "q.date_created, c.first_name, c.last_name, c.company_name, c.customer_status "
        "FROM quotes AS q JOIN customers AS c ON c.customer_id = q.customer_id "
        "WHERE (? = '' OR q.quote_status = ?) "
        "AND (q.quote_number LIKE ? ESCAPE '\\' "
        "     OR q.project_name LIKE ? ESCAPE '\\' "
        "     OR c.first_name LIKE ? ESCAPE '\\' "
        "     OR c.last_name LIKE ? ESCAPE '\\' "
        "     OR (c.first_name || ' ' || c.last_name) LIKE ? ESCAPE '\\' "
        "     OR c.company_name LIKE ? ESCAPE '\\') "
        "ORDER BY q.date_created DESC, q.quote_number DESC;"
    )
    tplParams = (strStatusFilter, strStatusFilter) + (strPattern,) * 6
    return fetchAllRows(strSql, tplParams, strDatabasePath)


# ---------------------------------------------------------------------------
# Writes (must be called inside db_manager.runTransaction())
# ---------------------------------------------------------------------------

def getNextQuoteNumberInTransaction(objConn, intYear):
    """
    Return the next readable quote number for a year, e.g. "Q-2026-0007".
    Numbers restart at 0001 each year. Running this inside the same
    transaction as the INSERT means two saves can't receive the same number
    (and the UNIQUE rule on quote_number is a second safeguard).
    """
    strPrefix = "Q-{}-".format(intYear)
    objRow = objConn.execute(
        "SELECT quote_number FROM quotes WHERE quote_number LIKE ? "
        "ORDER BY quote_number DESC LIMIT 1;", (strPrefix + "%",)
    ).fetchone()
    intNext = 1 if objRow is None else int(objRow["quote_number"][-4:]) + 1
    if intNext > 9999:
        raise ValueError("The yearly quote number limit (9999) has been reached.")
    return "{}{:04d}".format(strPrefix, intNext)


def insertQuoteInTransaction(objConn, dctQuote):
    """Insert one new quote row. dctQuote must contain every column."""
    strSql = (
        "INSERT INTO quotes (quote_id, quote_number, customer_id, project_name, "
        "project_description, service_type, quote_amount_cents, quote_date, "
        "estimated_completion_date, quote_status, internal_notes, date_created, decision_date) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
    )
    objConn.execute(strSql, (
        dctQuote["quote_id"], dctQuote["quote_number"], dctQuote["customer_id"],
        dctQuote["project_name"], dctQuote["project_description"], dctQuote["service_type"],
        dctQuote["quote_amount_cents"], dctQuote["quote_date"],
        dctQuote["estimated_completion_date"], dctQuote["quote_status"],
        dctQuote["internal_notes"], dctQuote["date_created"], dctQuote["decision_date"],
    ))


def updatePendingQuoteInTransaction(objConn, strQuoteId, dctQuote):
    """
    Update the editable fields of a quote ONLY if it is still Pending.
    Returns the number of rows changed: 1 = saved, 0 = not Pending (or missing).
    The "AND quote_status = 'Pending'" condition is the lock that keeps
    Accepted and Declined quotes from ever being edited.
    """
    strSql = (
        "UPDATE quotes SET customer_id = ?, project_name = ?, project_description = ?, "
        "service_type = ?, quote_amount_cents = ?, quote_date = ?, "
        "estimated_completion_date = ?, internal_notes = ? "
        "WHERE quote_id = ? AND quote_status = ?;"
    )
    objCursor = objConn.execute(strSql, (
        dctQuote["customer_id"], dctQuote["project_name"], dctQuote["project_description"],
        dctQuote["service_type"], dctQuote["quote_amount_cents"], dctQuote["quote_date"],
        dctQuote["estimated_completion_date"], dctQuote["internal_notes"],
        strQuoteId, "Pending",
    ))
    return objCursor.rowcount


def setQuoteDecisionInTransaction(objConn, strQuoteId, strNewStatus, strDecisionDate):
    """
    Change a Pending quote to Accepted or Declined and record when.
    Returns rows changed: 1 = done, 0 = the quote was no longer Pending
    (so a quote can never be decided twice).
    """
    strSql = (
        "UPDATE quotes SET quote_status = ?, decision_date = ? "
        "WHERE quote_id = ? AND quote_status = ?;"
    )
    objCursor = objConn.execute(strSql, (strNewStatus, strDecisionDate, strQuoteId, "Pending"))
    return objCursor.rowcount
