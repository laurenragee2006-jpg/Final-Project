"""
quote_list_view.py — The Quotes screen: search, filter by status, open quotes.

What employees can do here:
  * Search by quote number, project name, customer name, or company (results
    update as they type).
  * Filter by status: All Statuses, Pending, Accepted, or Declined.
  * Double-click a quote (or select it and click "View Quote") to open it.
  * Click "+ New Quote" to start a quote for any Active customer.
"""

import customtkinter as ctk

import config
from gui import theme
from gui.widgets import DataTable, createButton, showErrorDialog, showInfoDialog
from logic import quote_service
from logic.errors import CrmError
from validation import validators

strAllStatuses = "All Statuses"


class QuoteListView(ctk.CTkFrame):

    intSearchDelayMs = 300

    def __init__(self, objMaster, objApp, strSearchText="", strStatusFilter=strAllStatuses):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strPendingSearchId = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.buildHeader()
        self.buildToolbar(strSearchText, strStatusFilter)
        self.buildTable()
        self.loadQuotes()
        self.entSearch.focus_set()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmHeader, text="Quotes", font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(frmHeader, text="Create, review, and decide on project quotes.",
                     font=theme.tplFontBody, text_color=theme.strColorTextMuted).grid(
            row=1, column=0, sticky="w")
        self.btnNewQuote = createButton(frmHeader, "+ New Quote", self.handleNewQuoteClick,
                                        intWidth=160)
        self.btnNewQuote.grid(row=0, column=1, rowspan=2, sticky="e")

    def buildToolbar(self, strSearchText, strStatusFilter):
        frmToolbar = ctk.CTkFrame(self, fg_color=theme.strColorPanel,
                                  corner_radius=theme.intCornerRadius)
        frmToolbar.grid(row=1, column=0, sticky="ew", padx=theme.intPadOuter,
                        pady=(0, theme.intPadInner))
        frmToolbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(frmToolbar, text="Search:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=0, padx=(14, 8), pady=12)
        self.entSearch = ctk.CTkEntry(
            frmToolbar, height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, border_color=theme.strColorBorder,
            text_color=theme.strColorText, placeholder_text_color=theme.strColorTextFaint,
            placeholder_text="Quote #, project, customer, or company...")
        self.entSearch.grid(row=0, column=1, sticky="ew", pady=12)
        if strSearchText:
            self.entSearch.insert(0, strSearchText)
        self.entSearch.bind("<KeyRelease>", self.handleSearchTyping)
        self.entSearch.bind("<Return>", lambda objEvent: self.loadQuotes())

        ctk.CTkLabel(frmToolbar, text="Status:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=2, padx=(16, 8))
        self.cmbStatusFilter = ctk.CTkOptionMenu(
            frmToolbar, values=[strAllStatuses] + list(config.tplQuoteStatuses), width=150,
            height=theme.intInputHeight, font=theme.tplFontBody, fg_color=theme.strColorInput,
            button_color=theme.strColorAccent, button_hover_color=theme.strColorAccentHover,
            dropdown_font=theme.tplFontBody, dynamic_resizing=False,
            command=lambda strValue: self.loadQuotes())
        self.cmbStatusFilter.set(strStatusFilter)
        self.cmbStatusFilter.grid(row=0, column=3, pady=12)

        self.btnClearSearch = createButton(frmToolbar, "Clear", self.handleClearClick,
                                           strStyle="secondary", intWidth=80)
        self.btnClearSearch.grid(row=0, column=4, padx=(12, 12), pady=12)
        self.lblResultCount = ctk.CTkLabel(frmToolbar, text="", font=theme.tplFontSmall,
                                           text_color=theme.strColorTextFaint, width=90, anchor="e")
        self.lblResultCount.grid(row=0, column=5, padx=(0, 14), pady=12)

    def buildTable(self):
        lstColumns = [
            ("quote_number", "Quote #", 115, "w"),
            ("customer_display", "Customer", 230, "w"),
            ("project_name", "Project", 200, "w"),
            ("service_type", "Service", 210, "w"),
            ("amount_display", "Amount", 110, "e"),
            ("quote_date_display", "Quote Date", 105, "w"),
            ("quote_status", "Status", 95, "w"),
        ]
        self.tblQuotes = DataTable(
            self, lstColumns, objOnOpen=self.openQuote, intVisibleRows=14,
            strEmptyMessage="No quotes match. Try a different search or status, or create a new quote.")
        self.tblQuotes.grid(row=2, column=0, sticky="nsew", padx=theme.intPadOuter)

        frmFooter = ctk.CTkFrame(self, fg_color="transparent")
        frmFooter.grid(row=3, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)
        frmFooter.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmFooter, text="Tip: double-click a quote to open it.",
                     font=theme.tplFontSmall, text_color=theme.strColorTextFaint).grid(
            row=0, column=0, sticky="w")
        self.btnViewQuote = createButton(frmFooter, "View Quote", self.handleViewQuoteClick)
        self.btnViewQuote.grid(row=0, column=1, sticky="e")

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def getStatusFilter(self):
        strValue = self.cmbStatusFilter.get()
        return "" if strValue == strAllStatuses else strValue

    def loadQuotes(self):
        self.strPendingSearchId = None
        try:
            lstQuotes = quote_service.searchQuotes(self.entSearch.get(), self.getStatusFilter())
        except CrmError as objError:
            showErrorDialog(self, "Could not load quotes", objError.strMessage)
            return
        for dctQuote in lstQuotes:
            dctQuote["customer_display"] = quote_service.formatQuoteCustomer(dctQuote)
            dctQuote["amount_display"] = validators.formatCentsAsCurrency(dctQuote["quote_amount_cents"])
            dctQuote["quote_date_display"] = validators.formatIsoDateForDisplay(dctQuote["quote_date"])
        # Declined quotes are shown faded so open work stands out.
        self.tblQuotes.loadRows(lstQuotes, "quote_id",
                                objIsMuted=lambda dctRow: dctRow["quote_status"] == "Declined")
        intCount = len(lstQuotes)
        self.lblResultCount.configure(text="{} quote{}".format(intCount, "" if intCount == 1 else "s"))

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleSearchTyping(self, objEvent=None):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
        self.strPendingSearchId = self.after(self.intSearchDelayMs, self.loadQuotes)

    def handleClearClick(self):
        self.entSearch.delete(0, "end")
        self.cmbStatusFilter.set(strAllStatuses)
        self.loadQuotes()
        self.entSearch.focus_set()

    def handleNewQuoteClick(self):
        self.objApp.showView("quoteForm")

    def handleViewQuoteClick(self):
        strQuoteId = self.tblQuotes.getSelectedId()
        if not strQuoteId:
            showInfoDialog(self, "Select a quote", "Click a quote in the list first, then choose View Quote.")
            return
        self.openQuote(strQuoteId)

    def openQuote(self, strQuoteId):
        self.objApp.showView("quoteDetail", strQuoteId=strQuoteId)

    def destroy(self):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
            self.strPendingSearchId = None
        super().destroy()
