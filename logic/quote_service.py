"""
quote_service.py — Business rules for quotes and the quote-to-order hand-off.

Quote lifecycle (approved state machine):
    Pending  --edit-->     Pending      (only Pending quotes can be edited)
    Pending  --accept-->   Accepted     (+ a new linked Order is created)
    Pending  --decline-->  Declined     (final)
    Accepted / Declined:   locked forever (no edits, no second decision)
Quotes are never deleted.

Money: the form gives text like "$1,250.00". validators.validateMoney() turns
it into fltQuoteAmount (dollars), which is converted to intQuoteAmountCents
(whole cents) before it reaches the database.

Every function accepts an optional strDatabasePath so tests can use a
temporary database; the app leaves it empty to use the real one.
"""

import logging
import sqlite3
import uuid
from datetime import date, datetime

import config
from database import customer_repository, order_repository, quote_repository
from database.db_manager import runTransaction
from logic.errors import (BusinessRuleError, DatabaseError, NotFoundError, ValidationError)
from validation import validators

objLogger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validateQuoteInput(dctInput, strDatabasePath=None):
    """
    Check every quote field and return a cleaned dictionary ready to save.

    dctInput keys (raw form text): customer_id, project_name, project_description,
    service_type, quote_amount, quote_date, estimated_completion_date, internal_notes.

    Raises ValidationError listing EVERY problem, keyed by field so the form
    can highlight each one.
    """
    dctClean = {}
    dctErrors = {}

    # --- Customer: must be chosen, must exist, must be Active ---------------
    strCustomerId = validators.cleanText(dctInput.get("customer_id"))
    if not strCustomerId:
        dctErrors["customer_id"] = "Please choose a customer for this quote."
    else:
        try:
            dctCustomer = customer_repository.getCustomerById(strCustomerId, strDatabasePath)
        except sqlite3.Error:
            objLogger.exception("Database error while checking the quote's customer")
            raise DatabaseError()
        if dctCustomer is None:
            dctErrors["customer_id"] = "The selected customer no longer exists. Please choose again."
        elif dctCustomer["customer_status"] != "Active":
            dctErrors["customer_id"] = (
                "{} {} is Inactive. Reactivate the customer before creating or saving a quote."
                .format(dctCustomer["first_name"], dctCustomer["last_name"]))
        else:
            dctClean["customer_id"] = strCustomerId

    # --- Text fields ---------------------------------------------------------
    for strKey, objCheck in (
        ("project_name", validators.validateRequiredText(
            dctInput.get("project_name"), "Project Name")),
        ("project_description", validators.validateRequiredText(
            dctInput.get("project_description"), "Project Description",
            config.intMaxLongTextLength)),
        ("service_type", validators.validateChoice(
            dctInput.get("service_type"), config.tplServiceTypes, "Service Type")),
        ("internal_notes", validators.validateOptionalText(
            dctInput.get("internal_notes"), "Internal Notes")),
    ):
        objValue, strError = objCheck
        if strError:
            dctErrors[strKey] = strError
        else:
            dctClean[strKey] = objValue

    # --- Money: text -> fltQuoteAmount (dollars) -> intQuoteAmountCents ------
    fltQuoteAmount, strError = validators.validateMoney(dctInput.get("quote_amount"), "Quote Amount")
    if strError:
        dctErrors["quote_amount"] = strError
    else:
        intQuoteAmountCents = validators.convertDollarsToCents(fltQuoteAmount)
        dctClean["quote_amount_cents"] = intQuoteAmountCents

    # --- Dates: MM/DD/YYYY -> ISO; completion on/after quote date ------------
    strQuoteDate, strError = validators.validateDate(dctInput.get("quote_date"), "Quote Date")
    if strError:
        dctErrors["quote_date"] = strError
    else:
        dctClean["quote_date"] = strQuoteDate

    strCompletionDate, strError = validators.validateDate(
        dctInput.get("estimated_completion_date"), "Estimated Completion Date")
    if strError:
        dctErrors["estimated_completion_date"] = strError
    else:
        dctClean["estimated_completion_date"] = strCompletionDate

    # ISO dates compare correctly as text ("2026-12-01" < "2026-12-15").
    if strQuoteDate and strCompletionDate and strCompletionDate < strQuoteDate:
        dctErrors["estimated_completion_date"] = (
            "Estimated Completion Date cannot be before the Quote Date ({}).".format(
                validators.formatIsoDateForDisplay(strQuoteDate)))

    if dctErrors:
        raise ValidationError(dctErrors)
    return dctClean


