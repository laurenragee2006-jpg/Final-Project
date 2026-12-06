"""
customer_list_view.py — The Customers screen: search, list, and open customers.

What employees can do here:
  * Type in the search box: results update as they type (name, company, or email,
    any capitalization, any part of the word).
  * Flip "Show inactive customers" to include deactivated customers (shown faded).
  * Double-click a row (or select it and click "View Details") to open it.
  * Click "+ Add Customer" to open a blank customer form.
"""

import customtkinter as ctk

from gui import theme
from gui.widgets import DataTable, createButton, showErrorDialog, showInfoDialog
from logic import customer_service
from logic.errors import CrmError


class CustomerListView(ctk.CTkFrame):

    intSearchDelayMs = 300   # wait this long after the last keystroke before searching

    def __init__(self, objMaster, objApp, strSearchText="", blnIncludeInactive=False):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strPendingSearchId = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.buildHeader()
        self.buildToolbar(strSearchText, blnIncludeInactive)
        self.buildTable()
        self.loadCustomers()
        self.entSearch.focus_set()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(frmHeader, text="Customers", font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(frmHeader, text="Search, view, and manage SwollenHippo customers.",
                     font=theme.tplFontBody, text_color=theme.strColorTextMuted).grid(
            row=1, column=0, sticky="w")
        self.btnAddCustomer = createButton(frmHeader, "+ Add Customer", self.handleAddClick,
                                           intWidth=170)
        self.btnAddCustomer.grid(row=0, column=1, rowspan=2, sticky="e")

    def buildToolbar(self, strSearchText, blnIncludeInactive):
        frmToolbar = ctk.CTkFrame(self, fg_color=theme.strColorPanel,
                                  corner_radius=theme.intCornerRadius)
        frmToolbar.grid(row=1, column=0, sticky="ew", padx=theme.intPadOuter,
                        pady=(0, theme.intPadInner))
        frmToolbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(frmToolbar, text="Search:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=0, padx=(14, 8),
                                                              pady=12)
        self.entSearch = ctk.CTkEntry(
            frmToolbar, height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, border_color=theme.strColorBorder,
            text_color=theme.strColorText, placeholder_text_color=theme.strColorTextFaint,
            placeholder_text="Type a name, company, or email...")
        self.entSearch.grid(row=0, column=1, sticky="ew", pady=12)
        if strSearchText:
            self.entSearch.insert(0, strSearchText)
        # UI event binding: every key press schedules a search; Enter searches now.
        self.entSearch.bind("<KeyRelease>", self.handleSearchTyping)
        self.entSearch.bind("<Return>", lambda objEvent: self.loadCustomers())

        self.btnClearSearch = createButton(frmToolbar, "Clear", self.handleClearClick,
                                           strStyle="secondary", intWidth=80)
        self.btnClearSearch.grid(row=0, column=2, padx=(8, 16), pady=12)

        self.swtShowInactive = ctk.CTkSwitch(
            frmToolbar, text="Show inactive customers", font=theme.tplFontBody,
            text_color=theme.strColorTextMuted, progress_color=theme.strColorAccent,
            command=self.loadCustomers)
        self.swtShowInactive.grid(row=0, column=3, padx=(0, 16), pady=12)
        if blnIncludeInactive:
            self.swtShowInactive.select()

        self.lblResultCount = ctk.CTkLabel(frmToolbar, text="", font=theme.tplFontSmall,
                                           text_color=theme.strColorTextFaint, width=110,
                                           anchor="e")
        self.lblResultCount.grid(row=0, column=4, padx=(0, 14), pady=12)

    def buildTable(self):
        lstColumns = [
            ("display_name", "Name", 190, "w"),
            ("company_name", "Company", 190, "w"),
            ("email", "Email", 230, "w"),
            ("phone", "Phone", 140, "w"),
            ("location", "City, State", 160, "w"),
            ("customer_type", "Type", 100, "w"),
            ("customer_status", "Status", 90, "w"),
        ]
        self.tblCustomers = DataTable(
            self, lstColumns, objOnOpen=self.openCustomer, intVisibleRows=14,
            strEmptyMessage="No customers match. Try a different search, or add a new customer.")
        self.tblCustomers.grid(row=2, column=0, sticky="nsew", padx=theme.intPadOuter)

        frmFooter = ctk.CTkFrame(self, fg_color="transparent")
        frmFooter.grid(row=3, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=theme.intPadInner)
        frmFooter.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmFooter, text="Tip: double-click a customer to open their details.",
                     font=theme.tplFontSmall, text_color=theme.strColorTextFaint).grid(
            row=0, column=0, sticky="w")
        self.btnViewDetails = createButton(frmFooter, "View Details", self.handleViewDetailsClick)
        self.btnViewDetails.grid(row=0, column=1, sticky="e")

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def loadCustomers(self):
        """Ask the customer service for matching customers and show them in the table."""
        self.strPendingSearchId = None
        strSearchText = self.entSearch.get()
        blnIncludeInactive = bool(self.swtShowInactive.get())
        try:
            lstCustomers = customer_service.searchCustomers(strSearchText, blnIncludeInactive)
        except CrmError as objError:
            showErrorDialog(self, "Could not load customers", objError.strMessage)
            return

        # Add display-only columns (the database stores names and city/state separately).
        for dctCustomer in lstCustomers:
            dctCustomer["display_name"] = customer_service.formatCustomerName(
                dctCustomer, blnIncludeCompany=False)
            dctCustomer["location"] = "{}, {}".format(dctCustomer["city"], dctCustomer["state"])

        self.tblCustomers.loadRows(
            lstCustomers, "customer_id",
            objIsMuted=lambda dctRow: dctRow["customer_status"] == "Inactive")
        intCount = len(lstCustomers)
        self.lblResultCount.configure(
            text="{} customer{}".format(intCount, "" if intCount == 1 else "s"))

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleSearchTyping(self, objEvent=None):
        """Search shortly after the employee stops typing (not on every single key)."""
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
        self.strPendingSearchId = self.after(self.intSearchDelayMs, self.loadCustomers)

    def handleClearClick(self):
        self.entSearch.delete(0, "end")
        self.loadCustomers()
        self.entSearch.focus_set()

    def handleAddClick(self):
        self.objApp.showView("customerForm")

    def handleViewDetailsClick(self):
        strCustomerId = self.tblCustomers.getSelectedId()
        if not strCustomerId:
            showInfoDialog(self, "Select a customer",
                           "Click a customer in the list first, then choose View Details.")
            return
        self.openCustomer(strCustomerId)

    def openCustomer(self, strCustomerId):
        self.objApp.showView("customerDetail", strCustomerId=strCustomerId)

    def destroy(self):
        # Cancel a scheduled search so it doesn't run after the screen closes.
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
            self.strPendingSearchId = None
        super().destroy()
