"""
customer_service.py — Business rules for customers.

The GUI calls these functions with the raw text from the form. Each function:
  1. validates and cleans the input (validation/validators.py),
  2. applies business rules (unique email, Business needs a company, ...),
  3. calls the database layer (database/customer_repository.py),
  4. turns any problem into a friendly CrmError the GUI can show.

Customers are NEVER deleted. setCustomerStatus() switches between Active and
Inactive instead (approved soft-delete policy).

Every function accepts an optional strDatabasePath so tests can use a
temporary database; the app leaves it empty to use the real one.
"""

import logging
import sqlite3
import uuid

import config
from database import customer_repository, note_repository, order_repository, quote_repository
from logic.errors import BusinessRuleError, DatabaseError, NotFoundError, ValidationError
from validation import validators

objLogger = logging.getLogger(__name__)

# Form field keys (they match the database column names) in display order.
tplCustomerFieldKeys = (
    "first_name", "last_name", "company_name", "email", "phone",
    "street_address", "city", "state", "zip_code", "customer_type",
)


def validateCustomerInput(dctInput):
    """
    Check every customer field and return a cleaned dictionary.

    dctInput holds the raw text typed into the form, keyed by column name.
    Raises ValidationError listing EVERY problem found (not just the first),
    so the employee can fix them all in one pass.
    """
    dctClean = {}
    dctErrors = {}

    # Each check returns (cleaned value, error message or "").
    dctChecks = {
        "first_name": validators.validateRequiredText(dctInput.get("first_name"), "First Name"),
        "last_name": validators.validateRequiredText(dctInput.get("last_name"), "Last Name"),
        "company_name": validators.validateOptionalText(
            dctInput.get("company_name"), "Company Name", config.intMaxNameLength),
        "email": validators.validateEmail(dctInput.get("email")),
        "phone": validators.validatePhone(dctInput.get("phone")),
        "street_address": validators.validateRequiredText(
            dctInput.get("street_address"), "Street Address"),
        "city": validators.validateRequiredText(dctInput.get("city"), "City"),
        "state": validators.validateState(dctInput.get("state")),
        "zip_code": validators.validateZipCode(dctInput.get("zip_code")),
        "customer_type": validators.validateChoice(
            dctInput.get("customer_type"), config.tplCustomerTypes, "Customer Type"),
    }
    for strKey, tplResult in dctChecks.items():
        objValue, strError = tplResult
        if strError:
            dctErrors[strKey] = strError
        else:
            dctClean[strKey] = objValue

    # Business rule: Business customers must have a company name.
    if (dctClean.get("customer_type") == "Business"
            and "company_name" not in dctErrors
            and not dctClean.get("company_name")):
        dctErrors["company_name"] = "Company Name is required for Business customers."

    if dctErrors:
        raise ValidationError(dctErrors)
    return dctClean


def createCustomer(dctInput, strDatabasePath=None):
    """
    Validate and save a NEW customer. Returns the new customer's UUID.
    New customers always start as Active, with today's date as Date Created.
    """
    dctCustomer = validateCustomerInput(dctInput)

    try:
        if customer_repository.emailExists(dctCustomer["email"], None, strDatabasePath):
            raise ValidationError({"email": "Another customer already uses this email address."})

        dctCustomer["customer_id"] = str(uuid.uuid4())     # random unique ID
        dctCustomer["customer_status"] = "Active"
        dctCustomer["date_created"] = validators.getCurrentTimestamp()
        customer_repository.insertCustomer(dctCustomer, strDatabasePath)
        return dctCustomer["customer_id"]
    except sqlite3.IntegrityError as objError:
        # A database rule rejected the row. Blame the email ONLY when the
        # rule that failed really is the unique-email rule.
        objLogger.exception("Customer insert rejected by a database rule")
        raise explainIntegrityError(objError, "This customer could not be saved.")
    except sqlite3.Error:
        objLogger.exception("Database error while creating a customer")
        raise DatabaseError()


