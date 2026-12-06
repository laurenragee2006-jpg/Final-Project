"""
config.py — Central settings for the SwollenHippo Industries CRM.

Every fixed value the application relies on (file paths, allowed status
values, service types, carriers, US states, text limits, and date formats)
lives here so it is defined in exactly ONE place. Other modules import these
values instead of typing them again, which prevents spelling mismatches such
as "In Progress" vs "In-Progress".

NOTE: The CHECK constraints in database/schema.py list these same values.
The schema tests (tests/test_database_schema.py) confirm the two stay in sync.
"""

import os

# ---------------------------------------------------------------------------
# File and folder paths
# ---------------------------------------------------------------------------
# strProjectRoot is the folder that contains this config.py file. Building
# every other path from it means the app works no matter which folder the
# user launches it from.
strProjectRoot = os.path.dirname(os.path.abspath(__file__))

strDataFolder = os.path.join(strProjectRoot, "data")
strDatabasePath = os.path.join(strDataFolder, "swollenhippo_crm.db")
strErrorLogPath = os.path.join(strDataFolder, "crm_errors.log")

strAssetsFolder = os.path.join(strProjectRoot, "assets")
strLogoPath = os.path.join(strAssetsFolder, "swollenhippo_logo.png")

# ---------------------------------------------------------------------------
# Date and time formats
# ---------------------------------------------------------------------------
# Dates are STORED in ISO format because ISO text sorts and compares
# correctly in SQLite ("2026-01-15" < "2026-02-01").
strDbDateFormat = "%Y-%m-%d"                 # e.g. 2026-12-01
strDbTimestampFormat = "%Y-%m-%d %H:%M:%S"   # e.g. 2026-12-01 16:09:00
# Dates are SHOWN and TYPED in the familiar US format.
strDisplayDateFormat = "%m/%d/%Y"            # e.g. 12/01/2026

# ---------------------------------------------------------------------------
# Allowed values (tuples, so they cannot be changed by accident at runtime)
# ---------------------------------------------------------------------------
tplCustomerTypes = ("Individual", "Business")
tplCustomerStatuses = ("Active", "Inactive")

tplNoteCategories = (
    "Phone Call",
    "Email",
    "In-Person Meeting",
    "Project Discussion",
    "Customer Concern",
    "General Note",
)

tplServiceTypes = (
    "Additive Manufacturing / 3D Printing",
    "Rapid Prototyping",
    "Product Design",
    "Process Engineering",
    "Software Engineering",
    "Product Development Consulting",
)

tplQuoteStatuses = ("Pending", "Accepted", "Declined")

# Listed in lifecycle order; "Cancelled" is the off-ramp status.
tplOrderStatuses = (
    "Accepted",
    "Scheduled",
    "In-Progress",
    "Ready To Ship",
    "Shipped",
    "Delivered",
    "Cancelled",
)

tplCarriers = ("UPS", "FedEx", "USPS", "Other")

# The 50 US states plus Washington, D.C. (two-letter postal codes).
tplUsStates = (
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL",
    "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
    "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
    "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
)

# ---------------------------------------------------------------------------
# Text length limits (also enforced by CHECK constraints in the schema)
# ---------------------------------------------------------------------------
intMaxNameLength = 100      # names, company, project name, employee name
intMaxLongTextLength = 5000  # notes, descriptions, internal/shipping notes

# ---------------------------------------------------------------------------
# Business limits for money and dates (approved in Phase 9, DEFECT-02 / DEFECT-03)
# ---------------------------------------------------------------------------
fltMaxMoneyAmount = 9999999.99   # largest quote amount or shipping cost: $9,999,999.99
intMinYear = 2000                # earliest year accepted in any date field
intMaxYear = 2099                # latest year accepted in any date field

# ---------------------------------------------------------------------------
# Readable ID prefixes (e.g. Q-2026-0001 and O-2026-0001)
# ---------------------------------------------------------------------------
strQuoteNumberPrefix = "Q"
strOrderNumberPrefix = "O"
