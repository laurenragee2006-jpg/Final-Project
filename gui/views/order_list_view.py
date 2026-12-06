"""
order_list_view.py — The Orders screen: search, filter by status, open orders.

Orders are created automatically when a quote is accepted, so there is no
"New Order" button here. Employees can:
  * Search by order number, project name, customer name, or company.
  * Filter by any order status.
  * Double-click an order (or select it and click "View Order") to open it.
"""

import customtkinter as ctk

import config
from gui import theme
from gui.widgets import DataTable, createButton, showErrorDialog, showInfoDialog
from logic import order_service, status_rules
from logic.errors import CrmError
from validation import validators

strAllStatuses = "All Statuses"


class OrderListView(ctk.CTkFrame):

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
        self.loadOrders()
        self.entSearch.focus_set()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmHeader, text="Orders", font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(frmHeader, text="Track accepted work from scheduling through delivery. "
                                     "Orders are created by accepting a quote.",
                     font=theme.tplFontBody, text_color=theme.strColorTextMuted).grid(
            row=1, column=0, sticky="w")

    def buildToolbar(self, strSearchText, strStatusFilter):
        frmToolbar = ctk.CTkFrame(self, fg_color=theme.strColorPanel, corner_radius=theme.intCornerRadius)
        frmToolbar.grid(row=1, column=0, sticky="ew", padx=theme.intPadOuter, pady=(0, theme.intPadInner))
        frmToolbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(frmToolbar, text="Search:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=0, padx=(14, 8), pady=12)
        self.entSearch = ctk.CTkEntry(
            frmToolbar, height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, border_color=theme.strColorBorder,
            text_color=theme.strColorText, placeholder_text_color=theme.strColorTextFaint,
            placeholder_text="Order #, project, customer, or company...")
        self.entSearch.grid(row=0, column=1, sticky="ew", pady=12)
        if strSearchText:
            self.entSearch.insert(0, strSearchText)
        self.entSearch.bind("<KeyRelease>", self.handleSearchTyping)
        self.entSearch.bind("<Return>", lambda objEvent: self.loadOrders())

        ctk.CTkLabel(frmToolbar, text="Status:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=2, padx=(16, 8))
        self.cmbStatusFilter = ctk.CTkOptionMenu(
            frmToolbar, values=[strAllStatuses, status_rules.strAcceptedGroupFilter] + list(config.tplOrderStatuses),
            width=185,
            height=theme.intInputHeight, font=theme.tplFontBody, fg_color=theme.strColorInput,
            button_color=theme.strColorAccent, button_hover_color=theme.strColorAccentHover,
            dropdown_font=theme.tplFontBody, dynamic_resizing=False,
            command=lambda strValue: self.loadOrders())
        self.cmbStatusFilter.set(strStatusFilter)
        self.cmbStatusFilter.grid(row=0, column=3, pady=12)

        self.btnClearSearch = createButton(frmToolbar, "Clear", self.handleClearClick,
                                           strStyle="secondary", intWidth=80)
        self.btnClearSearch.grid(row=0, column=4, padx=12, pady=12)
        self.lblResultCount = ctk.CTkLabel(frmToolbar, text="", font=theme.tplFontSmall,
                                           text_color=theme.strColorTextFaint, width=90, anchor="e")
        self.lblResultCount.grid(row=0, column=5, padx=(0, 14), pady=12)

    def buildTable(self):
        lstColumns = [
            ("order_number", "Order #", 115, "w"),
            ("customer_display", "Customer", 220, "w"),
            ("project_name", "Project", 190, "w"),
            ("service_type", "Service", 190, "w"),
            ("amount_display", "Amount", 105, "e"),
            ("due_display", "Est. Completion", 120, "w"),
            ("order_status", "Status", 115, "w"),
        ]
        self.tblOrders = DataTable(
            self, lstColumns, objOnOpen=self.openOrder, intVisibleRows=14,
            strEmptyMessage="No orders match. Orders appear here when a quote is accepted.")
        self.tblOrders.grid(row=2, column=0, sticky="nsew", padx=theme.intPadOuter)

        frmFooter = ctk.CTkFrame(self, fg_color="transparent")
        frmFooter.grid(row=3, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)
        frmFooter.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmFooter, text="Tip: double-click an order to update its status or view its history.",
                     font=theme.tplFontSmall, text_color=theme.strColorTextFaint).grid(row=0, column=0, sticky="w")
        self.btnViewOrder = createButton(frmFooter, "View Order", self.handleViewOrderClick)
        self.btnViewOrder.grid(row=0, column=1, sticky="e")

    # ------------------------------------------------------------------
    # Data loading and events
    # ------------------------------------------------------------------

    def getStatusFilter(self):
        strValue = self.cmbStatusFilter.get()
        return "" if strValue == strAllStatuses else strValue

    def loadOrders(self):
        self.strPendingSearchId = None
        try:
            lstOrders = order_service.searchOrders(self.entSearch.get(), self.getStatusFilter())
        except CrmError as objError:
            showErrorDialog(self, "Could not load orders", objError.strMessage)
            return
        for dctOrder in lstOrders:
            dctOrder["customer_display"] = order_service.formatOrderCustomer(dctOrder)
            dctOrder["amount_display"] = validators.formatCentsAsCurrency(dctOrder["order_amount_cents"])
            dctOrder["due_display"] = validators.formatIsoDateForDisplay(dctOrder["estimated_completion_date"])
        # Cancelled orders are shown faded so active work stands out.
        self.tblOrders.loadRows(lstOrders, "order_id",
                                objIsMuted=lambda dctRow: dctRow["order_status"] == "Cancelled")
        intCount = len(lstOrders)
        self.lblResultCount.configure(text="{} order{}".format(intCount, "" if intCount == 1 else "s"))

    def handleSearchTyping(self, objEvent=None):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
        self.strPendingSearchId = self.after(self.intSearchDelayMs, self.loadOrders)

    def handleClearClick(self):
        self.entSearch.delete(0, "end")
        self.cmbStatusFilter.set(strAllStatuses)
        self.loadOrders()
        self.entSearch.focus_set()

    def handleViewOrderClick(self):
        strOrderId = self.tblOrders.getSelectedId()
        if not strOrderId:
            showInfoDialog(self, "Select an order", "Click an order in the list first, then choose View Order.")
            return
        self.openOrder(strOrderId)

    def openOrder(self, strOrderId):
        self.objApp.showView("orderDetail", strOrderId=strOrderId)

    def destroy(self):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
            self.strPendingSearchId = None
        super().destroy()
