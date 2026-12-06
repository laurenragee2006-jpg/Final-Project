"""
validators.py — Input checks and formatting helpers for the SwollenHippo CRM.

How every validate...() function works:
    tplResult = validateEmail("  Avery@Example.com ")
    strCleanValue, strError = tplResult
    -> ("avery@example.com", "")              valid: cleaned value, empty error
    -> ("", "Email must look like ...")       invalid: error message explains the fix

These functions never raise errors and never touch the database. That keeps
them easy to test and lets a form collect ALL problems at once instead of
stopping at the first one.

Formatting helpers at the bottom convert between what employees type/see
(MM/DD/YYYY, $1,234.50) and what the database stores (ISO dates, integer cents).
"""

import re
import unicodedata
from datetime import datetime

import config

# ---------------------------------------------------------------------------
# Regular expressions (patterns that text must match)
# ---------------------------------------------------------------------------
# Number patterns use [0-9] instead of \d on purpose: in Python, \d also
# matches digits from other writing systems (e.g. ٣ or ３), which the
# database's stricter rules would later reject with a confusing error.
# Email: something@something.something, with common characters allowed
# (letters, digits, and . _ % + ' -). Apostrophes appear in real addresses
# such as o'brien@example.com.
objEmailPattern = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
# Phone input may only contain digits, spaces, and ( ) . - + characters.
objPhoneCharactersPattern = re.compile(r"^[0-9\s().+-]+$")
# ZIP: 5 digits, optionally followed by a dash (or nothing) and 4 more digits.
objZipPattern = re.compile(r"^([0-9]{5})(?:-?([0-9]{4}))?$")
# Date typed as M/D/YYYY or MM/DD/YYYY.
objDatePattern = re.compile(r"^[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}$")
# Money: digits with optional thousands commas, optional 1-2 decimal places.
objMoneyPattern = re.compile(r"^([0-9]{1,3}(,[0-9]{3})+|[0-9]+)(\.[0-9]{1,2})?$")


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

def cleanText(strValue):
    """Turn None into "" and remove spaces at the start and end."""
    if strValue is None:
        return ""
    return str(strValue).strip()


def normalizeNumberText(strValue):
    """
    Clean text typed into a NUMBER field (ZIP, phone, money, dates).

    strip() only removes spaces at the ends. Some keyboards and copy/paste
    sources produce look-alike "full-width" characters such as ３８５０１ or
    ＄１２０, which are different characters from 38501 or $120.
    unicodedata.normalize("NFKC", ...) converts those look-alikes into the
    standard characters, so the employee's input is quietly corrected.
    Anything that still isn't 0-9 is then rejected by the field's pattern.
    """
    return unicodedata.normalize("NFKC", cleanText(strValue)).strip()


def validateRequiredText(strValue, strFieldLabel, intMaxLength=config.intMaxNameLength):
    """Required text: cannot be empty or only spaces, and has a maximum length."""
    strClean = cleanText(strValue)
    if not strClean:
        return "", "{} is required.".format(strFieldLabel)
    if len(strClean) > intMaxLength:
        return "", "{} must be {} characters or fewer (currently {}).".format(
            strFieldLabel, intMaxLength, len(strClean))
    return strClean, ""


def validateOptionalText(strValue, strFieldLabel, intMaxLength=config.intMaxLongTextLength):
    """
    Optional text: blank is allowed and becomes None (stored as NULL),
    but if something is typed it must fit the maximum length.
    """
    strClean = cleanText(strValue)
    if not strClean:
        return None, ""
    if len(strClean) > intMaxLength:
        return None, "{} must be {} characters or fewer (currently {}).".format(
            strFieldLabel, intMaxLength, len(strClean))
    return strClean, ""


def validateChoice(strValue, tplAllowedValues, strFieldLabel):
    """The value must be exactly one of the approved options (e.g. a dropdown)."""
    strClean = cleanText(strValue)
    if strClean not in tplAllowedValues:
        return "", "Please choose a valid {} ({}).".format(
            strFieldLabel, ", ".join(tplAllowedValues))
    return strClean, ""


# ---------------------------------------------------------------------------
# Contact details
# ---------------------------------------------------------------------------

def validateEmail(strValue):
    """Email must look like name@example.com. Stored in lowercase."""
    strClean = cleanText(strValue)
    if not strClean:
        return "", "Email is required."
    if len(strClean) > 254 or not objEmailPattern.match(strClean) or ".." in strClean:
        return "", "Email must look like name@example.com (no spaces)."
    return strClean.lower(), ""


def validatePhone(strValue):
    """
    Phone must be a 10-digit US number. Any common punctuation is accepted:
    9315550123, 931-555-0123, (931) 555-0123, +1 931.555.0123
    The number is saved in one standard format: (931) 555-0123.
    """
    strClean = normalizeNumberText(strValue)
    if not strClean:
        return "", "Phone is required."
    if not objPhoneCharactersPattern.match(strClean):
        return "", "Phone may only contain digits and ( ) - . + characters, e.g. (931) 555-0123."

    strDigits = re.sub(r"[^0-9]", "", strClean)   # keep digits only
    if len(strDigits) == 11 and strDigits.startswith("1"):
        strDigits = strDigits[1:]                  # drop the US country code
    if len(strDigits) != 10:
        return "", "Phone must have 10 digits, e.g. (931) 555-0123."

    strFormatted = "({}) {}-{}".format(strDigits[0:3], strDigits[3:6], strDigits[6:10])
    return strFormatted, ""


