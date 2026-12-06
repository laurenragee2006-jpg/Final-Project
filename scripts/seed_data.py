"""
seed_data.py — Fill an EMPTY SwollenHippo CRM database with fictional sample data.

Run from the project folder:
    python3 scripts/seed_data.py            # seed only if the database is empty
    python3 scripts/seed_data.py --reset    # back up the current database, then seed a fresh one
    python3 scripts/verify_database.py      # check the result

Everything here is FICTIONAL: invented names, "Sample/Demo" street names,
@example.com email addresses (a domain reserved for examples), and
(931) 555-01xx phone numbers (a range reserved for fiction). No real people,
companies, addresses, or contact details are used.

What gets created (dates are relative to today, so the data always looks recent):
  * 6 customers  - Individual and Business, including 1 Inactive
  * 12 notes     - all six categories, spread over several weeks
  * 12 quotes    - Pending (2), Declined (1), Accepted (9)
  * 9 orders     - one at every status: Accepted, Scheduled, In-Progress,
                   Ready To Ship (with AND without shipping details), Shipped,
                   Delivered (2, one for the Inactive customer), Cancelled
  * a complete status history for every order (35 rows) and 4 shipment records

Safety:
  * Seeding refuses to run if the database already has ANY records, so real
    data is never mixed with sample data.
  * --reset does not delete anything: it renames the current database file to
    a timestamped backup in data/ and starts a fresh one.
  * All records are written in ONE transaction: if anything fails, nothing is saved.
  * SQL lives in the database/ repositories; this script only calls them.
"""

import argparse
import os
import sqlite3
import sys
import uuid
from datetime import date, datetime, timedelta

# Let this script import the project's modules from the scripts/ subfolder.
strProjectRoot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if strProjectRoot not in sys.path:
    sys.path.insert(0, strProjectRoot)

import config  # noqa: E402
from database import (customer_repository, dashboard_repository, note_repository,  # noqa: E402
                      order_repository, quote_repository, shipment_repository)
from database.db_manager import initializeDatabase, runTransaction  # noqa: E402


class SeedAbortedError(Exception):
    """Raised when seeding is refused (e.g. the database already has records)."""


# ---------------------------------------------------------------------------
# Fictional sample data
# ---------------------------------------------------------------------------
# Employees who appear in notes and status history (fictional staff).
tplEmployees = ("Pat Employee", "Lee Staffer", "Jamie Shopfloor")

# Customers: key -> details. Keys are only used inside this script.
dctSampleCustomers = {
    "avery": {"first_name": "Avery", "last_name": "Testperson", "company_name": None,
              "customer_type": "Individual", "email": "avery.testperson@example.com",
              "phone": "(931) 555-0101", "street_address": "100 Sample Street",
              "city": "Cookeville", "state": "TN", "zip_code": "38501", "customer_status": "Active",
              "intDaysAgo": 60},
    "jordan": {"first_name": "Jordan", "last_name": "Examplar",
               "company_name": "Cumberland Demo Fixtures LLC", "customer_type": "Business",
               "email": "jordan@demofixtures.example.com", "phone": "(931) 555-0102",
               "street_address": "200 Demo Parkway, Suite B", "city": "Cookeville", "state": "TN",
               "zip_code": "38506-1234", "customer_status": "Active", "intDaysAgo": 58},
    "casey": {"first_name": "Casey", "last_name": "Sampleton", "company_name": None,
              "customer_type": "Individual", "email": "casey.sampleton@example.com",
              "phone": "(931) 555-0103", "street_address": "42 Placeholder Lane",
              "city": "Algood", "state": "TN", "zip_code": "38506", "customer_status": "Active",
              "intDaysAgo": 50},
    "quinn": {"first_name": "Quinn", "last_name": "Demoworth",
              "company_name": "Upper Valley Prototype Co. (Sample)", "customer_type": "Business",
              "email": "quinn@prototype-sample.example.com", "phone": "(931) 555-0104",
              "street_address": "7 Fictional Industrial Drive", "city": "Baxter", "state": "TN",
              "zip_code": "38544", "customer_status": "Active", "intDaysAgo": 47},
    "morgan": {"first_name": "Morgan", "last_name": "O'Fakename",
               "company_name": "Hippo Test Labs (Demo)", "customer_type": "Business",
               "email": "morgan@hippotestlabs.example.com", "phone": "(931) 555-0105",
               "street_address": "15 Example Court", "city": "Cookeville", "state": "TN",
               "zip_code": "38501", "customer_status": "Active", "intDaysAgo": 30},
    "taylor": {"first_name": "Taylor", "last_name": "Formerly", "company_name": None,
               "customer_type": "Individual", "email": "taylor.formerly@example.com",
               "phone": "(931) 555-0106", "street_address": "9 Old Sample Road",
               "city": "Cookeville", "state": "TN", "zip_code": "38501",
               "customer_status": "Inactive", "intDaysAgo": 90},
}

