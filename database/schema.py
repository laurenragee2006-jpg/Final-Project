"""
schema.py — SQL statements that build the SwollenHippo CRM database.

This file only DEFINES the SQL text. database/db_manager.py runs it.

Key ideas used below (explained for beginners):
  * PRIMARY KEY  - the column that uniquely identifies each row.
  * FOREIGN KEY  - a column that must match a primary key in another table,
                   so (for example) a note can never point to a customer that
                   does not exist.
  * ON DELETE RESTRICT - the database refuses to delete a parent row while
                   child rows still point to it (no "cascading" deletes).
  * NOT NULL     - the column must always have a value.
  * CHECK (...)  - a rule every row must pass, e.g. status must be one of an
                   approved list, or money must not be negative.
  * TRIGGER      - SQL that runs automatically when something happens. We use
                   triggers to BLOCK permanent deletes and history rewrites.
  * IF NOT EXISTS - "only create this if it is missing", so running the
                   setup again never wipes existing data.

Conventions (approved in docs/PLAN.md):
  * IDs are TEXT UUIDs. Quotes/orders also have readable numbers (Q-2026-0001).
  * Money is INTEGER cents ($1,234.50 is stored as 123450).
  * Dates are ISO text 'YYYY-MM-DD'; timestamps 'YYYY-MM-DD HH:MM:SS'.
    The check "date(x, '+0 days') IS x" only passes for a real calendar date
    written in exactly that format. Adding '+0 days' forces SQLite to
    recalculate the date, so an impossible date such as '2026-02-30' becomes
    '2026-03-02' and no longer matches (older SQLite versions would otherwise
    let it through). '02/14/2026' returns NULL and is also rejected.
  * The allowed-value lists below must match config.py. The schema tests
    verify this automatically.

These are fixed SQL statements with no user values in them. All statements
that DO use user values (in the repository modules) use ? placeholders.
"""

# ---------------------------------------------------------------------------
# TABLES
# ---------------------------------------------------------------------------

