# AGENTS.md — SwollenHippo Industries CRM System

## 1. Project Overview
This project is a standalone desktop Customer Relationship Management (CRM) application developed for **SwollenHippo Industries**, a rapid prototyping and engineering business located in Cookeville, Tennessee. The company provides additive manufacturing/3D printing, rapid prototyping, product design, process engineering, software engineering, and product development consulting.

The application replaces manual spreadsheets and disconnected files by enabling employees to:
- View real-time operational metrics on a central dashboard.
- Create, search, edit, and deactivate/reactivate customer records (soft-delete only; permanent deletion is prohibited).
- Record and review unlimited customer interaction notes in reverse chronological order.
- Create, edit, accept, or decline project quotes, converting accepted quotes into orders without re-entering project details.
- Manage orders across a strict lifecycle (`Accepted` → `Scheduled` → `In-Progress` → `Ready To Ship` → `Shipped` → `Delivered`, plus `Cancelled` where permitted) with full status audit history.
- Record shipping details before marking orders as `Shipped`.

## 2. Technical Environment
- **Language:** Python 3.10 or newer (developed and tested on Python 3.10 and 3.12), with the standard `tkinter` module available (on Linux Mint/Ubuntu: `sudo apt install python3-tk`)
- **GUI Framework:** `customtkinter`
- **Database:** SQLite3 via Python's built-in `sqlite3` module
- **Approved External Libraries:**
  - `customtkinter` (modern desktop UI widgets)
  - `Pillow` (`PIL`, for brand logos, icons, and image rendering)
  - Python standard library modules (`sqlite3`, `uuid`, `datetime`, `re`, `unicodedata`, `logging`, `argparse`, `unittest`, `tkinter`, etc.)
  - Listed in `requirements.txt` (`customtkinter>=5.2.0`, `Pillow>=9.2.0`). `tests/test_code_standards.py` fails if any other third-party package is imported.
- **Offline Requirement:** Once developed, the application must run completely offline with zero dependency on external AI APIs or internet connectivity.
- **Additional Libraries:** Do not install or import any additional third-party libraries without explicitly explaining why they are needed and obtaining developer approval.

## 3. Coding Standards
- **Naming Convention:** Strictly use **Hungarian notation combined with `camelCase`** for all variables, parameters, attributes, and UI widgets:
  - Strings: `strFirstName`, `strEmail`, `strStatus`
  - Integers: `intCount`, `intRowIndex`
  - Floats: `fltQuoteAmount`, `fltShippingCost`
  - Booleans: `blnIsActive`, `blnIsValid`
  - Lists / Tuples: `lstCustomers`, `tplRow`
  - Dictionaries: `dctCustomer`, `dctMetrics`
  - Database / Class Objects: `objConn`, `objCursor`, `objDbManager`
  - CustomTkinter Widgets: `frmMain`, `frmSidebar`, `lblTitle`, `btnSave`, `entEmail`, `cmbStatus`, `txtNotes`
  - Additional approved widget/object prefixes: `tbl` (DataTable / ttk.Treeview, e.g. `tblOrders`), `swt` (switches, e.g. `swtShowInactive`), `tab` (tab views, e.g. `tabCustomerDetail`), `img` (images, e.g. `imgLogo`)
  - Callbacks passed as parameters use the `obj` prefix (e.g. `objCommand`, `objOnOpen`, `objOpenHandler`); exception details use `objExcType` / `objExcValue`.
  - The complete approved prefix list is `str int flt bln lst tpl dct obj frm lbl btn ent cmb txt tbl swt tab img`. `tests/test_code_standards.py` checks every variable, parameter and attribute in the application and test code against it.
- **Functions & Classes:** Use clear `camelCase` or `PascalCase` for classes and descriptive `camelCase` verb-noun names for functions/methods (e.g., `createCustomer()`, `validateEmailFormat()`).
- **Formatting & Style:** Follow PEP 8 layout guidelines (4-space indentation, clean spacing, modular functions).
- **Code Comments:** Include clear, beginner-friendly comments explaining module purpose, complex logic, SQL queries, validation rules, and UI event bindings so the code is easy to read and explain during walkthroughs.

