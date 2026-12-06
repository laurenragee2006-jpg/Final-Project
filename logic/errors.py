"""
errors.py — Custom error types for the SwollenHippo CRM.

Every error the services raise on purpose is a CrmError. Its message is
written for employees (what went wrong and how to fix it), so the GUI can
show it directly. Anything that is NOT a CrmError is unexpected; the GUI
shows a general message and writes the technical details to the log file.

    CrmError
    ├── ValidationError    one or more form fields are invalid
    ├── BusinessRuleError  the action is not allowed (e.g. duplicate email)
    ├── NotFoundError      the record does not exist
    └── DatabaseError      SQLite reported a problem
"""


class CrmError(Exception):
    """Base class: an expected problem with a friendly message."""

    def __init__(self, strMessage):
        super().__init__(strMessage)
        self.strMessage = strMessage


class ValidationError(CrmError):
    """
    Raised when form input is invalid.

    dctFieldErrors maps each field key to its message, e.g.
    {"email": "Email must look like name@example.com."}
    so the form can highlight exactly which boxes need fixing.
    """

    def __init__(self, dctFieldErrors):
        self.dctFieldErrors = dict(dctFieldErrors)
        lstLines = ["Please fix the following:"]
        for strMessage in self.dctFieldErrors.values():
            lstLines.append("  • " + strMessage)
        super().__init__("\n".join(lstLines))


class BusinessRuleError(CrmError):
    """Raised when an action breaks a business rule."""


class NotFoundError(CrmError):
    """Raised when a requested record does not exist."""


class DatabaseError(CrmError):
    """Raised when SQLite fails; the technical details are written to the log."""

    def __init__(self, strMessage=None):
        super().__init__(strMessage or (
            "The database could not complete this action. Please try again. "
            "If the problem continues, contact support and mention data/crm_errors.log."))