# Notes: (customer key, days ago, time, category, employee index, text)
lstSampleNotes = [
    ("avery", 45, "09:12:00", "Phone Call", 0, "Called about a custom enclosure for a hobby drone controller."),
    ("avery", 20, "14:40:00", "Email", 1, "Sent STL revision B for review; customer prefers matte black PETG."),
    ("avery", 3, "11:05:00", "Project Discussion", 0, "Agreed on 20% infill and heat-set inserts for the enclosure lid."),
    ("jordan", 52, "10:00:00", "In-Person Meeting", 2, "Toured the shop floor; discussed fixture needs for their assembly line."),
    ("jordan", 33, "15:30:00", "Customer Concern", 1, "Asked whether nylon jigs will hold tolerance under heat. Shared test data."),
    ("jordan", 6, "08:45:00", "General Note", 0, "Prefers shipments to the loading dock; call 30 minutes before arrival."),
    ("casey", 40, "13:20:00", "Email", 1, "Requested a quote for replacement gear set (2 sizes)."),
    ("casey", 18, "16:10:00", "Customer Concern", 2, "Project put on hold due to budget; may revisit next quarter."),
    ("quinn", 44, "09:30:00", "Project Discussion", 0, "Kickoff for sensor housing redesign; needs CAD + 3 prototype rounds."),
    ("quinn", 12, "10:15:00", "Phone Call", 1, "Approved prototype round 2. Asked about software for test-rig logging."),
    ("morgan", 25, "11:50:00", "In-Person Meeting", 2, "Reviewed process-engineering scope for a pilot production cell."),
    ("taylor", 80, "14:00:00", "General Note", 0, "Final delivery accepted. Customer is relocating; mark Inactive after closeout."),
]

