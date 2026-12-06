"""
note_repository.py — All SQL for the customer_notes table.

Notes are append-only: there is an insert function and a list function, but
no update or delete function, so a saved note can never be overwritten.
"""

from database.db_manager import fetchAllRows, runTransaction


def insertNote(dctNote, strDatabasePath=None):
    """Insert one new note in its own transaction."""
    with runTransaction(strDatabasePath) as objConn:
        insertNoteInTransaction(objConn, dctNote)


def insertNoteInTransaction(objConn, dctNote):
    """Insert one note using a connection already inside runTransaction()."""
    strSql = (
        "INSERT INTO customer_notes (note_id, customer_id, note_timestamp, employee_name, "
        "note_category, note_text) VALUES (?, ?, ?, ?, ?, ?);"
    )
    tplParams = (
        dctNote["note_id"], dctNote["customer_id"], dctNote["note_timestamp"],
        dctNote["employee_name"], dctNote["note_category"], dctNote["note_text"],
    )
    objConn.execute(strSql, tplParams)


def listNotesForCustomer(strCustomerId, strDatabasePath=None):
    """
    Return every note for one customer, NEWEST FIRST.

    Timestamps are stored to the second, so two notes saved in the same second
    would tie. "rowid DESC" breaks the tie: SQLite's hidden rowid grows with
    each insert, so the later note still comes first.
    """
    strSql = (
        "SELECT note_id, customer_id, note_timestamp, employee_name, note_category, note_text "
        "FROM customer_notes WHERE customer_id = ? "
        "ORDER BY note_timestamp DESC, rowid DESC;"
    )
    return fetchAllRows(strSql, (strCustomerId,), strDatabasePath)