def validateState(strValue):
    """State must be a two-letter code for one of the 50 states or DC (e.g. TN)."""
    strClean = cleanText(strValue).upper()
    if not strClean:
        return "", "State is required."
    if strClean not in config.tplUsStates:
        return "", "State must be a 2-letter US state code such as TN."
    return strClean, ""


def validateZipCode(strValue):
    """ZIP must be 5 digits (38501) or ZIP+4 (38501-1234). Saved with the dash."""
    strClean = normalizeNumberText(strValue)
    if not strClean:
        return "", "ZIP code is required."
    objMatch = objZipPattern.match(strClean)
    if not objMatch:
        return "", "ZIP code must be 5 digits (38501) or ZIP+4 (38501-1234)."
    if objMatch.group(2):
        return "{}-{}".format(objMatch.group(1), objMatch.group(2)), ""
    return objMatch.group(1), ""


# ---------------------------------------------------------------------------
# Dates and money (used by quotes and shipping in later phases)
# ---------------------------------------------------------------------------

def validateDate(strValue, strFieldLabel):
    """
    Date must be typed as MM/DD/YYYY, be a real calendar date, and fall in the
    approved year range (config.intMinYear to config.intMaxYear).
    Returns the ISO version for the database, e.g. "12/01/2026" -> "2026-12-01".
    """
    strClean = normalizeNumberText(strValue)
    if not strClean:
        return "", "{} is required (MM/DD/YYYY).".format(strFieldLabel)
    if not objDatePattern.match(strClean):
        return "", "{} must be in MM/DD/YYYY format, e.g. 12/01/2026.".format(strFieldLabel)
    try:
        objDate = datetime.strptime(strClean, config.strDisplayDateFormat)
    except ValueError:
        # strptime rejects impossible dates such as 02/30/2026.
        return "", "{} is not a real calendar date. Please check the month and day.".format(
            strFieldLabel)
    # Business limit: only realistic years (approved range in config.py).
    if not config.intMinYear <= objDate.year <= config.intMaxYear:
        return "", "{} must be between 01/01/{} and 12/31/{}.".format(
            strFieldLabel, config.intMinYear, config.intMaxYear)
    return objDate.strftime(config.strDbDateFormat), ""


def validateMoney(strValue, strFieldLabel, blnAllowZero=False):
    """
    Money must be a number with at most 2 decimal places. A leading $ and
    thousands commas are allowed ("$1,234.50"). Negative amounts, and amounts
    above config.fltMaxMoneyAmount ($9,999,999.99), are rejected.
    Returns a float in dollars, e.g. 1234.5.
    """
    strClean = normalizeNumberText(strValue).replace("$", "").strip()
    if not strClean:
        return 0.0, "{} is required.".format(strFieldLabel)
    if strClean.startswith("-"):
        return 0.0, "{} cannot be negative.".format(strFieldLabel)
    if not objMoneyPattern.match(strClean):
        return 0.0, "{} must be a dollar amount with up to 2 decimals, e.g. 1250.00.".format(
            strFieldLabel)
    fltAmount = float(strClean.replace(",", ""))
    if fltAmount == 0 and not blnAllowZero:
        return 0.0, "{} must be greater than $0.00.".format(strFieldLabel)
    # Business limit: keeps amounts realistic and well within what the
    # database can store as whole cents (approved maximum in config.py).
    if fltAmount > config.fltMaxMoneyAmount:
        return 0.0, "{} cannot be more than {}.".format(
            strFieldLabel, formatCurrency(config.fltMaxMoneyAmount))
    return fltAmount, ""


def convertDollarsToCents(fltDollars):
    """$1,234.50 (1234.5) -> 123450. round() fixes tiny float errors like 1998.9999."""
    return int(round(fltDollars * 100))


def convertCentsToDollars(intCents):
    """123450 -> 1234.5"""
    return intCents / 100.0


def formatCurrency(fltDollars):
    """1234.5 -> "$1,234.50" """
    return "${:,.2f}".format(fltDollars)


def formatCentsAsCurrency(intCents):
    """123450 -> "$1,234.50" (shortcut used by lists and detail screens)."""
    if intCents is None:
        return ""
    return formatCurrency(convertCentsToDollars(intCents))


# ---------------------------------------------------------------------------
# Timestamps and display formatting
# ---------------------------------------------------------------------------

def getCurrentTimestamp():
    """The current local date and time in database format: '2026-12-01 16:09:00'."""
    return datetime.now().strftime(config.strDbTimestampFormat)


def formatIsoDateForDisplay(strIsoDate):
    """'2026-12-01' -> '12/01/2026'. Returns the input unchanged if it can't be read."""
    if not strIsoDate:
        return ""
    try:
        return datetime.strptime(strIsoDate, config.strDbDateFormat).strftime(
            config.strDisplayDateFormat)
    except ValueError:
        return strIsoDate


def formatTimestampForDisplay(strTimestamp):
    """'2026-12-01 16:09:00' -> '12/01/2026 04:09 PM'."""
    if not strTimestamp:
        return ""
    try:
        objMoment = datetime.strptime(strTimestamp, config.strDbTimestampFormat)
        return objMoment.strftime(config.strDisplayDateFormat + " %I:%M %p")
    except ValueError:
        return strTimestamp
