"""
shipping_form_view.py — Enter, edit, or review the shipping details of one order.

    showView("shippingForm", strOrderId="...")

Two modes, chosen automatically:
  * EDIT mode   — the order is Ready To Ship. The address is pre-filled from the
                  customer (or from details saved earlier) and can be changed.
  * REVIEW mode — any other status (Shipped, Delivered, Cancelled). Details are
                  shown read-only; once Shipped they are locked for good.

Carrier "Other" reveals a required Carrier Name box. The tracking number is
required for every carrier (use "N/A - Local Pickup" for hand delivery).
"""

from datetime import date

import customtkinter as ctk

import config
from gui import theme
from gui.widgets import (LabeledComboBox, LabeledDropdown, LabeledEntry, LabeledTextBox, StatusBadge,
                         confirmAction, createButton, showErrorDialog)
from logic import order_service, shipping_service
from logic.errors import CrmError, ValidationError
from validation import validators

strCarrierPrompt = "Select a carrier..."


class ShippingFormView(ctk.CTkFrame):

    def __init__(self, objMaster, objApp, strOrderId):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strOrderId = strOrderId
        self.dctFieldWidgets = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.dctOrder = shipping_service.getOrderForShipping(strOrderId)
        self.dctShipment = shipping_service.getShipment(strOrderId)
        self.blnCanEdit = shipping_service.canEditShipping(self.dctOrder)

        self.buildHeader()
        if self.blnCanEdit:
            self.buildEditForm()
            self.buildButtons()
            self.fillForm()
        else:
            self.buildReviewPanel()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(2, weight=1)
        createButton(frmHeader, "← Back", self.handleBackClick, strStyle="secondary",
                     intWidth=90).grid(row=0, column=0, rowspan=2, padx=(0, 16))
        ctk.CTkLabel(frmHeader, text="Shipping — Order " + self.dctOrder["order_number"],
                     font=theme.tplFontTitle, text_color=theme.strColorText).grid(row=0, column=1, sticky="w")
        StatusBadge(frmHeader, self.dctOrder["order_status"]).grid(row=0, column=2, sticky="w", padx=12)
        strSubtitle = "{}  ·  {}".format(order_service.formatOrderCustomer(self.dctOrder),
                                         self.dctOrder["project_name"])
        ctk.CTkLabel(frmHeader, text=strSubtitle, font=theme.tplFontSmall,
                     text_color=theme.strColorTextFaint, anchor="w").grid(row=1, column=1, columnspan=2, sticky="w")

    def buildEditForm(self):
        frmScroll = ctk.CTkScrollableFrame(self, fg_color=theme.strColorPanel, corner_radius=theme.intCornerRadius)
        frmScroll.grid(row=1, column=0, sticky="nsew", padx=theme.intPadOuter)
        frmScroll.grid_columnconfigure((0, 1), weight=1, uniform="shipColumns")
        self.frmScroll = frmScroll

        def addSection(intRow, strTitle):
            ctk.CTkLabel(frmScroll, text=strTitle, font=theme.tplFontSection, text_color=theme.strColorText,
                         anchor="w").grid(row=intRow, column=0, columnspan=2, sticky="w", padx=20, pady=(16, 4))

        def placeField(objField, strKey, intRow, intColumn, intColumnSpan=1):
            objField.grid(row=intRow, column=intColumn, columnspan=intColumnSpan, sticky="ew", padx=20, pady=6)
            self.dctFieldWidgets[strKey] = objField

        addSection(0, "Shipment")
        placeField(LabeledEntry(frmScroll, "Shipping Date", blnRequired=True, strHint="MM/DD/YYYY"),
                   "shipping_date", 1, 0)
        placeField(LabeledDropdown(frmScroll, "Carrier", (strCarrierPrompt,) + config.tplCarriers,
                                   blnRequired=True, objOnChange=self.handleCarrierChange), "carrier", 1, 1)
        placeField(LabeledEntry(frmScroll, "Tracking Number", blnRequired=True,
                                strHint='hand delivery: "N/A - Local Pickup"'), "tracking_number", 2, 0)
        placeField(LabeledEntry(frmScroll, "Carrier Name", blnRequired=True, strHint="for Other"),
                   "carrier_other_name", 2, 1)
        placeField(LabeledEntry(frmScroll, "Shipping Cost", blnRequired=True, strHint="$0.00 is allowed"),
                   "shipping_cost", 3, 0)

        addSection(4, "Ship To")
        self.btnUseCustomerAddress = createButton(frmScroll, "Use customer's address",
                                                  self.handleUseCustomerAddressClick,
                                                  strStyle="secondary", intWidth=200)
        self.btnUseCustomerAddress.grid(row=4, column=1, sticky="e", padx=20, pady=(16, 4))
        placeField(LabeledEntry(frmScroll, "Street Address", blnRequired=True), "ship_street", 5, 0, 2)
        placeField(LabeledEntry(frmScroll, "City", blnRequired=True), "ship_city", 6, 0)
        frmStateZip = ctk.CTkFrame(frmScroll, fg_color="transparent")
        frmStateZip.grid(row=6, column=1, sticky="ew", padx=20, pady=6)
        frmStateZip.grid_columnconfigure((0, 1), weight=1)
        objState = LabeledComboBox(frmStateZip, "State", config.tplUsStates, blnRequired=True, strHint="e.g. TN")
        objState.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.dctFieldWidgets["ship_state"] = objState
        objZip = LabeledEntry(frmStateZip, "ZIP Code", blnRequired=True)
        objZip.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        self.dctFieldWidgets["ship_zip"] = objZip

        addSection(7, "Notes")
        placeField(LabeledTextBox(frmScroll, "Shipping Notes", intHeight=70, strHint="optional"),
                   "shipping_notes", 8, 0, 2)
        ctk.CTkLabel(frmScroll, text="", height=6).grid(row=9, column=0)

    def buildButtons(self):
        frmButtons = ctk.CTkFrame(self, fg_color="transparent")
        frmButtons.grid(row=2, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)
        frmButtons.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmButtons, text="After saving, return to the order and click \"Mark as Shipped\". "
                                      "Details lock once the order is Shipped.",
                     font=theme.tplFontSmall, text_color=theme.strColorTextFaint).grid(row=0, column=0, sticky="w")
        createButton(frmButtons, "Cancel", self.handleBackClick, strStyle="secondary").grid(row=0, column=1, padx=(0, 10))
        self.btnSave = createButton(frmButtons, "Save Shipping Details", self.handleSaveClick, intWidth=200)
        self.btnSave.grid(row=0, column=2)

    def buildReviewPanel(self):
        """Read-only view of saved details (Shipped, Delivered, Cancelled, or not yet shippable)."""
        frmPanel = ctk.CTkScrollableFrame(self, fg_color=theme.strColorPanel, corner_radius=theme.intCornerRadius)
        frmPanel.grid(row=1, column=0, sticky="nsew", padx=theme.intPadOuter, pady=(0, theme.intPadOuter))
        frmPanel.grid_columnconfigure((0, 1, 2), weight=1, uniform="shipReview")

        ctk.CTkLabel(frmPanel, text=shipping_service.lockedMessage(self.dctOrder), font=theme.tplFontBodyBold,
                     text_color="#FDE68A", anchor="w", wraplength=980, justify="left").grid(
            row=0, column=0, columnspan=3, sticky="w", padx=20, pady=(16, 6))
        dctShipment = self.dctShipment
        if not dctShipment:
            ctk.CTkLabel(frmPanel, text="No shipping details have been saved for this order.",
                         font=theme.tplFontBody, text_color=theme.strColorTextFaint).grid(
                row=1, column=0, columnspan=3, sticky="w", padx=20, pady=12)
            return
        lstItems = [
            ("Shipping Date", validators.formatIsoDateForDisplay(dctShipment["shipping_date"])),
            ("Carrier", shipping_service.formatCarrier(dctShipment)),
            ("Tracking Number", dctShipment["tracking_number"]),
            ("Shipping Cost", validators.formatCentsAsCurrency(dctShipment["shipping_cost_cents"])),
            ("Ship To", "{}\n{}, {} {}".format(dctShipment["ship_street"], dctShipment["ship_city"],
                                               dctShipment["ship_state"], dctShipment["ship_zip"])),
            ("Last Updated", validators.formatTimestampForDisplay(dctShipment["date_updated"])),
        ]
        for intIndex, (strLabel, strValue) in enumerate(lstItems):
            intRow, intColumn = divmod(intIndex, 3)
            frmItem = ctk.CTkFrame(frmPanel, fg_color="transparent")
            frmItem.grid(row=intRow + 1, column=intColumn, sticky="nw", padx=20, pady=(12, 2))
            ctk.CTkLabel(frmItem, text=strLabel.upper(), font=theme.tplFontSmallBold,
                         text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
            ctk.CTkLabel(frmItem, text=strValue, font=theme.tplFontBody, text_color=theme.strColorText,
                         anchor="w", justify="left").pack(anchor="w")
        frmNotes = ctk.CTkFrame(frmPanel, fg_color="transparent")
        frmNotes.grid(row=4, column=0, columnspan=3, sticky="ew", padx=20, pady=(12, 16))
        ctk.CTkLabel(frmNotes, text="SHIPPING NOTES", font=theme.tplFontSmallBold,
                     text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
        ctk.CTkLabel(frmNotes, text=dctShipment["shipping_notes"] or "—", font=theme.tplFontBody,
                     text_color=theme.strColorText, anchor="w", justify="left", wraplength=980).pack(anchor="w")

    # ------------------------------------------------------------------
    # Form helpers
    # ------------------------------------------------------------------

    def fillForm(self):
        """Pre-fill from saved details, or from today's date + the customer's address."""
        dctShipment = self.dctShipment
        if dctShipment:
            self.dctFieldWidgets["shipping_date"].setValue(
                validators.formatIsoDateForDisplay(dctShipment["shipping_date"]))
            self.dctFieldWidgets["carrier"].setValue(dctShipment["carrier"])
            self.dctFieldWidgets["carrier_other_name"].setValue(dctShipment["carrier_other_name"] or "")
            self.dctFieldWidgets["tracking_number"].setValue(dctShipment["tracking_number"])
            # Stored cents -> fltShippingCost dollars -> "15.99" in the box.
            fltShippingCost = validators.convertCentsToDollars(dctShipment["shipping_cost_cents"])
            self.dctFieldWidgets["shipping_cost"].setValue("{:.2f}".format(fltShippingCost))
            dctAddress = {strKey: dctShipment[strKey] for strKey in ("ship_street", "ship_city", "ship_state", "ship_zip")}
            self.dctFieldWidgets["shipping_notes"].setValue(dctShipment["shipping_notes"] or "")
        else:
            self.dctFieldWidgets["shipping_date"].setValue(date.today().strftime(config.strDisplayDateFormat))
            self.dctFieldWidgets["carrier"].setValue(strCarrierPrompt)
            dctAddress = shipping_service.getDefaultShippingAddress(self.dctOrder)
        for strKey, strValue in dctAddress.items():
            self.dctFieldWidgets[strKey].setValue(strValue)
        self.handleCarrierChange(self.dctFieldWidgets["carrier"].getValue())

    def handleCarrierChange(self, strCarrier):
        """Show the Carrier Name box only when "Other" is chosen."""
        objField = self.dctFieldWidgets["carrier_other_name"]
        if strCarrier == "Other":
            objField.grid()
        else:
            objField.clearError()
            objField.grid_remove()

    def handleUseCustomerAddressClick(self):
        for strKey, strValue in shipping_service.getDefaultShippingAddress(self.dctOrder).items():
            self.dctFieldWidgets[strKey].setValue(strValue)
            self.dctFieldWidgets[strKey].clearError()

    def collectInput(self):
        dctInput = {strKey: objField.getValue() for strKey, objField in self.dctFieldWidgets.items()}
        if dctInput["carrier"] == strCarrierPrompt:
            dctInput["carrier"] = ""
        if dctInput["carrier"] != "Other":
            dctInput["carrier_other_name"] = ""
        return dctInput

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleSaveClick(self):
        for objField in self.dctFieldWidgets.values():
            objField.clearError()
        dctInput = self.collectInput()
        try:
            lstWarnings = shipping_service.getShipmentWarnings(self.strOrderId, dctInput)
        except ValidationError as objError:
            self.showFieldErrors(objError)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not check shipping details", objError.strMessage)
            return
        if lstWarnings:
            strMessage = "Please double-check:\n" + "\n".join("  • " + strWarning for strWarning in lstWarnings) + \
                "\n\nSave the shipping details anyway?"
            if not confirmAction(self, "Please confirm", strMessage, blnIsWarning=True):
                return
        try:
            shipping_service.saveShipment(self.strOrderId, dctInput)
        except ValidationError as objError:
            self.showFieldErrors(objError)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not save shipping details", objError.strMessage)
            return
        self.objApp.goBack(strFallbackView="shipping")
        self.objApp.showMessage("Shipping details saved for {}. You can now mark it Shipped."
                                .format(self.dctOrder["order_number"]))

    def showFieldErrors(self, objError):
        for strKey, strMessage in objError.dctFieldErrors.items():
            if strKey in self.dctFieldWidgets:
                self.dctFieldWidgets[strKey].setError(strMessage)
        showErrorDialog(self, "Please check the shipping details", objError.strMessage)

    def handleBackClick(self):
        self.objApp.goBack(strFallbackView="shipping")
