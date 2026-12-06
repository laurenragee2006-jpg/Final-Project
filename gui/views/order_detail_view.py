"""
order_detail_view.py — One order: details, progress, shipping, history, and
the controls to move it to its next status.

    showView("orderDetail", strOrderId="...")

Layout:
  * Header: Back, order number, status badge, Open Customer, View Quote.
  * Progress strip: Accepted → Scheduled → ... → Delivered (current step lit).
  * Scrollable body: read-only project details (copied from the quote),
    the shipping summary, and the full status history table.
  * Status bar at the bottom (hidden once Delivered or Cancelled):
      Your Name + Notes / Cancellation Reason
      [Cancel Order]  [Mark as <next status>]
    Only the ONE valid next step is offered (from logic/status_rules.py), so
    employees cannot skip steps or go backward. Every change asks for
    confirmation and is recorded in the status history.
"""

import customtkinter as ctk

from gui import theme
from gui.widgets import (DataTable, LabeledEntry, StatusBadge, confirmAction, createButton,
                         showErrorDialog)
from logic import order_service, shipping_service, status_rules
from logic.errors import CrmError, ValidationError
from validation import validators


class OrderDetailView(ctk.CTkFrame):

    def __init__(self, objMaster, objApp, strOrderId):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strOrderId = strOrderId
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.dctOrder = order_service.getOrder(strOrderId)
        self.lstHistory = order_service.getStatusHistory(strOrderId)
        self.dctShipment = shipping_service.getShipment(strOrderId)
        self.strStatus = self.dctOrder["order_status"]
        self.strNextStatus = status_rules.getNextForwardStatus(self.strStatus)

        self.buildHeader()
        self.buildProgressStrip()
        self.buildBody()
        self.buildStatusBar()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadSmall))
        frmHeader.grid_columnconfigure(2, weight=1)
        createButton(frmHeader, "← Back", self.handleBackClick, strStyle="secondary",
                     intWidth=90).grid(row=0, column=0, padx=(0, 16))
        ctk.CTkLabel(frmHeader, text="Order " + self.dctOrder["order_number"], font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=1, sticky="w")
        StatusBadge(frmHeader, self.strStatus).grid(row=0, column=2, sticky="w", padx=12)
        createButton(frmHeader, "Open Customer", self.handleOpenCustomerClick, strStyle="secondary",
                     intWidth=140).grid(row=0, column=3, padx=(0, 10))
        createButton(frmHeader, "View Quote", self.handleOpenQuoteClick, strStyle="secondary",
                     intWidth=120).grid(row=0, column=4)

    def buildProgressStrip(self):
        """Show where the order is in its lifecycle: done steps blue, current bright, later dim."""
        frmStrip = ctk.CTkFrame(self, fg_color="transparent")
        frmStrip.grid(row=1, column=0, sticky="ew", padx=theme.intPadOuter, pady=(0, theme.intPadInner))

        # For a Cancelled order, light up the steps it reached before cancelling.
        strReached = self.strStatus
        if self.strStatus == "Cancelled":
            strReached = self.lstHistory[-1]["previous_status"] if self.lstHistory else "Accepted"
        intReached = status_rules.tplLifecycleStatuses.index(strReached) \
            if strReached in status_rules.tplLifecycleStatuses else 0

        intColumn = 0
        for intIndex, strStep in enumerate(status_rules.tplLifecycleStatuses):
            if intIndex < intReached:
                strBg, strFg = theme.strColorAccentHover, theme.strColorText
            elif intIndex == intReached and self.strStatus != "Cancelled":
                strBg, strFg = theme.strColorAccent, theme.strColorText
            elif intIndex == intReached:
                strBg, strFg = theme.strColorAccentHover, theme.strColorText
            else:
                strBg, strFg = theme.strColorPanel, theme.strColorTextFaint
            ctk.CTkLabel(frmStrip, text=("✓ " if intIndex < intReached else "") + strStep,
                         font=theme.tplFontSmallBold, fg_color=strBg, text_color=strFg,
                         corner_radius=12, height=28, padx=12).grid(row=0, column=intColumn)
            intColumn += 1
            if intIndex < len(status_rules.tplLifecycleStatuses) - 1:
                ctk.CTkLabel(frmStrip, text="→", font=theme.tplFontBodyBold,
                             text_color=theme.strColorTextFaint).grid(row=0, column=intColumn, padx=6)
                intColumn += 1
        if self.strStatus == "Cancelled":
            strBg, strFg = theme.dctBadgeColors["Cancelled"]
            ctk.CTkLabel(frmStrip, text="✕ Cancelled at " + strReached, font=theme.tplFontSmallBold,
                         fg_color=strBg, text_color=strFg, corner_radius=12, height=28,
                         padx=12).grid(row=0, column=intColumn, padx=(14, 0))

    def buildBody(self):
        frmBody = ctk.CTkScrollableFrame(self, fg_color=theme.strColorPanel, corner_radius=theme.intCornerRadius)
        frmBody.grid(row=2, column=0, sticky="nsew", padx=theme.intPadOuter)
        frmBody.grid_columnconfigure((0, 1, 2), weight=1, uniform="orderDetail")
        dctOrder = self.dctOrder

        lstItems = [
            ("Customer", order_service.formatOrderCustomer(dctOrder)),
            ("Project Name", dctOrder["project_name"]),
            ("Service Type", dctOrder["service_type"]),
            ("Order Amount", validators.formatCentsAsCurrency(dctOrder["order_amount_cents"])),
            ("Est. Completion", validators.formatIsoDateForDisplay(dctOrder["estimated_completion_date"])),
            ("From Quote", dctOrder["quote_number"]),
            ("Accepted On", validators.formatTimestampForDisplay(dctOrder["date_created"])),
            ("Last Status Change", validators.formatTimestampForDisplay(dctOrder["last_status_change"])),
            ("Customer Status", dctOrder["customer_status"]),
        ]
        for intIndex, (strLabel, strValue) in enumerate(lstItems):
            intRow, intColumn = divmod(intIndex, 3)
            frmItem = ctk.CTkFrame(frmBody, fg_color="transparent")
            frmItem.grid(row=intRow, column=intColumn, sticky="nw", padx=20, pady=(12, 2))
            ctk.CTkLabel(frmItem, text=strLabel.upper(), font=theme.tplFontSmallBold,
                         text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
            ctk.CTkLabel(frmItem, text=strValue, font=theme.tplFontBody, text_color=theme.strColorText,
                         anchor="w", justify="left", wraplength=320).pack(anchor="w")

        frmDescription = ctk.CTkFrame(frmBody, fg_color="transparent")
        frmDescription.grid(row=3, column=0, columnspan=3, sticky="ew", padx=20, pady=(12, 4))
        ctk.CTkLabel(frmDescription, text="PROJECT DESCRIPTION (copied from the quote; read-only)",
                     font=theme.tplFontSmallBold, text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
        ctk.CTkLabel(frmDescription, text=dctOrder["project_description"], font=theme.tplFontBody,
                     text_color=theme.strColorText, anchor="w", justify="left", wraplength=980).pack(anchor="w")

        self.buildShippingCard(frmBody, 4)
        self.buildHistoryTable(frmBody, 5)

    def buildShippingCard(self, frmParent, intRow):
        frmCard = ctk.CTkFrame(frmParent, fg_color=theme.strColorBackground, corner_radius=theme.intCornerRadius)
        frmCard.grid(row=intRow, column=0, columnspan=3, sticky="ew", padx=16, pady=(14, 6))
        frmCard.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmCard, text="Shipping", font=theme.tplFontSection,
                     text_color=theme.strColorText).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2))

        dctShipment = self.dctShipment
        if dctShipment:
            strSummary = "{}  ·  {}  ·  Tracking: {}  ·  Cost: {}\nShip to: {}, {}, {} {}".format(
                validators.formatIsoDateForDisplay(dctShipment["shipping_date"]),
                shipping_service.formatCarrier(dctShipment), dctShipment["tracking_number"],
                validators.formatCentsAsCurrency(dctShipment["shipping_cost_cents"]),
                dctShipment["ship_street"], dctShipment["ship_city"], dctShipment["ship_state"],
                dctShipment["ship_zip"])
            strColor = theme.strColorText
        elif self.strStatus == "Ready To Ship":
            strSummary = "No shipping details saved yet. They are required before marking this order Shipped."
            strColor = "#FDE68A"
        else:
            strSummary = "Shipping details can be entered once the order reaches Ready To Ship."
            strColor = theme.strColorTextFaint
        ctk.CTkLabel(frmCard, text=strSummary, font=theme.tplFontBody, text_color=strColor,
                     anchor="w", justify="left", wraplength=760).grid(row=1, column=0, sticky="w",
                                                                      padx=14, pady=(0, 12))

        # Button: enter/edit while Ready To Ship; view afterwards.
        if shipping_service.canEditShipping(self.dctOrder):
            strText = "Edit Shipping Details" if dctShipment else "Enter Shipping Details"
            self.btnShipping = createButton(frmCard, strText, self.handleShippingClick, intWidth=200)
        elif dctShipment:
            self.btnShipping = createButton(frmCard, "View Shipping Details", self.handleShippingClick,
                                            strStyle="secondary", intWidth=200)
        else:
            self.btnShipping = None
        if self.btnShipping is not None:
            self.btnShipping.grid(row=0, column=1, rowspan=2, padx=14, pady=10)

    def buildHistoryTable(self, frmParent, intRow):
        ctk.CTkLabel(frmParent, text="Status History (oldest first)", font=theme.tplFontSection,
                     text_color=theme.strColorText, anchor="w").grid(
            row=intRow, column=0, columnspan=3, sticky="w", padx=20, pady=(14, 4))
        lstColumns = [
            ("changed_display", "Date / Time", 160, "w"),
            ("previous_display", "Previous Status", 130, "w"),
            ("new_status", "New Status", 130, "w"),
            ("employee_name", "Employee", 160, "w"),
            ("change_reason", "Notes / Reason", 360, "w"),
        ]
        for dctRow in self.lstHistory:
            dctRow["changed_display"] = validators.formatTimestampForDisplay(dctRow["changed_at"])
            dctRow["previous_display"] = dctRow["previous_status"] or "(new order)"
        self.tblHistory = DataTable(frmParent, lstColumns, intVisibleRows=max(3, min(len(self.lstHistory), 7)),
                                    strEmptyMessage="No history recorded.")
        self.tblHistory.grid(row=intRow + 1, column=0, columnspan=3, sticky="ew", padx=16, pady=(0, 14))
        self.tblHistory.loadRows(self.lstHistory, "history_id")

    def buildStatusBar(self):
        frmBar = ctk.CTkFrame(self, fg_color=theme.strColorSidebar, corner_radius=theme.intCornerRadius)
        frmBar.grid(row=3, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)

        if status_rules.isFinalStatus(self.strStatus):
            strText = ("Delivered — this order is complete. Its details and history are kept for reference."
                       if self.strStatus == "Delivered" else
                       "Cancelled — this is final. The reason is recorded in the status history.")
            ctk.CTkLabel(frmBar, text=strText, font=theme.tplFontBodyBold,
                         text_color="#BBF7D0" if self.strStatus == "Delivered" else "#FECACA",
                         anchor="w").grid(row=0, column=0, padx=16, pady=14, sticky="w")
            return

        frmBar.grid_columnconfigure(1, weight=1)
        self.objEmployeeName = LabeledEntry(frmBar, "Your Name", blnRequired=True)
        self.objEmployeeName.grid(row=0, column=0, padx=(16, 8), pady=10, sticky="w")
        self.objEmployeeName.entInput.configure(width=200)
        if getattr(self.objApp, "strLastEmployeeName", ""):
            self.objEmployeeName.setValue(self.objApp.strLastEmployeeName)

        strNotesLabel = ("Notes / Cancellation Reason" if status_rules.canCancel(self.strStatus) else "Notes")
        self.objNotes = LabeledEntry(frmBar, strNotesLabel,
                                     strHint="required to cancel" if status_rules.canCancel(self.strStatus) else "optional")
        self.objNotes.grid(row=0, column=1, padx=8, pady=10, sticky="ew")

        intColumn = 2
        if status_rules.canCancel(self.strStatus):
            self.btnCancelOrder = createButton(frmBar, "Cancel Order", self.handleCancelOrderClick,
                                               strStyle="danger", intWidth=130)
            self.btnCancelOrder.grid(row=0, column=intColumn, padx=(8, 8), pady=10)
            intColumn += 1
        self.btnNextStatus = createButton(frmBar, "Mark as " + self.strNextStatus,
                                          self.handleNextStatusClick, intWidth=190)
        self.btnNextStatus.grid(row=0, column=intColumn, padx=(0, 16), pady=10)

        if self.strNextStatus == "Shipped" and not self.dctShipment:
            ctk.CTkLabel(frmBar, text="Save the shipping details (above) before marking this order Shipped.",
                         font=theme.tplFontSmall, text_color="#FDE68A", anchor="w").grid(
                row=1, column=0, columnspan=4, padx=16, pady=(0, 8), sticky="w")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleBackClick(self):
        self.objApp.goBack(strFallbackView="orders")

    def handleOpenCustomerClick(self):
        self.objApp.showView("customerDetail", strCustomerId=self.dctOrder["customer_id"])

    def handleOpenQuoteClick(self):
        self.objApp.showView("quoteDetail", strQuoteId=self.dctOrder["quote_id"])

    def handleShippingClick(self):
        self.objApp.showView("shippingForm", strOrderId=self.strOrderId)

    def readEmployeeName(self):
        """Return the typed name, or show an error and return None."""
        self.objEmployeeName.clearError()
        strEmployee = self.objEmployeeName.getValue().strip()
        if not strEmployee:
            self.objEmployeeName.setError("Enter your name.")
            showErrorDialog(self, "Name required",
                            "Please enter your name. It is recorded in the order's status history.")
            return None
        return strEmployee

    def handleNextStatusClick(self):
        strEmployee = self.readEmployeeName()
        if strEmployee is None:
            return

        # Friendly shortcut: shipping details are missing -> offer to open the form.
        if self.strNextStatus == "Shipped":
            try:
                lstMissing = shipping_service.getMissingShippingInfo(self.strOrderId)
            except CrmError as objError:
                showErrorDialog(self, "Could not check shipping", objError.strMessage)
                return
            if lstMissing:
                if confirmAction(self, "Shipping details needed",
                                 "This order cannot be marked Shipped until its shipping details are "
                                 "saved.\n\nMissing: {}\n\nOpen the shipping form now?".format(
                                     ", ".join(lstMissing)), blnIsWarning=True):
                    self.handleShippingClick()
                return

        strMessage = "Change order {} from {} to {}?".format(
            self.dctOrder["order_number"], self.strStatus, self.strNextStatus)
        if self.strNextStatus == "Shipped":
            strMessage += "\n\nThe shipping details will be locked and can no longer be edited."
        strMessage += "\n\nOrders only move forward, so this cannot be undone."
        if not confirmAction(self, "Update order status?", strMessage):
            return
        self.saveStatusChange(self.strNextStatus, strEmployee, self.objNotes.getValue())

    def handleCancelOrderClick(self):
        strEmployee = self.readEmployeeName()
        if strEmployee is None:
            return
        self.objNotes.clearError()
        strReason = self.objNotes.getValue().strip()
        if not strReason:
            self.objNotes.setError("Enter the reason for cancelling.")
            showErrorDialog(self, "Reason required",
                            "Please type the cancellation reason in the Notes box. "
                            "It is recorded in the order's history.")
            return
        if not confirmAction(self, "Cancel order?",
                             "Cancel order {} ({})?\n\nReason: {}\n\nCancelling is FINAL and cannot be "
                             "undone.".format(self.dctOrder["order_number"], self.dctOrder["project_name"],
                                              strReason), blnIsWarning=True):
            return
        self.saveStatusChange("Cancelled", strEmployee, strReason)

    def saveStatusChange(self, strNewStatus, strEmployee, strNotes):
        try:
            order_service.changeOrderStatus(self.strOrderId, strNewStatus, strEmployee, strNotes)
        except ValidationError as objError:
            if "notes" in objError.dctFieldErrors:
                self.objNotes.setError(objError.dctFieldErrors["notes"])
            if "employee_name" in objError.dctFieldErrors:
                self.objEmployeeName.setError(objError.dctFieldErrors["employee_name"])
            showErrorDialog(self, "Could not update status", objError.strMessage)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not update status", objError.strMessage)
            return
        # Remember the name for the next action in this session.
        self.objApp.strLastEmployeeName = strEmployee
        self.objApp.replaceView("orderDetail", strOrderId=self.strOrderId)
        self.objApp.showMessage("Order {} is now {}.".format(self.dctOrder["order_number"], strNewStatus),
                                "info" if strNewStatus == "Cancelled" else "success")
