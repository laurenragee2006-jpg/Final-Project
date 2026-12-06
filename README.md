# SwollenHippo Industries CRM

A desktop Customer Relationship Management (CRM) application for **SwollenHippo Industries**, a rapid prototyping and engineering company in Cookeville, Tennessee. Employees use it to manage customers and their notes, create quotes, turn accepted quotes into orders, track each order from scheduling to delivery, and record shipping details. A dashboard shows the current state of the business.

The app runs entirely offline. All data is stored in a local SQLite database file.

---

## Features

- **Dashboard:** six live metric cards (customers, outstanding quotes, accepted orders, orders in production, completed orders awaiting shipment, shipped orders), quick actions, and recent order activity. Click a card to open the matching list.
- **Customers:** add, search, edit, deactivate and reactivate. Customers are never deleted.
- **Customer notes:** unlimited notes per customer, each with an automatic timestamp, employee name and category, shown newest first.
- **Quotes:** create, edit (while Pending), accept or decline. Accepting a quote creates its order automatically, with no re-typing of project details.
- **Orders:** move forward one step at a time (Accepted → Scheduled → In-Progress → Ready To Ship → Shipped → Delivered), or cancel with a required reason. Every change is recorded in the order's status history with the employee's name.
- **Shipping:** an order cannot be marked Shipped until its shipping date, carrier, tracking number, cost and address are saved.
- **Validation and error handling:** every form explains exactly what to fix; unexpected problems are logged to `data/crm_errors.log` instead of crashing the app.

---

## Requirements

| Requirement | Version | Notes |
| --- | --- | --- |
| Python | 3.10 or newer | Developed on Python 3.12 (Linux Mint) |
| tkinter | included with Python | On Linux Mint / Ubuntu install it with `sudo apt install python3-tk` |
| customtkinter | 5.2.0 or newer | Modern desktop widgets |
| Pillow | 9.2.0 or newer | Draws the SwollenHippo logo |

Everything else (`sqlite3`, `uuid`, `datetime`, `re`, `unittest`, …) is part of the Python standard library. No internet connection or external API is needed to run the app.

---

## Installation

Run these commands in a terminal from the project folder (the folder that contains `main.py`).

### Linux Mint / Ubuntu

```bash
sudo apt install python3-tk python3-venv      # one time only
python3 -m venv .venv                          # create a virtual environment
source .venv/bin/activate                      # turn it on (repeat in every new terminal)
pip install -r requirements.txt                # install customtkinter and Pillow
```

### Windows

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> On Windows use `py` (or `python`) wherever this guide says `python3`.

---

## Running the application

```bash
source .venv/bin/activate      # if not already active
python3 main.py
```

On startup the app:

1. Creates `data/` and the error log `data/crm_errors.log` if needed.
2. Opens `data/swollenhippo_crm.db`, or creates it with every table, index and trigger if it does not exist. Existing data is never changed or removed.
3. Draws `assets/swollenhippo_logo.png` with Pillow if the file is missing (a text logo is used if that fails).
4. Opens the main window on the Dashboard.

The window opens at 1366 × 768 and can be resized down to 1180 × 680.

---

## The database

### Included sample data

`data/swollenhippo_crm.db` is delivered with **fictional sample data only**: invented names, `example.com` email addresses, (931) 555-01xx phone numbers, and "Sample / Demo / Placeholder" street addresses. No real people or businesses are included.

| Table | Records |
| --- | --- |
| Customers | 6 (5 Active, 1 Inactive) |
| Customer notes | 12 |
| Quotes | 12 (2 Pending, 9 Accepted, 1 Declined) |
| Orders | 9, covering every status: Accepted, Scheduled, In-Progress, Ready To Ship (2), Shipped, Delivered (2), Cancelled |
| Order status history | 35 |
| Shipments | 4 (UPS, FedEx, USPS, and Other / local pickup) |

### Automatic initialization

You never need to create the database by hand. `python3 main.py` creates it on first launch. To create or confirm it without opening the window:

```bash
python3 -m database.db_manager
```

### Resetting to fresh sample data

```bash
python3 scripts/seed_data.py --reset
```

Type `RESET` when asked. This **does not delete anything**: the current database is renamed to a dated backup such as `data/swollenhippo_crm.backup-20261205-171442.db`, and a new database with fresh sample data is created. Sample dates are set relative to today.

Other options: `--yes` skips the confirmation question; `--db PATH` seeds a different file. Without `--reset`, the script refuses to run if the database already contains records.

### Checking database health

```bash
python3 scripts/verify_database.py
```

This lists every table, index and trigger, runs SQLite's integrity and foreign-key checks, and prints record counts. It should end with `RESULT: PASS - database is healthy`.

---

## Running the tests

```bash
python3 -m unittest discover -s tests -t . -v
```

All 177 tests should pass (`OK`). The tests always use temporary database files, so `data/swollenhippo_crm.db` is never touched. They cover the schema, every validator, customers and notes, quotes, the order state machine, shipping, the dashboard, the MT01–MT20 manual test scenarios, and the coding standards (approved libraries, parameterized SQL, Hungarian naming).

---

## Project structure

```
main.py                 Starts the app (logging → database → logo → window)
config.py               All fixed values: paths, statuses, service types, carriers, limits
requirements.txt        customtkinter, Pillow
AGENTS.md               Coding standards and rules followed during development
README.md               This file
docs/PLAN.md            Approved architecture, schema, and decision log for every phase
database/               All SQL: connection/transactions, schema, one repository per table
logic/                  Business rules: services, order state machine, error types
validation/             Input checks and display formatting
gui/                    Main window, theme, shared widgets, logo
gui/views/              One file per screen
scripts/                seed_data.py, verify_database.py
tests/                  unittest suites (temporary databases only)
assets/                 swollenhippo_logo.png (created automatically if missing)
data/                   swollenhippo_crm.db and crm_errors.log
```

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `ModuleNotFoundError: No module named 'tkinter'` | Linux: `sudo apt install python3-tk`, then recreate the virtual environment |
| "A required library is missing" | Activate the virtual environment and run `pip install -r requirements.txt` |
| "The customer database could not be opened or created" | Make sure the project folder is not read-only and the disk has free space |
| Something went wrong while using the app | Your saved data is safe. Details are in `data/crm_errors.log` |