# Quotes. "strFinal" is the quote outcome or, for accepted quotes, the order's final status.
# "dctShip" adds a shipment; "strCancelReason" is used for the cancelled order.
lstSampleQuotes = [
    {"customer": "avery", "project": "Drone Controller Enclosure", "service": "Additive Manufacturing / 3D Printing",
     "description": "Two-part matte black PETG enclosure with heat-set inserts and a vented lid.",
     "intCents": 28500, "intDaysAgo": 4, "intDurationDays": 10, "strFinal": "Pending",
     "notes": "Customer may add a second color variant."},
    {"customer": "morgan", "project": "Pilot Production Cell Study", "service": "Process Engineering",
     "description": "Time study and layout proposal for a two-station pilot cell.",
     "intCents": 640000, "intDaysAgo": 2, "intDurationDays": 30, "strFinal": "Pending", "notes": None},
    {"customer": "casey", "project": "Replacement Gear Set", "service": "Rapid Prototyping",
     "description": "Two nylon spur gears (24T and 36T) printed and test-fit.",
     "intCents": 19950, "intDaysAgo": 38, "intDurationDays": 7, "strFinal": "Declined",
     "notes": "Declined for budget reasons."},
    {"customer": "jordan", "project": "Assembly Line Locating Jig", "service": "Product Design",
     "description": "Design and print a locating jig for bracket assembly, two iterations.",
     "intCents": 185000, "intDaysAgo": 5, "intDurationDays": 21, "strFinal": "Accepted", "notes": None},
    {"customer": "quinn", "project": "Sensor Housing Prototype R3", "service": "Rapid Prototyping",
     "description": "Third prototype round of the IP54 sensor housing with gasket groove.",
     "intCents": 92000, "intDaysAgo": 9, "intDurationDays": 14, "strFinal": "Scheduled", "notes": None},
    {"customer": "quinn", "project": "Test-Rig Logging Software", "service": "Software Engineering",
     "description": "Python data logger for the sensor test rig with CSV export.",
     "intCents": 420000, "intDaysAgo": 14, "intDurationDays": 28, "strFinal": "In-Progress", "notes": None},
    {"customer": "avery", "project": "Camera Mount Bracket", "service": "Additive Manufacturing / 3D Printing",
     "description": "Adjustable aluminum-look camera mount printed in carbon-fiber nylon.",
     "intCents": 12500, "intDaysAgo": 16, "intDurationDays": 10, "strFinal": "Ready To Ship", "notes": None},
    {"customer": "jordan", "project": "Fixture Plate Set (6)", "service": "Additive Manufacturing / 3D Printing",
     "description": "Six fixture plates with embedded magnets for quick changeover.",
     "intCents": 156000, "intDaysAgo": 18, "intDurationDays": 12, "strFinal": "Ready To Ship", "notes": None,
     "dctShip": {"carrier": "FedEx", "carrier_other_name": None, "tracking_number": "7700 1234 5678 SAMPLE",
                 "intCostCents": 4875, "notes": "Deliver to loading dock; call ahead."}},
    {"customer": "casey", "project": "Bike Light Housing", "service": "Product Design",
     "description": "Weatherproof bike light housing design with one printed sample.",
     "intCents": 34000, "intDaysAgo": 22, "intDurationDays": 14, "strFinal": "Shipped", "notes": None,
     "dctShip": {"carrier": "UPS", "carrier_other_name": None, "tracking_number": "1Z999AA10123456784",
                 "intCostCents": 1599, "notes": None}},
    {"customer": "quinn", "project": "Sensor Housing Prototype R2", "service": "Rapid Prototyping",
     "description": "Second prototype round of the sensor housing.",
     "intCents": 88000, "intDaysAgo": 34, "intDurationDays": 14, "strFinal": "Delivered", "notes": None,
     "dctShip": {"carrier": "Other", "carrier_other_name": "Hand delivery", "tracking_number": "N/A - Local Pickup",
                 "intCostCents": 0, "notes": "Picked up at the front desk."}},
    {"customer": "casey", "project": "Shelf Bracket Batch", "service": "Additive Manufacturing / 3D Printing",
     "description": "Batch of 20 decorative shelf brackets.",
     "intCents": 24000, "intDaysAgo": 30, "intDurationDays": 10, "strFinal": "Cancelled", "notes": None,
     "strCancelReason": "Customer put the project on hold due to budget."},
    {"customer": "taylor", "project": "Workshop Organizer Inserts", "service": "Product Development Consulting",
     "description": "Consulting and printed drawer inserts for a home workshop.",
     "intCents": 47500, "intDaysAgo": 75, "intDurationDays": 14, "strFinal": "Delivered", "notes": None,
     "dctShip": {"carrier": "USPS", "carrier_other_name": None, "tracking_number": "9400 1000 0000 0000 0000 00",
                 "intCostCents": 1250, "notes": None}},
]

# Notes written into the status history as orders move forward.
dctStepNotes = {
    "Scheduled": "Booked on the print queue.",
    "In-Progress": "Production started.",
    "Ready To Ship": "Passed final inspection.",
    "Shipped": None,
    "Delivered": "Customer confirmed receipt.",
}
tplPath = ("Accepted", "Scheduled", "In-Progress", "Ready To Ship", "Shipped", "Delivered")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def stamp(objMoment):
    """datetime -> '2026-12-01 09:30:00' (database timestamp format)."""
    return objMoment.strftime(config.strDbTimestampFormat)


def momentDaysAgo(intDaysAgo, strTime="09:00:00"):
    """A datetime intDaysAgo days before today at the given time."""
    objDay = date.today() - timedelta(days=intDaysAgo)
    return datetime.strptime("{} {}".format(objDay.isoformat(), strTime), "%Y-%m-%d %H:%M:%S")


def isDatabaseEmpty(strDatabasePath=None):
    dctCounts = dashboard_repository.countAllRecords(strDatabasePath)
    return all(intCount == 0 for intCount in dctCounts.values())


def backUpDatabase(strDatabasePath):
    """Rename the current database file to a timestamped backup (nothing is deleted)."""
    if not os.path.exists(strDatabasePath):
        return None
    strBase, strExtension = os.path.splitext(strDatabasePath)
    strBackupPath = "{}.backup-{}{}".format(strBase, datetime.now().strftime("%Y%m%d-%H%M%S"), strExtension)
    os.replace(strDatabasePath, strBackupPath)
    for strSuffix in ("-journal", "-wal", "-shm"):          # SQLite side files, if any
        if os.path.exists(strDatabasePath + strSuffix):
            os.replace(strDatabasePath + strSuffix, strBackupPath + strSuffix)
    return strBackupPath


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def seedDatabase(strDatabasePath=None):
    """
    Insert the full sample dataset into an EMPTY database (one transaction).
    Raises SeedAbortedError if the database already contains records.
    Returns the table counts afterward.
    """
    strPath = strDatabasePath or config.strDatabasePath
    initializeDatabase(strPath)
    if not isDatabaseEmpty(strPath):
        raise SeedAbortedError(
            "The database already contains records, so sample data was NOT added "
            "(this protects real data). To start over with only sample data, run:\n"
            "    python3 scripts/seed_data.py --reset")

    with runTransaction(strPath) as objConn:
        dctCustomerIds = insertCustomers(objConn)
        insertNotes(objConn, dctCustomerIds)
        for dctQuoteSpec in lstSampleQuotes:
            insertQuoteAndOrder(objConn, dctQuoteSpec, dctCustomerIds)
    return dashboard_repository.countAllRecords(strPath)