## 4. Application Architecture
- **Final Layout (approved in Phase 3, see `docs/PLAN.md`):**
  - `main.py` — entry point: logging, database initialization, logo, main window
  - `config.py` — all fixed values (paths, statuses, service types, carriers, states, text/money/year limits, date formats)
  - `database/` — `db_manager.py` (connections and transactions), `schema.py` (tables, indexes, triggers), one repository per table, `dashboard_repository.py`. The ONLY place SQL is written.
  - `logic/` — business rules (`*_service.py`), `status_rules.py` (order state machine), `errors.py` (`CrmError` hierarchy). No SQL, no widgets.
  - `validation/validators.py` — input checks and display formatting
  - `gui/` — `app_window.py` (single window + sidebar), `theme.py`, `widgets.py`, `brand_assets.py`, and `gui/views/` (one file per screen)
  - `scripts/` — `seed_data.py` (fictional sample data), `verify_database.py` (health check)
  - `tests/` — `unittest` suites run against temporary databases only
  - `data/` and `assets/` — created automatically at runtime
- **Layer Rule:** `gui` → `logic` → `validation` / `database`. Screens never import `sqlite3`; the database layer never imports `gui`.
- **Modular Structure:** Separate concerns cleanly across files (e.g., entry point, database manager, validation utilities, and modular GUI views/frames) rather than placing all code in a single monolithic script.
- **File Structure Approval:** Before creating the initial project directory and files, propose the exact folder and file layout and wait for explicit human approval.
- **No Disconnected Popups:** Build an integrated single-window desktop application with consistent navigation (e.g., persistent sidebar/navigation bar switching main content frames) rather than disconnected popup forms.

## 5. Database Standards
- **Relational Design:** Use SQLite with `PRAGMA foreign_keys = ON;` enforced on every connection.
- **Schema Integrity:** Define explicit `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, and appropriate data types across all tables (`customers`, `customer_notes`, `quotes`, `orders`, `order_status_history`, `shipments`).
- **Quote-to-Order Relationship:** Quotes and orders must maintain distinct unique IDs (e.g., UUIDs), with each order linked via foreign key to its originating `Quote ID` so accepted quotes transfer data seamlessly without manual re-entry.
- **Security:** Use **parameterized SQL queries (`?` placeholders)** for every `INSERT`, `SELECT`, and `UPDATE` (the application has no `DELETE` statements). Never use string concatenation, `.format()`, or f-strings to build SQL. Search text used with `LIKE` is escaped with `escapeLikeText()` and passed as a `?` value.
- **Transactions:** Every write runs inside `db_manager.runTransaction()` (explicit `BEGIN` / `COMMIT` / `ROLLBACK`). Multi-step actions (accept quote + create order + first history row; status change + history row) use the `...InTransaction` repository functions so they save all-or-nothing.
- **Storage Formats:** Money is stored as whole cents (`INTEGER`, e.g. `quote_amount_cents`); dates as ISO text (`YYYY-MM-DD`) and timestamps as `YYYY-MM-DD HH:MM:SS`; the UI uses `MM/DD/YYYY` and `$X,XXX.XX`. Readable numbers `Q-YYYY-NNNN` / `O-YYYY-NNNN` sit alongside UUID primary keys.
- **Approved Limits:** money up to `$9,999,999.99` (`config.fltMaxMoneyAmount`); years 2000–2099 (`config.intMinYear`, `config.intMaxYear`); names up to 100 characters, long text up to 5,000.
- **Persistence & Initialization:** Automatically initialize the SQLite database file and required tables on startup if they do not exist, while preserving all existing records across application restarts.
- **Soft Delete Policy:** Never permanently delete customer records from the database or GUI; use an `Active` / `Inactive` status flag instead.
- **No Permanent Deletion Anywhere:** `BEFORE DELETE` triggers block deletes on `customers`, `customer_notes`, `quotes`, `orders`, `order_status_history`, and `shipments`, and a `BEFORE UPDATE` trigger makes `order_status_history` append-only.
- **Error Logging:** Technical details go to `data/crm_errors.log`; employees see friendly `CrmError` messages.

## 6. GUI Standards
- **Visual Identity:** Use a clean, cohesive **darker blue** theme tailored to SwollenHippo Industries (e.g., deep navy/slate primary panels `#0F172A` / `#1E293B`, rich royal/steel blue accents `#1D4ED8` / `#2563EB`, crisp off-white/light-slate typography `#F8FAFC` / `#CBD5E1`, and high-contrast status badges). One amber brand accent, `#F59E0B` (`theme.strColorHighlight`), marks table headings and dashboard numbers. All colors and fonts live in `gui/theme.py`.
- **Logo:** `assets/swollenhippo_logo.png` is drawn with Pillow by `gui/brand_assets.py` on first launch if missing; the sidebar falls back to a text logo if it cannot be created.
- **Tables:** Every list uses the shared `DataTable` (ttk.Treeview, style `Crm.Treeview`) with column dividers, "…" for text wider than its column, and an empty-state message.
- **Usability for Non-Technical Staff:** Design every screen for business employees without a software development background.
- **Layout & Readability:**
  - Provide clear labels on all input fields, dropdowns, and buttons.
  - Maintain consistent fonts, padding, alignment, and sufficient color contrast.
  - Prevent text clipping or obscured widgets on standard desktop resolutions.
