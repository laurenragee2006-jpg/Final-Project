"""
main.py — Starts the SwollenHippo Industries CRM.

Run from the project folder:
    python3 main.py

Startup steps:
  1. Set up the error log (data/crm_errors.log).
  2. Create the database and any missing tables (never deletes existing data).
  3. Draw the logo with Pillow if assets/swollenhippo_logo.png is missing.
  4. Open the main window and hand control to Tkinter's event loop.

If the database cannot be opened, a clear message is shown and the app
closes cleanly. If only the logo fails, the app continues with a text logo.
"""

import logging
import os
import sqlite3
import sys
import tkinter as tk
from tkinter import messagebox

import config
from database.db_manager import initializeDatabase

objLogger = logging.getLogger("swollenhippo_crm")


def configureLogging():
    """Send warnings and errors (with full technical details) to data/crm_errors.log."""
    os.makedirs(config.strDataFolder, exist_ok=True)
    logging.basicConfig(
        filename=config.strErrorLogPath,
        level=logging.WARNING,
        format="%(asctime)s  %(levelname)s  %(name)s  %(message)s",
    )


def showStartupError(strMessage):
    """Show an error before the main window exists (uses a hidden plain Tk window)."""
    objHiddenRoot = tk.Tk()
    objHiddenRoot.withdraw()
    messagebox.showerror("SwollenHippo CRM could not start", strMessage, parent=objHiddenRoot)
    objHiddenRoot.destroy()


def main():
    configureLogging()

    # Step 2: database (required: the app cannot work without it).
    try:
        initializeDatabase()
    except (sqlite3.Error, OSError):
        objLogger.exception("Startup failed: database could not be initialized")
        showStartupError(
            "The customer database could not be opened or created at:\n\n{}\n\n"
            "Make sure the project folder is not read-only and has free disk space, "
            "then start the app again. Details were saved to data/crm_errors.log."
            .format(config.strDatabasePath))
        return 1

    # Step 3: logo (optional: a text logo is used if this fails).
    # Imported here so a missing GUI library is reported clearly below.
    try:
        from gui import brand_assets
        from gui.app_window import AppWindow
    except ImportError as objError:
        objLogger.exception("Startup failed: a required library is missing")
        print("A required library is missing: {}\n"
              "Install the requirements with:  pip install -r requirements.txt".format(objError))
        return 1

    try:
        brand_assets.ensureLogoExists()
    except Exception:
        objLogger.exception("Logo could not be created; using the text logo instead")

    # Step 4: open the window. mainloop() runs until the window is closed.
    objApp = AppWindow()
    objApp.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