def insertCustomers(objConn):
    dctCustomerIds = {}
    for strKey, dctSpec in dctSampleCustomers.items():
        dctCustomer = {strField: objValue for strField, objValue in dctSpec.items() if strField != "intDaysAgo"}
        dctCustomer["customer_id"] = str(uuid.uuid4())
        dctCustomer["date_created"] = stamp(momentDaysAgo(dctSpec["intDaysAgo"], "08:30:00"))
        customer_repository.insertCustomerInTransaction(objConn, dctCustomer)
        dctCustomerIds[strKey] = dctCustomer["customer_id"]
    return dctCustomerIds


def insertNotes(objConn, dctCustomerIds):
    for strCustomer, intDaysAgo, strTime, strCategory, intEmployee, strText in lstSampleNotes:
        note_repository.insertNoteInTransaction(objConn, {
            "note_id": str(uuid.uuid4()),
            "customer_id": dctCustomerIds[strCustomer],
            "note_timestamp": stamp(momentDaysAgo(intDaysAgo, strTime)),
            "employee_name": tplEmployees[intEmployee],
            "note_category": strCategory,
            "note_text": strText,
        })


def insertQuoteAndOrder(objConn, dctSpec, dctCustomerIds):
    """Insert one quote and, if accepted, its order, full history, and shipment."""
    objCreated = momentDaysAgo(dctSpec["intDaysAgo"], "09:15:00")
    strQuoteDate = objCreated.date().isoformat()
    strCompletionDate = (objCreated.date() + timedelta(days=dctSpec["intDurationDays"])).isoformat()
    strFinal = dctSpec["strFinal"]
    blnAccepted = strFinal not in ("Pending", "Declined")
    objDecision = objCreated + timedelta(days=1, hours=2) if strFinal != "Pending" else None

    dctQuote = {
        "quote_id": str(uuid.uuid4()),
        "quote_number": quote_repository.getNextQuoteNumberInTransaction(objConn, objCreated.year),
        "customer_id": dctCustomerIds[dctSpec["customer"]],
        "project_name": dctSpec["project"],
        "project_description": dctSpec["description"],
        "service_type": dctSpec["service"],
        "quote_amount_cents": dctSpec["intCents"],
        "quote_date": strQuoteDate,
        "estimated_completion_date": strCompletionDate,
        "quote_status": "Accepted" if blnAccepted else strFinal,
        "internal_notes": dctSpec["notes"],
        "date_created": stamp(objCreated),
        "decision_date": stamp(objDecision) if objDecision else None,
    }
    quote_repository.insertQuoteInTransaction(objConn, dctQuote)
    if not blnAccepted:
        return

    # --- Order (details copied from the quote, exactly like acceptQuote) ---
    strOrderId = str(uuid.uuid4())
    dctOrder = {
        "order_id": strOrderId,
        "order_number": order_repository.getNextOrderNumberInTransaction(objConn, objDecision.year),
        "quote_id": dctQuote["quote_id"],
        "customer_id": dctQuote["customer_id"],
        "project_name": dctQuote["project_name"],
        "project_description": dctQuote["project_description"],
        "service_type": dctQuote["service_type"],
        "order_amount_cents": dctQuote["quote_amount_cents"],
        "estimated_completion_date": strCompletionDate,
        "order_status": "Accepted",            # updated below to the final status
        "date_created": stamp(objDecision),
        "last_status_change": stamp(objDecision),
    }
    order_repository.insertOrderInTransaction(objConn, dctOrder)

    # --- Status history: walk the lifecycle up to the final status ---------
    lstHistory = [(None, "Accepted", objDecision, tplEmployees[0],
                   "Created from quote {}".format(dctQuote["quote_number"]))]
    strTarget = "In-Progress" if strFinal == "Cancelled" else strFinal   # cancelled from In-Progress
    objMoment = objDecision
    for intStep in range(1, tplPath.index(strTarget) + 1):
        objMoment = objMoment + timedelta(days=2, hours=1)
        strStatus = tplPath[intStep]
        lstHistory.append((tplPath[intStep - 1], strStatus, objMoment,
                           tplEmployees[intStep % len(tplEmployees)], dctStepNotes[strStatus]))
        if strStatus == "Ready To Ship":
            objReadyMoment = objMoment
    if strFinal == "Cancelled":
        objMoment = objMoment + timedelta(days=1)
        lstHistory.append(("In-Progress", "Cancelled", objMoment, tplEmployees[1], dctSpec["strCancelReason"]))

    strCurrentStatus = "Accepted"
    for strPrevious, strNew, objWhen, strEmployee, strNote in lstHistory[1:]:
        # Same guarded update the app uses, so the order and history stay in step.
        order_repository.updateOrderStatusInTransaction(objConn, strOrderId, strCurrentStatus, strNew, stamp(objWhen))
        strCurrentStatus = strNew
    for strPrevious, strNew, objWhen, strEmployee, strNote in lstHistory:
        order_repository.insertStatusHistoryInTransaction(objConn, {
            "order_id": strOrderId, "previous_status": strPrevious, "new_status": strNew,
            "changed_at": stamp(objWhen), "employee_name": strEmployee, "change_reason": strNote,
        })

    # --- Shipment (saved at Ready To Ship, before shipping) -----------------
    dctShipSpec = dctSpec.get("dctShip")
    if dctShipSpec:
        dctCustomer = dctSampleCustomers[dctSpec["customer"]]
        objSaved = objReadyMoment + timedelta(hours=2)
        shipment_repository.insertShipmentInTransaction(objConn, {
            "shipment_id": str(uuid.uuid4()),
            "order_id": strOrderId,
            "shipping_date": (objReadyMoment + timedelta(days=1)).date().isoformat(),
            "carrier": dctShipSpec["carrier"],
            "carrier_other_name": dctShipSpec["carrier_other_name"],
            "tracking_number": dctShipSpec["tracking_number"],
            "shipping_cost_cents": dctShipSpec["intCostCents"],
            "ship_street": dctCustomer["street_address"],
            "ship_city": dctCustomer["city"],
            "ship_state": dctCustomer["state"],
            "ship_zip": dctCustomer["zip_code"],
            "shipping_notes": dctShipSpec["notes"],
            "date_created": stamp(objSaved),
            "date_updated": stamp(objSaved),
        })


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(lstArgs=None):
    objParser = argparse.ArgumentParser(description="Add fictional sample data to the SwollenHippo CRM.")
    objParser.add_argument("--reset", action="store_true",
                           help="back up the current database file, then seed a fresh one")
    objParser.add_argument("--yes", action="store_true", help="skip the --reset confirmation question")
    objParser.add_argument("--db", default=None, help="database file to use (default: data/swollenhippo_crm.db)")
    objArgs = objParser.parse_args(lstArgs)
    strPath = objArgs.db or config.strDatabasePath

    try:
        if objArgs.reset:
            if os.path.exists(strPath) and not objArgs.yes:
                strAnswer = input("This renames your current database to a backup and starts a fresh one "
                                  "with ONLY sample data.\nType RESET to continue: ")
                if strAnswer.strip() != "RESET":
                    print("Cancelled. Nothing was changed.")
                    return 1
            strBackup = backUpDatabase(strPath)
            if strBackup:
                print("Previous database saved as:", strBackup)

        dctCounts = seedDatabase(strPath)
    except SeedAbortedError as objError:
        print(objError)
        return 1
    except (sqlite3.Error, OSError) as objError:
        print("Sample data could not be added; no changes were saved.\nDetails:", objError)
        return 1

    print("Sample data added to:", strPath)
    for strTable, intCount in dctCounts.items():
        print("  {:<22} {}".format(strTable, intCount))
    lstQuotes, lstOrders = dashboard_repository.countByStatus(strPath)
    print("  quotes by status:  " + ", ".join("{} {}".format(dctRow["status"], dctRow["total"]) for dctRow in lstQuotes))
    print("  orders by status:  " + ", ".join("{} {}".format(dctRow["status"], dctRow["total"]) for dctRow in lstOrders))
    print("\nNext: python3 scripts/verify_database.py   (then launch the app: python3 main.py)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
