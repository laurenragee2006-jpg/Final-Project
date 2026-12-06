"""
customer_repository.py — All SQL for the customers table.

Rules followed here:
  * Every statement uses ? placeholders. User text is NEVER pasted into SQL,
    which is what makes searches like  ' OR 1=1 --  completely harmless.
  * There is intentionally NO delete function. Customers are deactivated by
    changing customer_status (and a database trigger blocks DELETE anyway).
  * This module does not validate input or show messages; logic/customer_service.py
    does that before calling these functions.
"""

from database.db_manager import fetchAllRows, fetchOneRow, runTransaction

def insertCustomer(dctCustomer, strDatabasePath=None):
    """Insert one new customer row in its own transaction."""
    with runTransaction(strDatabasePath) as objConn:
        insertCustomerInTransaction(objConn, dctCustomer)


def insertCustomerInTransaction(objConn, dctCustomer):
    """Insert one customer using a connection already inside runTransaction()."""
    strSql = (
        "INSERT INTO customers (customer_id, first_name, last_name, company_name, email, "
        "phone, street_address, city, state, zip_code, customer_type, customer_status, "
        "date_created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
    )
    tplParams = (
        dctCustomer["customer_id"], dctCustomer["first_name"], dctCustomer["last_name"],
        dctCustomer["company_name"], dctCustomer["email"], dctCustomer["phone"],
        dctCustomer["street_address"], dctCustomer["city"], dctCustomer["state"],
        dctCustomer["zip_code"], dctCustomer["customer_type"],
        dctCustomer["customer_status"], dctCustomer["date_created"],
    )
    objConn.execute(strSql, tplParams)


def updateCustomerDetails(strCustomerId, dctCustomer, strDatabasePath=None):
    """
    Update a customer's editable fields. The ID, date created, and status are
    NOT changed here (status has its own function so it can be confirmed).
    Returns the number of rows changed (1 if found, 0 if the ID does not exist).
    """
    strSql = (
        "UPDATE customers SET first_name = ?, last_name = ?, company_name = ?, email = ?, "
        "phone = ?, street_address = ?, city = ?, state = ?, zip_code = ?, customer_type = ? "
        "WHERE customer_id = ?;"
    )
    tplParams = (
        dctCustomer["first_name"], dctCustomer["last_name"], dctCustomer["company_name"],
        dctCustomer["email"], dctCustomer["phone"], dctCustomer["street_address"],
        dctCustomer["city"], dctCustomer["state"], dctCustomer["zip_code"],
        dctCustomer["customer_type"], strCustomerId,
    )
    with runTransaction(strDatabasePath) as objConn:
        objCursor = objConn.execute(strSql, tplParams)
        return objCursor.rowcount


def updateCustomerStatus(strCustomerId, strNewStatus, strDatabasePath=None):
    """Set a customer to 'Active' or 'Inactive'. Returns rows changed (0 or 1)."""
    strSql = "UPDATE customers SET customer_status = ? WHERE customer_id = ?;"
    with runTransaction(strDatabasePath) as objConn:
        objCursor = objConn.execute(strSql, (strNewStatus, strCustomerId))
        return objCursor.rowcount


def getCustomerById(strCustomerId, strDatabasePath=None):
    """Return one customer as a dictionary, or None if the ID does not exist."""
    strSql = (
        "SELECT customer_id, first_name, last_name, company_name, email, phone, "
        "street_address, city, state, zip_code, customer_type, customer_status, date_created "
        "FROM customers WHERE customer_id = ?;"
    )
    return fetchOneRow(strSql, (strCustomerId,), strDatabasePath)


def emailExists(strEmail, strExcludeCustomerId=None, strDatabasePath=None):
    """
    Return True if another customer already uses this email address.
    The email column is COLLATE NOCASE, so 'A@Example.com' matches 'a@example.com'.
    strExcludeCustomerId lets an edit keep its OWN email without a false alarm.
    """
    strSql = (
        "SELECT COUNT(*) AS intMatches FROM customers "
        "WHERE email = ? AND customer_id <> ?;"
    )
    # An empty string never matches a real UUID, so "exclude nobody" works.
    dctRow = fetchOneRow(strSql, (strEmail, strExcludeCustomerId or ""), strDatabasePath)
    return dctRow["intMatches"] > 0


def escapeLikeText(strText):
    """
    Make %, _ and \\ in the user's search text match literally.
    In SQL LIKE, % means "anything" and _ means "any one character", so a
    search for "100%" would otherwise match everything.
    """
    return strText.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def searchCustomers(strSearchText="", blnIncludeInactive=False, strDatabasePath=None):
    """
    Find customers whose first name, last name, full name, company, or email
    CONTAINS the search text (case-insensitive). Empty text returns everyone.

    blnIncludeInactive=False hides Inactive customers (the default view).
    Results are sorted by last name, then first name.
    """
    # Build the LIKE pattern VALUE that is passed through a ? placeholder.
    # This is data, not SQL text: "%smith%" means "contains smith".
    strPattern = "%" + escapeLikeText(strSearchText.strip()) + "%"

    strSql = (
        "SELECT customer_id, first_name, last_name, company_name, email, phone, "
        "street_address, city, state, zip_code, customer_type, customer_status, date_created "
        "FROM customers "
        "WHERE (? = 1 OR customer_status = ?) "
        "AND (first_name LIKE ? ESCAPE '\\' "
        "     OR last_name LIKE ? ESCAPE '\\' "
        "     OR (first_name || ' ' || last_name) LIKE ? ESCAPE '\\' "
        "     OR company_name LIKE ? ESCAPE '\\' "
        "     OR email LIKE ? ESCAPE '\\') "
        "ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE;"
    )
    tplParams = (
        1 if blnIncludeInactive else 0, "Active",
        strPattern, strPattern, strPattern, strPattern, strPattern,
    )
    return fetchAllRows(strSql, tplParams, strDatabasePath)