def getQuoteWarnings(dctInput, strDatabasePath=None):
    """
    Validate the input (raising ValidationError if invalid) and return a list
    of WARNINGS: things that are allowed but worth a second look. The form
    shows these and asks "Save anyway?" before calling createQuote/updateQuote.
    """
    dctClean = validateQuoteInput(dctInput, strDatabasePath)
    lstWarnings = []
    strToday = date.today().strftime(config.strDbDateFormat)
    if dctClean["quote_date"] > strToday:
        lstWarnings.append("The Quote Date ({}) is in the future.".format(
            validators.formatIsoDateForDisplay(dctClean["quote_date"])))
    return lstWarnings


# ---------------------------------------------------------------------------
# Create / edit
# ---------------------------------------------------------------------------

def createQuote(dctInput, strDatabasePath=None):
    """
    Validate and save a NEW Pending quote.
    Returns (strQuoteId, strQuoteNumber), e.g. ("9f1c...", "Q-2026-0001").
    """
    dctQuote = validateQuoteInput(dctInput, strDatabasePath)
    dctQuote["quote_id"] = str(uuid.uuid4())
    dctQuote["quote_status"] = "Pending"
    dctQuote["date_created"] = validators.getCurrentTimestamp()
    dctQuote["decision_date"] = None

    try:
        # Number and insert in ONE transaction so no two quotes share a number.
        with runTransaction(strDatabasePath) as objConn:
            dctQuote["quote_number"] = quote_repository.getNextQuoteNumberInTransaction(
                objConn, datetime.now().year)
            quote_repository.insertQuoteInTransaction(objConn, dctQuote)
    except ValueError as objError:            # yearly number limit reached
        raise BusinessRuleError(str(objError))
    except sqlite3.Error:
        objLogger.exception("Database error while creating a quote")
        raise DatabaseError()
    return dctQuote["quote_id"], dctQuote["quote_number"]


def updateQuote(strQuoteId, dctInput, strDatabasePath=None):
    """Validate and save changes to a quote. Only Pending quotes can be edited."""
    dctExisting = getQuote(strQuoteId, strDatabasePath)
    if dctExisting["quote_status"] != "Pending":
        raise BusinessRuleError(
            "Quote {} is {} and can no longer be edited. Only Pending quotes can be changed."
            .format(dctExisting["quote_number"], dctExisting["quote_status"]))

    dctQuote = validateQuoteInput(dctInput, strDatabasePath)
    try:
        with runTransaction(strDatabasePath) as objConn:
            intChanged = quote_repository.updatePendingQuoteInTransaction(
                objConn, strQuoteId, dctQuote)
    except sqlite3.Error:
        objLogger.exception("Database error while updating quote %s", strQuoteId)
        raise DatabaseError()
    if intChanged != 1:
        # Someone accepted/declined it between loading and saving.
        raise BusinessRuleError("This quote is no longer Pending, so the changes were not saved.")


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------

def declineQuote(strQuoteId, strDatabasePath=None):
    """Mark a Pending quote as Declined (final). The GUI confirms first."""
    dctQuote = getQuote(strQuoteId, strDatabasePath)
    requirePending(dctQuote)
    try:
        with runTransaction(strDatabasePath) as objConn:
            intChanged = quote_repository.setQuoteDecisionInTransaction(
                objConn, strQuoteId, "Declined", validators.getCurrentTimestamp())
    except sqlite3.Error:
        objLogger.exception("Database error while declining quote %s", strQuoteId)
        raise DatabaseError()
    if intChanged != 1:
        raise BusinessRuleError("This quote is no longer Pending, so it could not be declined.")