def updateCustomer(strCustomerId, dctInput, strDatabasePath=None):
    """Validate and save changes to an EXISTING customer's details."""
    getCustomer(strCustomerId, strDatabasePath)          # raises NotFoundError if missing
    dctCustomer = validateCustomerInput(dctInput)

    try:
        if customer_repository.emailExists(dctCustomer["email"], strCustomerId, strDatabasePath):
            raise ValidationError({"email": "Another customer already uses this email address."})
        customer_repository.updateCustomerDetails(strCustomerId, dctCustomer, strDatabasePath)
    except sqlite3.IntegrityError as objError:
        objLogger.exception("Customer update rejected by a database rule")
        raise explainIntegrityError(objError, "These changes could not be saved.")
    except sqlite3.Error:
        objLogger.exception("Database error while updating customer %s", strCustomerId)
        raise DatabaseError()


def explainIntegrityError(objError, strLead):
    """
    Turn a database rule violation into the right friendly error.
    SQLite names the failed rule in its message, e.g.
    "UNIQUE constraint failed: customers.email".
    """
    if "customers.email" in str(objError):
        return ValidationError({"email": strLead + " Another customer already uses this email address."})
    return BusinessRuleError(strLead + " One of the values was not accepted. Please review the form "
                                       "and try again; details were saved to data/crm_errors.log.")


def getCustomer(strCustomerId, strDatabasePath=None):
    """Return one customer as a dictionary, or raise NotFoundError."""
    try:
        dctCustomer = customer_repository.getCustomerById(strCustomerId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading customer %s", strCustomerId)
        raise DatabaseError()
    if dctCustomer is None:
        raise NotFoundError("That customer could not be found. It may have been removed "
                            "from the list; please search again.")
    return dctCustomer


def searchCustomers(strSearchText="", blnIncludeInactive=False, strDatabasePath=None):
    """Case-insensitive partial search by name, company, or email."""
    try:
        return customer_repository.searchCustomers(
            validators.cleanText(strSearchText), blnIncludeInactive, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while searching customers")
        raise DatabaseError()


def countOpenOrders(strCustomerId, strDatabasePath=None):
    """How many of this customer's orders are not Delivered or Cancelled (for warnings)."""
    try:
        return order_repository.countOpenOrdersForCustomer(strCustomerId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while counting open orders")
        raise DatabaseError()


def setCustomerStatus(strCustomerId, strNewStatus, strDatabasePath=None):
    """
    Switch a customer to Active or Inactive (soft delete). No data is removed.
    The GUI asks for confirmation (and warns about open orders) BEFORE calling this.
    """
    strStatus, strError = validators.validateChoice(
        strNewStatus, config.tplCustomerStatuses, "Customer Status")
    if strError:
        raise ValidationError({"customer_status": strError})

    dctCustomer = getCustomer(strCustomerId, strDatabasePath)
    if dctCustomer["customer_status"] == strStatus:
        raise BusinessRuleError("This customer is already {}.".format(strStatus))

    try:
        customer_repository.updateCustomerStatus(strCustomerId, strStatus, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while changing customer status")
        raise DatabaseError()


def getCustomerActivity(strCustomerId, strDatabasePath=None):
    """
    Return everything linked to one customer for the detail screen:
        {"notes": [...newest first...], "quotes": [...], "orders": [...]}
    """
    try:
        return {
            "notes": note_repository.listNotesForCustomer(strCustomerId, strDatabasePath),
            "quotes": quote_repository.listQuotesForCustomer(strCustomerId, strDatabasePath),
            "orders": order_repository.listOrdersForCustomer(strCustomerId, strDatabasePath),
        }
    except sqlite3.Error:
        objLogger.exception("Database error while loading customer activity")
        raise DatabaseError()


def formatCustomerName(dctCustomer, blnIncludeCompany=True):
    """'Avery Testperson' or 'Avery Testperson (Sample Widgets LLC)' for display."""
    strName = "{} {}".format(dctCustomer.get("first_name", ""), dctCustomer.get("last_name", ""))
    if blnIncludeCompany and dctCustomer.get("company_name"):
        strName += " ({})".format(dctCustomer["company_name"])
    return strName.strip()