- **User Feedback:** Display clear confirmation dialogs for major actions (e.g., deactivating a customer, accepting/declining a quote, cancelling an order, shipping an order) and informative success/error messages explaining what went wrong and how to fix it.

## 7. Development Workflow
- **Status:** Phases 1–11 complete (2026-12-05). Phase history and every approved decision are recorded in `docs/PLAN.md`.
- **Phase-by-Phase Execution:** Work strictly one development phase at a time as directed by the developer. Do not jump ahead to future phases or implement unrequested features.
- **Plan Before Coding:** For every phase, outline the files to be created or modified, the logic to be implemented, and any architectural decisions before writing code.
- **Canonical Status Mapping:**
  - Quote statuses: `Pending`, `Accepted`, `Declined`
  - Order statuses: `Accepted`, `Scheduled`, `In-Progress`, `Ready To Ship`, `Shipped`, `Delivered`, `Cancelled`
  - Dashboard mapping:
    - *Outstanding Quotes* = Quotes with status `Pending`
    - *Accepted Orders* = Orders with status `Accepted` or `Scheduled`
    - *Orders in Production* = Orders with status `In-Progress`
    - *Completed Orders Awaiting Shipment* = Orders with status `Ready To Ship`
    - *Shipped Orders* = Orders with status `Shipped`

## 8. Human Approval Checkpoints
You **must pause and request explicit human approval** before:
1. Creating or changing the project file and folder structure.
2. Creating or altering the SQLite database schema (tables, columns, keys, constraints).
3. Implementing major changes across multiple files or refactoring existing working modules.
4. Adding any third-party Python package beyond `customtkinter` and `Pillow`.
5. Implementing destructive actions or modifying status transition rules.

## 9. Testing Requirements
- **Dual Testing Approach:** Support both automated/agentic verification scripts and manual GUI walkthrough testing.
- **Validation & Exception Handling:** Wrap database and user-input workflows in `try...except` blocks so invalid inputs (missing required fields, invalid emails, invalid phone numbers, invalid ZIP codes, invalid dates, negative/non-numeric currency amounts, invalid order status transitions, nonexistent customer IDs, or shipping an incomplete order) never crash the application.
- **Repeatable Tests:** When asked to test, write and execute repeatable test cases covering CRUD operations, validation rules, status transition guards, and database persistence, then report pass/fail results clearly.
- **Test Isolation:** Tests always pass a temporary database path (`strDatabasePath`) and never open `data/swollenhippo_crm.db`.
- **How to Run:** `python3 -m unittest discover -s tests -t . -v` (177 tests at delivery, including MT01–MT20 scenario tests and code-standards checks), then `python3 scripts/verify_database.py`.

## 10. Documentation Requirements
- **Inline Comments:** Maintain thorough comments throughout all `.py` files explaining functions, SQL queries, UI callbacks, and business rules.
- **Project Documentation:** Maintain an accurate `README.md` with setup, library installation, database initialization, and launch instructions, and record approved decisions in `docs/PLAN.md`.
- **Code Walkthrough Readiness:** Structure code clearly so every module, database query, event handler, and validation check can be explained step-by-step during the post-development code walkthrough.

## 11. Restrictions
- **Do NOT** build the entire application in one shot.
- **Do NOT** permanently delete customer records in the GUI or database.
- **Do NOT** allow an order to be marked `Shipped` unless all required shipping information (Shipping Date, Carrier, Tracking Number, Shipping Cost, Shipping Address) is recorded.
- **Do NOT** allow invalid backward or skipped status transitions (e.g., jumping from `Accepted` directly to `Shipped`).
- **Do NOT** use real people's names, emails, phone numbers, or addresses when generating sample/seed data.
- **Do NOT** modify files outside the current phase's scope without permission.