strCreateCustomersTable = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id      TEXT PRIMARY KEY NOT NULL,
    first_name       TEXT NOT NULL
                     CHECK (length(trim(first_name)) > 0 AND length(first_name) <= 100),
    last_name        TEXT NOT NULL
                     CHECK (length(trim(last_name)) > 0 AND length(last_name) <= 100),
    company_name     TEXT
                     CHECK (company_name IS NULL OR length(company_name) <= 100),
    email            TEXT NOT NULL COLLATE NOCASE UNIQUE
                     CHECK (length(trim(email)) > 0),
    phone            TEXT NOT NULL
                     CHECK (phone GLOB '([0-9][0-9][0-9]) [0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    street_address   TEXT NOT NULL CHECK (length(trim(street_address)) > 0),
    city             TEXT NOT NULL CHECK (length(trim(city)) > 0),
    state            TEXT NOT NULL CHECK (state GLOB '[A-Z][A-Z]'),
    zip_code         TEXT NOT NULL
                     CHECK (zip_code GLOB '[0-9][0-9][0-9][0-9][0-9]'
                         OR zip_code GLOB '[0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    customer_type    TEXT NOT NULL
                     CHECK (customer_type IN ('Individual', 'Business')),
    customer_status  TEXT NOT NULL DEFAULT 'Active'
                     CHECK (customer_status IN ('Active', 'Inactive')),
    date_created     TEXT NOT NULL
                     CHECK (datetime(date_created, '+0 days') IS date_created),

    -- Business customers must have a company name.
    CHECK (customer_type <> 'Business'
           OR (company_name IS NOT NULL AND length(trim(company_name)) > 0))
);
"""

strCreateCustomerNotesTable = """
CREATE TABLE IF NOT EXISTS customer_notes (
    note_id          TEXT PRIMARY KEY NOT NULL,
    customer_id      TEXT NOT NULL
                     REFERENCES customers (customer_id) ON DELETE RESTRICT,
    note_timestamp   TEXT NOT NULL
                     CHECK (datetime(note_timestamp, '+0 days') IS note_timestamp),
    employee_name    TEXT NOT NULL
                     CHECK (length(trim(employee_name)) > 0 AND length(employee_name) <= 100),
    note_category    TEXT NOT NULL
                     CHECK (note_category IN ('Phone Call', 'Email', 'In-Person Meeting',
                                              'Project Discussion', 'Customer Concern',
                                              'General Note')),
    note_text        TEXT NOT NULL
                     CHECK (length(trim(note_text)) > 0 AND length(note_text) <= 5000)
);
"""

strCreateQuotesTable = """
CREATE TABLE IF NOT EXISTS quotes (
    quote_id                   TEXT PRIMARY KEY NOT NULL,
    quote_number               TEXT NOT NULL UNIQUE
                               CHECK (quote_number GLOB 'Q-[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    customer_id                TEXT NOT NULL
                               REFERENCES customers (customer_id) ON DELETE RESTRICT,
    project_name               TEXT NOT NULL
                               CHECK (length(trim(project_name)) > 0 AND length(project_name) <= 100),
    project_description        TEXT NOT NULL
                               CHECK (length(trim(project_description)) > 0
                                      AND length(project_description) <= 5000),
    service_type               TEXT NOT NULL
                               CHECK (service_type IN ('Additive Manufacturing / 3D Printing',
                                                       'Rapid Prototyping', 'Product Design',
                                                       'Process Engineering', 'Software Engineering',
                                                       'Product Development Consulting')),
    -- typeof() = 'integer' guarantees whole cents (no 12.5 cents).
    quote_amount_cents         INTEGER NOT NULL
                               CHECK (typeof(quote_amount_cents) = 'integer' AND quote_amount_cents > 0),
    quote_date                 TEXT NOT NULL
                               CHECK (date(quote_date, '+0 days') IS quote_date),
    estimated_completion_date  TEXT NOT NULL
                               CHECK (date(estimated_completion_date, '+0 days') IS estimated_completion_date),
    quote_status               TEXT NOT NULL DEFAULT 'Pending'
                               CHECK (quote_status IN ('Pending', 'Accepted', 'Declined')),
    internal_notes             TEXT
                               CHECK (internal_notes IS NULL OR length(internal_notes) <= 5000),
    date_created               TEXT NOT NULL
                               CHECK (datetime(date_created, '+0 days') IS date_created),
    decision_date              TEXT
                               CHECK (decision_date IS NULL OR datetime(decision_date, '+0 days') IS decision_date),

    -- A project cannot finish before it was quoted.
    CHECK (estimated_completion_date >= quote_date)
);
"""

strCreateOrdersTable = """
CREATE TABLE IF NOT EXISTS orders (
    order_id                   TEXT PRIMARY KEY NOT NULL,
    order_number               TEXT NOT NULL UNIQUE
                               CHECK (order_number GLOB 'O-[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    -- UNIQUE here means one quote can create at most one order.
    quote_id                   TEXT NOT NULL UNIQUE
                               REFERENCES quotes (quote_id) ON DELETE RESTRICT,
    customer_id                TEXT NOT NULL
                               REFERENCES customers (customer_id) ON DELETE RESTRICT,
    project_name               TEXT NOT NULL
                               CHECK (length(trim(project_name)) > 0 AND length(project_name) <= 100),
    project_description        TEXT NOT NULL
                               CHECK (length(trim(project_description)) > 0
                                      AND length(project_description) <= 5000),
    service_type               TEXT NOT NULL
                               CHECK (service_type IN ('Additive Manufacturing / 3D Printing',
                                                       'Rapid Prototyping', 'Product Design',
                                                       'Process Engineering', 'Software Engineering',
                                                       'Product Development Consulting')),
    order_amount_cents         INTEGER NOT NULL
                               CHECK (typeof(order_amount_cents) = 'integer' AND order_amount_cents > 0),
    estimated_completion_date  TEXT NOT NULL
                               CHECK (date(estimated_completion_date, '+0 days') IS estimated_completion_date),
    order_status               TEXT NOT NULL DEFAULT 'Accepted'
                               CHECK (order_status IN ('Accepted', 'Scheduled', 'In-Progress',
                                                       'Ready To Ship', 'Shipped', 'Delivered',
                                                       'Cancelled')),
    date_created               TEXT NOT NULL
                               CHECK (datetime(date_created, '+0 days') IS date_created),
    last_status_change         TEXT NOT NULL
                               CHECK (datetime(last_status_change, '+0 days') IS last_status_change)
);
"""

strCreateOrderStatusHistoryTable = """
CREATE TABLE IF NOT EXISTS order_status_history (
    -- AUTOINCREMENT numbers rows in the order they were written.
    history_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id         TEXT NOT NULL
                     REFERENCES orders (order_id) ON DELETE RESTRICT,
    -- NULL only on the very first row (when the order is created).
    previous_status  TEXT
                     CHECK (previous_status IS NULL
                            OR previous_status IN ('Accepted', 'Scheduled', 'In-Progress',
                                                   'Ready To Ship', 'Shipped', 'Delivered',
                                                   'Cancelled')),
    new_status       TEXT NOT NULL
                     CHECK (new_status IN ('Accepted', 'Scheduled', 'In-Progress',
                                           'Ready To Ship', 'Shipped', 'Delivered',
                                           'Cancelled')),
    changed_at       TEXT NOT NULL
                     CHECK (datetime(changed_at, '+0 days') IS changed_at),
    employee_name    TEXT NOT NULL
                     CHECK (length(trim(employee_name)) > 0 AND length(employee_name) <= 100),
    change_reason    TEXT
                     CHECK (change_reason IS NULL OR length(change_reason) <= 5000),

    -- A cancellation must always explain why.
    CHECK (new_status <> 'Cancelled'
           OR (change_reason IS NOT NULL AND length(trim(change_reason)) > 0))
);
"""

strCreateShipmentsTable = """
CREATE TABLE IF NOT EXISTS shipments (
    shipment_id          TEXT PRIMARY KEY NOT NULL,
    -- UNIQUE here means one shipment per order.
    order_id             TEXT NOT NULL UNIQUE
                         REFERENCES orders (order_id) ON DELETE RESTRICT,
    shipping_date        TEXT NOT NULL
                         CHECK (date(shipping_date, '+0 days') IS shipping_date),
    carrier              TEXT NOT NULL
                         CHECK (carrier IN ('UPS', 'FedEx', 'USPS', 'Other')),
    carrier_other_name   TEXT
                         CHECK (carrier_other_name IS NULL OR length(carrier_other_name) <= 100),
    -- Required for EVERY carrier (approved decision: e.g. "N/A - Local Pickup").
    tracking_number      TEXT NOT NULL
                         CHECK (length(trim(tracking_number)) > 0 AND length(tracking_number) <= 100),
    shipping_cost_cents  INTEGER NOT NULL
                         CHECK (typeof(shipping_cost_cents) = 'integer' AND shipping_cost_cents >= 0),
    ship_street          TEXT NOT NULL CHECK (length(trim(ship_street)) > 0),
    ship_city            TEXT NOT NULL CHECK (length(trim(ship_city)) > 0),
    ship_state           TEXT NOT NULL CHECK (ship_state GLOB '[A-Z][A-Z]'),
    ship_zip             TEXT NOT NULL
                         CHECK (ship_zip GLOB '[0-9][0-9][0-9][0-9][0-9]'
                             OR ship_zip GLOB '[0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9]'),
    shipping_notes       TEXT
                         CHECK (shipping_notes IS NULL OR length(shipping_notes) <= 5000),
    date_created         TEXT NOT NULL
                         CHECK (datetime(date_created, '+0 days') IS date_created),
    date_updated         TEXT NOT NULL
                         CHECK (datetime(date_updated, '+0 days') IS date_updated),

    -- If the carrier is "Other", the carrier's name is required.
    CHECK (carrier <> 'Other'
           OR (carrier_other_name IS NOT NULL AND length(trim(carrier_other_name)) > 0))
);
"""

# ---------------------------------------------------------------------------
# INDEXES (make searching and filtering faster)
# ---------------------------------------------------------------------------

tplIndexStatements = (
    "CREATE INDEX IF NOT EXISTS idx_customers_last_name ON customers (last_name);",
    "CREATE INDEX IF NOT EXISTS idx_customers_company_name ON customers (company_name);",
    "CREATE INDEX IF NOT EXISTS idx_quotes_customer_id ON quotes (customer_id);",
    "CREATE INDEX IF NOT EXISTS idx_quotes_status ON quotes (quote_status);",
    "CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders (customer_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (order_status);",
    "CREATE INDEX IF NOT EXISTS idx_notes_customer_time "
    "ON customer_notes (customer_id, note_timestamp);",
    "CREATE INDEX IF NOT EXISTS idx_history_order_time "
    "ON order_status_history (order_id, changed_at);",
)

# ---------------------------------------------------------------------------
# TRIGGERS (block permanent deletes and history rewrites)
# ---------------------------------------------------------------------------
# RAISE(ABORT, 'message') cancels the statement and returns the message as
# an error, which Python receives as sqlite3.IntegrityError.

tplTriggerStatements = (
    """
    CREATE TRIGGER IF NOT EXISTS trg_customers_block_delete
    BEFORE DELETE ON customers
    BEGIN
        SELECT RAISE(ABORT, 'Customers cannot be deleted; set them Inactive instead.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_customer_notes_block_delete
    BEFORE DELETE ON customer_notes
    BEGIN
        SELECT RAISE(ABORT, 'Customer notes cannot be deleted.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_quotes_block_delete
    BEFORE DELETE ON quotes
    BEGIN
        SELECT RAISE(ABORT, 'Quotes cannot be deleted.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_orders_block_delete
    BEFORE DELETE ON orders
    BEGIN
        SELECT RAISE(ABORT, 'Orders cannot be deleted.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_history_block_delete
    BEFORE DELETE ON order_status_history
    BEGIN
        SELECT RAISE(ABORT, 'Order status history cannot be deleted.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_shipments_block_delete
    BEFORE DELETE ON shipments
    BEGIN
        SELECT RAISE(ABORT, 'Shipment records cannot be deleted.');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_history_block_update
    BEFORE UPDATE ON order_status_history
    BEGIN
        SELECT RAISE(ABORT, 'Order status history cannot be changed.');
    END;
    """,
)

# ---------------------------------------------------------------------------
# Run order: parent tables before child tables (foreign keys need the
# parent to exist first), then indexes, then triggers.
# ---------------------------------------------------------------------------

tplSchemaStatements = (
    strCreateCustomersTable,
    strCreateCustomerNotesTable,
    strCreateQuotesTable,
    strCreateOrdersTable,
    strCreateOrderStatusHistoryTable,
    strCreateShipmentsTable,
) + tplIndexStatements + tplTriggerStatements

# Names the verification script and tests expect to find.
tplExpectedTables = (
    "customers",
    "customer_notes",
    "quotes",
    "orders",
    "order_status_history",
    "shipments",
)

tplExpectedIndexes = (
    "idx_customers_last_name",
    "idx_customers_company_name",
    "idx_quotes_customer_id",
    "idx_quotes_status",
    "idx_orders_customer_id",
    "idx_orders_status",
    "idx_notes_customer_time",
    "idx_history_order_time",
)

tplExpectedTriggers = (
    "trg_customers_block_delete",
    "trg_customer_notes_block_delete",
    "trg_quotes_block_delete",
    "trg_orders_block_delete",
    "trg_history_block_delete",
    "trg_shipments_block_delete",
    "trg_history_block_update",
)
