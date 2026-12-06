"""
note_service.py — Business rules for customer notes.

  * Unlimited notes per customer; each gets a new UUID and an automatic timestamp.
  * Notes are never edited or overwritten (there is no update function).
  * Notes can be added to Active AND Inactive customers (approved decision),
    so staff can still record a call from a former customer.
"""

import logging
import sqlite3
import uuid

import config
from database import note_repository
from logic import customer_service
from logic.errors import DatabaseError, ValidationError
from validation import validators

objLogger = logging.getLogger(__name__)


def addNote(strCustomerId, dctInput, strDatabasePath=None):
    """
    Validate and save a new note for a customer. Returns the new note's UUID.

    dctInput keys: "employee_name", "note_category", "note_text" (raw form text).
    """
    # Make sure the customer exists first (raises NotFoundError if not).
    customer_service.getCustomer(strCustomerId, strDatabasePath)

    dctErrors = {}
    strEmployee, strError = validators.validateRequiredText(
        dctInput.get("employee_name"), "Employee Name")
    if strError:
        dctErrors["employee_name"] = strError

    strCategory, strError = validators.validateChoice(
        dctInput.get("note_category"), config.tplNoteCategories, "Note Category")
    if strError:
        dctErrors["note_category"] = strError

    strText, strError = validators.validateRequiredText(
        dctInput.get("note_text"), "Note", config.intMaxLongTextLength)
    if strError:
        dctErrors["note_text"] = strError

    if dctErrors:
        raise ValidationError(dctErrors)

    dctNote = {
        "note_id": str(uuid.uuid4()),
        "customer_id": strCustomerId,
        "note_timestamp": validators.getCurrentTimestamp(),   # set automatically
        "employee_name": strEmployee,
        "note_category": strCategory,
        "note_text": strText,
    }
    try:
        note_repository.insertNote(dctNote, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while adding a note")
        raise DatabaseError()
    return dctNote["note_id"]


def listNotes(strCustomerId, strDatabasePath=None):
    """Return a customer's notes, newest first."""
    try:
        return note_repository.listNotesForCustomer(strCustomerId, strDatabasePath)
    except sqlite3.Error:
        objLogger.exception("Database error while loading notes")
        raise DatabaseError()