def acceptQuote(strQuoteId, strEmployeeName, strDatabasePath=None):
    """
    Accept a Pending quote and automatically create its Order.

    Everything below happens in ONE transaction (all or nothing):
      1. quote: Pending -> Accepted, decision date recorded
      2. order: new UUID + next readable number (O-YYYY-NNNN), status Accepted,
         project name/description/service/amount/completion date COPIED from
         the quote, linked back with quote_id
      3. order_status_history: first row "(none) -> Accepted" with the
         employee's name and the time
    If any step fails, the quote stays Pending and no order is created.

    Returns (strOrderId, strOrderNumber).
    """
    strEmployee, strError = validators.validateRequiredText(strEmployeeName, "Employee Name")
    if strError:
        raise ValidationError({"employee_name": strError})

    dctQuote = getQuote(strQuoteId, strDatabasePath)
    requirePending(dctQuote)
    if dctQuote["customer_status"] != "Active":
        raise BusinessRuleError(
            "{} {} is Inactive. Reactivate the customer before accepting this quote."
            .format(dctQuote["first_name"], dctQuote["last_name"]))

    strNow = validators.getCurrentTimestamp()
    dctOrder = {
        "order_id": str(uuid.uuid4()),
        "quote_id": strQuoteId,
        "customer_id": dctQuote["customer_id"],
        "project_name": dctQuote["project_name"],
        "project_description": dctQuote["project_description"],
        "service_type": dctQuote["service_type"],
        "order_amount_cents": dctQuote["quote_amount_cents"],
        "estimated_completion_date": dctQuote["estimated_completion_date"],
        "order_status": "Accepted",
        "date_created": strNow,
        "last_status_change": strNow,
    }
    try:
        with runTransaction(strDatabasePath) as objConn:
            # Step 1: lock in the decision (fails safely if no longer Pending).
            if quote_repository.setQuoteDecisionInTransaction(
                    objConn, strQuoteId, "Accepted", strNow) != 1:
                raise BusinessRuleError(
                    "This quote is no longer Pending, so it could not be accepted.")
            # Step 2: create the linked order with copied project details.
            dctOrder["order_number"] = order_repository.getNextOrderNumberInTransaction(
                objConn, datetime.now().year)
            order_repository.insertOrderInTransaction(objConn, dctOrder)
            # Step 3: first status-history row for the audit trail.
            order_repository.insertStatusHistoryInTransaction(objConn, {
                "order_id": dctOrder["order_id"],
                "previous_status": None,
                "new_status": "Accepted",
                "changed_at": strNow,
                "employee_name": strEmployee,
                "change_reason": "Created from quote {}".format(dctQuote["quote_number"]),
            })
    except ValueError as objError:            # yearly number limit reached
        raise BusinessRuleError(str(objError))
    except sqlite3.IntegrityError:
        objLogger.exception("Quote %s acceptance rejected by a database rule", strQuoteId)
        raise BusinessRuleError(
            "An order could not be created for this quote (it may already have one). "
            "No changes were saved.")
    except sqlite3.Error:
        objLogger.exception("Database error while accepting quote %s", strQuoteId)
        raise DatabaseError()
    return dctOrder["order_id"], dctOrder["order_number"]


def requirePending(dctQuote):
    """Raise BusinessRuleError unless the quote is still Pending."""
    if dctQuote["quote_status"] != "Pending":
        raise BusinessRuleError(
            "Quote {} is already {}. Accepted and Declined quotes are final."
            .format(dctQuote["quote_number"], dctQuote["quote_status"]))


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def getQuote(strQuoteId, strDatabasePath=None):
    """Return one quote (with customer name/status), or raise NotFoundError."""
    try:
        dctQuote = quote_repository.getQuoteById(strQuoteId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading quote %s", strQuoteId)
        raise DatabaseError()
    if dctQuote is None:
        raise NotFoundError("That quote could not be found. Please search for it again.")
    return dctQuote


def searchQuotes(strSearchText="", strStatusFilter="", strDatabasePath=None):
    """Search by quote number, project, customer name, or company; optional status filter."""
    strStatus = validators.cleanText(strStatusFilter)
    if strStatus and strStatus not in config.tplQuoteStatuses:
        strStatus = ""          # unknown filter text -> show all statuses
    try:
        return quote_repository.searchQuotes(validators.cleanText(strSearchText), strStatus,
                                             strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while searching quotes")
        raise DatabaseError()


def getOrderForQuote(strQuoteId, strDatabasePath=None):
    """Return the order created from this quote, or None."""
    try:
        return order_repository.getOrderByQuoteId(strQuoteId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading the order for quote %s", strQuoteId)
        raise DatabaseError()


def formatQuoteCustomer(dctQuote):
    """'Taylor O'Neil (Hippo Test Fixtures)' for lists and headers."""
    strName = "{} {}".format(dctQuote["first_name"], dctQuote["last_name"])
    if dctQuote.get("company_name"):
        strName += " ({})".format(dctQuote["company_name"])
    return strName
