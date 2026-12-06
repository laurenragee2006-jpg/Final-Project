"""
database package — the ONLY part of the SwollenHippo CRM that contains SQL.

Modules:
    schema.py               CREATE TABLE / INDEX / TRIGGER statements
    db_manager.py           connections, transactions, read helpers, initialization
    customer_repository.py  customers table
    note_repository.py      customer_notes table
    quote_repository.py     quotes table
    order_repository.py     orders and order_status_history tables
    shipment_repository.py  shipments table
    dashboard_repository.py read-only counts for the dashboard and seed reports
"""
