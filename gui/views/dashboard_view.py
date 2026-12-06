"""
dashboard_view.py — The Operational Dashboard (the app's launch screen).

Shows six live counts read straight from SQLite:
    Total Customers (Active, with "(X inactive)")   Outstanding Quotes (Pending)
    Accepted Orders (Accepted + Scheduled)           Orders in Production (In-Progress)
    Completed Orders Awaiting Shipment (Ready To Ship)   Shipped Orders (Shipped)

How the numbers stay current:
  1. Every time the dashboard is opened, AppWindow.showView() builds it fresh,
     so any customer, quote, order, or shipping change made on another screen
     is already counted.
  2. While the dashboard stays open, it re-reads the counts every 30 seconds
     (e.g. if the database was changed from another window), and the Refresh
     button re-reads them immediately. "Updated <time>" shows when.

Each card is a shortcut: click it to open the matching filtered list.
Quick-action buttons and a "Recent order activity" table round out the screen.
"""

from datetime import datetime

import customtkinter as ctk

from gui import brand_assets, theme
from gui.widgets import DataTable, createButton, showErrorDialog
from logic import order_service, status_rules
from logic.errors import CrmError
from validation import validators


class DashboardView(ctk.CTkFrame):

    intAutoRefreshMs = 30000      # re-read the counts every 30 seconds while visible

    # (metric key, title, accent color, view to open, filter for that view)
    tplCardSpecs = (
        ("intActiveCustomers", "Total Customers", "#2563EB", "customers", None),
        ("intPendingQuotes", "Outstanding Quotes", "#D97706", "quotes", "Pending"),
        ("intAcceptedTotal", "Accepted Orders", "#4F46E5", "orders", status_rules.strAcceptedGroupFilter),
        ("intInProgressOrders", "Orders in Production", "#0891B2", "orders", "In-Progress"),
        ("intReadyToShipOrders", "Completed Orders Awaiting Shipment", "#9333EA", "shipping", "Ready To Ship"),
        ("intShippedOrders", "Shipped Orders", "#0D9488", "shipping", "Shipped"),
    )

    def __init__(self, objMaster, objApp):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strRefreshAfterId = None
        self.dctValueLabels = {}
        self.dctNoteLabels = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self.buildHeader()
        self.buildCards()
        self.buildQuickActions()
        self.buildRecentActivity()
        self.refreshData(blnShowErrors=False)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(1, weight=1)
        self.imgHeaderLogo = brand_assets.loadLogoImage(48)
        if self.imgHeaderLogo is not None:
            ctk.CTkLabel(frmHeader, text="", image=self.imgHeaderLogo).grid(row=0, column=0, rowspan=2, padx=(0, 14))
        ctk.CTkLabel(frmHeader, text="Operational Dashboard", font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=1, sticky="w")
        self.lblUpdated = ctk.CTkLabel(frmHeader, text="", font=theme.tplFontSmall,
                                       text_color=theme.strColorTextFaint)
        self.lblUpdated.grid(row=1, column=1, sticky="w")
        self.btnRefresh = createButton(frmHeader, "Refresh", lambda: self.refreshData(blnShowErrors=True),
                                       strStyle="secondary", intWidth=110)
        self.btnRefresh.grid(row=0, column=2, rowspan=2, sticky="e")

    def buildCards(self):
        frmCards = ctk.CTkFrame(self, fg_color="transparent")
        frmCards.grid(row=1, column=0, sticky="ew", padx=theme.intPadOuter - 6)
        frmCards.grid_columnconfigure((0, 1, 2), weight=1, uniform="dashCards")

        for intIndex, (strKey, strTitle, strAccent, strView, strFilter) in enumerate(self.tplCardSpecs):
            intRow, intColumn = divmod(intIndex, 3)
            # height=1: let the card shrink to its contents (CustomTkinter frames
            # otherwise ask for a default 200 px height).
            frmCard = ctk.CTkFrame(frmCards, fg_color=theme.strColorPanel, corner_radius=theme.intCornerRadius,
                                   border_width=1, border_color=theme.strColorBorder, cursor="hand2", height=1)
            frmCard.grid(row=intRow, column=intColumn, sticky="nsew", padx=6, pady=6)
            frmCard.grid_columnconfigure(1, weight=1)

            # A colored strip on the left makes each card easy to tell apart.
            ctk.CTkFrame(frmCard, width=6, height=1, fg_color=strAccent, corner_radius=3).grid(
                row=0, column=0, rowspan=3, sticky="ns", padx=(10, 12), pady=12)
            lblTitle = ctk.CTkLabel(frmCard, text=strTitle.upper(), font=theme.tplFontSmallBold,
                                    text_color=theme.strColorTextMuted, anchor="w")
            lblTitle.grid(row=0, column=1, sticky="w", pady=(12, 0))
            lblValue = ctk.CTkLabel(frmCard, text="–", font=theme.tplFontMetric,
                                    text_color=theme.strColorHighlight, anchor="w")
            lblValue.grid(row=1, column=1, sticky="w")
            lblNote = ctk.CTkLabel(frmCard, text="", font=theme.tplFontSmall,
                                   text_color=theme.strColorTextFaint, anchor="w")
            lblNote.grid(row=2, column=1, sticky="w", pady=(0, 12))
            self.dctValueLabels[strKey] = lblValue
            self.dctNoteLabels[strKey] = lblNote

            # Clicking anywhere on the card opens the matching list.
            objOpenHandler = self.makeCardHandler(strView, strFilter)
            for objWidget in (frmCard, lblTitle, lblValue, lblNote):
                objWidget.bind("<Button-1>", objOpenHandler)
                objWidget.bind("<Enter>", lambda objEvent, frmHover=frmCard: frmHover.configure(border_color=theme.strColorAccent))
                objWidget.bind("<Leave>", lambda objEvent, frmHover=frmCard: frmHover.configure(border_color=theme.strColorBorder))

    def makeCardHandler(self, strView, strFilter):
        """Return a click handler that opens strView (with strFilter, if any)."""
        def handleCardClick(objEvent=None):
            if strFilter:
                self.objApp.showView(strView, strStatusFilter=strFilter)
            else:
                self.objApp.showView(strView)
        return handleCardClick

    def buildQuickActions(self):
        frmActions = ctk.CTkFrame(self, fg_color="transparent")
        frmActions.grid(row=2, column=0, sticky="ew", padx=theme.intPadOuter, pady=(theme.intPadInner, 6))
        ctk.CTkLabel(frmActions, text="Quick actions:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=0, padx=(0, 12))
        self.btnAddCustomer = createButton(frmActions, "+ Add Customer",
                                           lambda: self.objApp.showView("customerForm"), intWidth=150)
        self.btnAddCustomer.grid(row=0, column=1, padx=(0, 10))
        self.btnNewQuote = createButton(frmActions, "+ New Quote",
                                        lambda: self.objApp.showView("quoteForm"), intWidth=140)
        self.btnNewQuote.grid(row=0, column=2, padx=(0, 10))
        self.btnOpenOrders = createButton(frmActions, "Open Orders",
                                          lambda: self.objApp.showView("orders"), strStyle="secondary", intWidth=140)
        self.btnOpenOrders.grid(row=0, column=3, padx=(0, 10))
        self.btnShippingQueue = createButton(frmActions, "Shipping Queue",
                                             lambda: self.objApp.showView("shipping", strStatusFilter="Ready To Ship"),
                                             strStyle="secondary", intWidth=150)
        self.btnShippingQueue.grid(row=0, column=4)

    def buildRecentActivity(self):
        frmActivity = ctk.CTkFrame(self, fg_color="transparent")
        frmActivity.grid(row=3, column=0, sticky="nsew", padx=theme.intPadOuter, pady=(6, theme.intPadOuter))
        frmActivity.grid_columnconfigure(0, weight=1)
        frmActivity.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(frmActivity, text="Recent order activity  (double-click to open)", font=theme.tplFontSection,
                     text_color=theme.strColorText, anchor="w").grid(row=0, column=0, sticky="w", pady=(0, 4))
        lstColumns = [
            ("when_display", "When", 150, "w"),
            ("order_number", "Order #", 110, "w"),
            ("customer_display", "Customer", 230, "w"),
            ("project_name", "Project", 200, "w"),
            ("change_display", "Change", 230, "w"),
            ("employee_name", "Employee", 140, "w"),
        ]
        self.tblActivity = DataTable(frmActivity, lstColumns, objOnOpen=self.openActivityOrder, intVisibleRows=5,
                                     strEmptyMessage="No order activity yet. Accept a quote to create the first order.")
        self.tblActivity.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    def refreshData(self, blnShowErrors=True):
        """Re-read every number and the activity list from the database."""
        if self.strRefreshAfterId:
            self.after_cancel(self.strRefreshAfterId)
            self.strRefreshAfterId = None
        try:
            dctMetrics = order_service.getDashboardMetrics()
            lstActivity = order_service.getRecentActivity(8)
        except CrmError as objError:
            self.lblUpdated.configure(text="Could not load the latest numbers.")
            if blnShowErrors:
                showErrorDialog(self, "Could not refresh dashboard", objError.strMessage)
        else:
            self.showMetrics(dctMetrics)
            self.showActivity(lstActivity)
            self.lblUpdated.configure(text="{}  ·  Updated {}  ·  Click a card to open that list".format(
                datetime.now().strftime("%A, %B %d, %Y"), datetime.now().strftime("%I:%M:%S %p")))
        # Schedule the next automatic refresh.
        self.strRefreshAfterId = self.after(self.intAutoRefreshMs, lambda: self.refreshData(blnShowErrors=False))

    def showMetrics(self, dctMetrics):
        for strKey, lblValue in self.dctValueLabels.items():
            lblValue.configure(text="{:,}".format(dctMetrics[strKey]))

        intInactive = dctMetrics["intInactiveCustomers"]
        self.dctNoteLabels["intActiveCustomers"].configure(text="Active  ·  ({:,} inactive)".format(intInactive))
        self.dctNoteLabels["intPendingQuotes"].configure(text="Pending a decision")
        self.dctNoteLabels["intAcceptedTotal"].configure(text="{} Accepted  ·  {} Scheduled".format(
            dctMetrics["intAcceptedOrders"], dctMetrics["intScheduledOrders"]))
        self.dctNoteLabels["intInProgressOrders"].configure(text="In-Progress")
        intMissing = dctMetrics["intReadyMissingShipping"]
        self.dctNoteLabels["intReadyToShipOrders"].configure(
            text="Ready To Ship  ·  {} need shipping details".format(intMissing) if intMissing else "Ready To Ship",
            text_color="#FDE68A" if intMissing else theme.strColorTextFaint)
        self.dctNoteLabels["intShippedOrders"].configure(text="In transit (not yet Delivered)")

    def showActivity(self, lstActivity):
        for dctRow in lstActivity:
            dctRow["when_display"] = validators.formatTimestampForDisplay(dctRow["changed_at"])
            dctRow["customer_display"] = order_service.formatOrderCustomer(dctRow)
            dctRow["change_display"] = ("{} → {}".format(dctRow["previous_status"], dctRow["new_status"])
                                        if dctRow["previous_status"] else "New order (" + dctRow["new_status"] + ")")
        self.tblActivity.loadRows(lstActivity, "history_id")
        self.dctActivityOrders = {str(dctRow["history_id"]): dctRow["order_id"] for dctRow in lstActivity}

    def openActivityOrder(self, strHistoryId):
        strOrderId = self.dctActivityOrders.get(str(strHistoryId))
        if strOrderId:
            self.objApp.showView("orderDetail", strOrderId=strOrderId)

    def destroy(self):
        # Stop the automatic refresh when the dashboard closes.
        if self.strRefreshAfterId:
            self.after_cancel(self.strRefreshAfterId)
            self.strRefreshAfterId = None
        super().destroy()
