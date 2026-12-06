"""
shipping_list_view.py — The Shipping screen.

Lists every order that is Ready To Ship, Shipped, or Delivered, with its
shipping details. Ready To Ship orders appear first, and the "Shipping Info"
column shows whether their details still need to be entered.

Employees can search (order #, project, customer, company, or tracking
number), filter by stage, open the order, or open its shipping details.
"""

import customtkinter as ctk

from gui import theme
from gui.widgets import DataTable, createButton, showErrorDialog, showInfoDialog
from logic import order_service, shipping_service
from logic.errors import CrmError
from validation import validators

strAllStages = "All Shipping Stages"
tplStageFilters = (strAllStages, "Ready To Ship", "Shipped", "Delivered")


class ShippingListView(ctk.CTkFrame):

    intSearchDelayMs = 300

    def __init__(self, objMaster, objApp, strSearchText="", strStatusFilter=strAllStages):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strPendingSearchId = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.buildHeader()
        self.buildToolbar(strSearchText, strStatusFilter)
        self.buildTable()
        self.loadShipments()
        self.entSearch.focus_set()

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        ctk.CTkLabel(frmHeader, text="Shipping", font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(frmHeader, text="Orders that are ready to ship, shipped, or delivered. "
                                     "Ready To Ship orders are listed first.",
                     font=theme.tplFontBody, text_color=theme.strColorTextMuted).grid(row=1, column=0, sticky="w")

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
            placeholder_text="Order #, customer, project, or tracking number...")
        self.entSearch.grid(row=0, column=1, sticky="ew", pady=12)
        if strSearchText:
            self.entSearch.insert(0, strSearchText)
        self.entSearch.bind("<KeyRelease>", self.handleSearchTyping)
        self.entSearch.bind("<Return>", lambda objEvent: self.loadShipments())

        ctk.CTkLabel(frmToolbar, text="Stage:", font=theme.tplFontBodyBold,
                     text_color=theme.strColorTextMuted).grid(row=0, column=2, padx=(16, 8))
        self.cmbStatusFilter = ctk.CTkOptionMenu(
            frmToolbar, values=list(tplStageFilters), width=190, height=theme.intInputHeight,
            font=theme.tplFontBody, fg_color=theme.strColorInput, button_color=theme.strColorAccent,
            button_hover_color=theme.strColorAccentHover, dropdown_font=theme.tplFontBody,
            dynamic_resizing=False, command=lambda strValue: self.loadShipments())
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
            ("order_number", "Order #", 110, "w"),
            ("customer_display", "Customer", 200, "w"),
            ("project_name", "Project", 160, "w"),
            ("order_status", "Stage", 110, "w"),
            ("info_display", "Shipping Info", 110, "w"),
            ("ship_date_display", "Ship Date", 100, "w"),
            ("carrier_display", "Carrier", 130, "w"),
            ("tracking_number", "Tracking #", 160, "w"),
            ("cost_display", "Cost", 80, "e"),
        ]
        self.tblShipping = DataTable(
            self, lstColumns, objOnOpen=self.openOrder, intVisibleRows=14,
            strEmptyMessage="No orders are ready to ship, shipped, or delivered yet.")
        self.tblShipping.grid(row=2, column=0, sticky="nsew", padx=theme.intPadOuter)

        frmFooter = ctk.CTkFrame(self, fg_color="transparent")
        frmFooter.grid(row=3, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)
        frmFooter.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmFooter, text="Tip: double-click a row to open the order.", font=theme.tplFontSmall,
                     text_color=theme.strColorTextFaint).grid(row=0, column=0, sticky="w")
        self.btnShippingDetails = createButton(frmFooter, "Shipping Details", self.handleShippingDetailsClick,
                                               strStyle="secondary", intWidth=160)
        self.btnShippingDetails.grid(row=0, column=1, padx=(0, 10))
        self.btnViewOrder = createButton(frmFooter, "View Order", self.handleViewOrderClick)
        self.btnViewOrder.grid(row=0, column=2)

    def loadShipments(self):
        self.strPendingSearchId = None
        strFilter = self.cmbStatusFilter.get()
        try:
            lstRows = shipping_service.searchShippingOrders(self.entSearch.get(),
                                                           "" if strFilter == strAllStages else strFilter)
        except CrmError as objError:
            showErrorDialog(self, "Could not load shipping", objError.strMessage)
            return
        for dctRow in lstRows:
            dctRow["customer_display"] = order_service.formatOrderCustomer(dctRow)
            blnHasShipment = dctRow["shipment_id"] is not None
            dctRow["info_display"] = "Saved" if blnHasShipment else "NEEDED"
            dctRow["ship_date_display"] = validators.formatIsoDateForDisplay(dctRow["shipping_date"])
            dctRow["carrier_display"] = shipping_service.formatCarrier(dctRow)
            dctRow["cost_display"] = validators.formatCentsAsCurrency(dctRow["shipping_cost_cents"])
        self.tblShipping.loadRows(lstRows, "order_id",
                                  objIsMuted=lambda dctRow: dctRow["order_status"] == "Delivered")
        intCount = len(lstRows)
        self.lblResultCount.configure(text="{} order{}".format(intCount, "" if intCount == 1 else "s"))

    def handleSearchTyping(self, objEvent=None):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
        self.strPendingSearchId = self.after(self.intSearchDelayMs, self.loadShipments)

    def handleClearClick(self):
        self.entSearch.delete(0, "end")
        self.cmbStatusFilter.set(strAllStages)
        self.loadShipments()
        self.entSearch.focus_set()

    def getSelectedOrderId(self):
        strOrderId = self.tblShipping.getSelectedId()
        if not strOrderId:
            showInfoDialog(self, "Select an order", "Click an order in the list first.")
        return strOrderId

    def handleViewOrderClick(self):
        strOrderId = self.getSelectedOrderId()
        if strOrderId:
            self.openOrder(strOrderId)

    def handleShippingDetailsClick(self):
        strOrderId = self.getSelectedOrderId()
        if strOrderId:
            self.objApp.showView("shippingForm", strOrderId=strOrderId)

    def openOrder(self, strOrderId):
        self.objApp.showView("orderDetail", strOrderId=strOrderId)

    def destroy(self):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
            self.strPendingSearchId = None
        super().destroy()
