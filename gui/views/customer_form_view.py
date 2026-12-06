"""
customer_form_view.py — Add a new customer, or edit an existing one.

    showView("customerForm")                       -> blank "Add New Customer" form
    showView("customerForm", strCustomerId="...")  -> "Edit Customer" form, pre-filled

Flow when Save is clicked (handleSaveClick):
    1. Read every box into dctInput (raw text, keyed by database column name).
    2. Edits only: ask "Save changes?" (approved confirmation rule).
    3. Call customer_service.createCustomer() or updateCustomer().
         - ValidationError -> highlight each bad field in red and list the fixes.
         - Other CrmError  -> show its message (e.g. database problem).
    4. On success, open the customer's detail screen with a green "saved" banner.
"""

import customtkinter as ctk

import config
from gui import theme
from gui.widgets import (LabeledComboBox, LabeledDropdown, LabeledEntry, createButton,
                         confirmAction, showErrorDialog)
from logic import customer_service
from logic.errors import CrmError, ValidationError
from validation import validators


class CustomerFormView(ctk.CTkFrame):

    def __init__(self, objMaster, objApp, strCustomerId=None):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strCustomerId = strCustomerId
        self.blnIsEditMode = strCustomerId is not None
        self.dctExistingCustomer = None
        self.dctFieldWidgets = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # In edit mode, load the customer first. If that fails, the error
        # propagates to AppWindow.showView(), which shows it and stays put.
        if self.blnIsEditMode:
            self.dctExistingCustomer = customer_service.getCustomer(strCustomerId)

        self.buildHeader()
        self.buildForm()
        self.buildButtons()
        if self.blnIsEditMode:
            self.fillForm(self.dctExistingCustomer)
        self.dctFieldWidgets["first_name"].entInput.focus_set()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(1, weight=1)

        createButton(frmHeader, "← Back", self.handleCancelClick, strStyle="secondary",
                     intWidth=90).grid(row=0, column=0, rowspan=2, padx=(0, 16))
        if self.blnIsEditMode:
            strTitle = "Edit Customer — " + customer_service.formatCustomerName(
                self.dctExistingCustomer, blnIncludeCompany=False)
        else:
            strTitle = "Add New Customer"
        ctk.CTkLabel(frmHeader, text=strTitle, font=theme.tplFontTitle,
                     text_color=theme.strColorText, anchor="w").grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(frmHeader, text="Fields marked * are required.", font=theme.tplFontSmall,
                     text_color=theme.strColorTextFaint, anchor="w").grid(row=1, column=1,
                                                                          sticky="w")

    def buildForm(self):
        """Two-column form inside a scrollable panel (nothing gets cut off on small screens)."""
        frmScroll = ctk.CTkScrollableFrame(self, fg_color=theme.strColorPanel,
                                           corner_radius=theme.intCornerRadius)
        frmScroll.grid(row=1, column=0, sticky="nsew", padx=theme.intPadOuter)
        frmScroll.grid_columnconfigure((0, 1), weight=1, uniform="formColumns")

        def addSection(intRow, strTitle):
            ctk.CTkLabel(frmScroll, text=strTitle, font=theme.tplFontSection,
                         text_color=theme.strColorText, anchor="w").grid(
                row=intRow, column=0, columnspan=2, sticky="w", padx=20, pady=(18, 4))

        def placeField(objField, strKey, intRow, intColumn, intColumnSpan=1):
            objField.grid(row=intRow, column=intColumn, columnspan=intColumnSpan, sticky="ew",
                          padx=20, pady=6)
            self.dctFieldWidgets[strKey] = objField

        addSection(0, "Customer")
        placeField(LabeledDropdown(frmScroll, "Customer Type", config.tplCustomerTypes,
                                   blnRequired=True, objOnChange=self.handleTypeChange),
                   "customer_type", 1, 0)
        placeField(LabeledEntry(frmScroll, "Company Name", strHint="Required for Business"),
                   "company_name", 1, 1)
        placeField(LabeledEntry(frmScroll, "First Name", blnRequired=True), "first_name", 2, 0)
        placeField(LabeledEntry(frmScroll, "Last Name", blnRequired=True), "last_name", 2, 1)

        addSection(3, "Contact")
        placeField(LabeledEntry(frmScroll, "Email", blnRequired=True,
                                strHint="name@example.com"), "email", 4, 0)
        placeField(LabeledEntry(frmScroll, "Phone", blnRequired=True,
                                strHint="(931) 555-0123"), "phone", 4, 1)

        addSection(5, "Address")
        placeField(LabeledEntry(frmScroll, "Street Address", blnRequired=True),
                   "street_address", 6, 0, intColumnSpan=2)
        placeField(LabeledEntry(frmScroll, "City", blnRequired=True), "city", 7, 0)

        # State and ZIP share the second column.
        frmStateZip = ctk.CTkFrame(frmScroll, fg_color="transparent")
        frmStateZip.grid(row=7, column=1, sticky="ew", padx=20, pady=6)
        frmStateZip.grid_columnconfigure((0, 1), weight=1)
        objState = LabeledComboBox(frmStateZip, "State", config.tplUsStates, blnRequired=True,
                                   strHint="e.g. TN")
        objState.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        objState.setValue("TN")      # most SwollenHippo customers are local
        self.dctFieldWidgets["state"] = objState
        objZip = LabeledEntry(frmStateZip, "ZIP Code", blnRequired=True, strHint="38501")
        objZip.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        self.dctFieldWidgets["zip_code"] = objZip

        # Read-only record information (edit mode only).
        if self.blnIsEditMode:
            addSection(8, "Record")
            strInfo = "Status: {}     Date Created: {}     Customer ID: {}".format(
                self.dctExistingCustomer["customer_status"],
                validators.formatTimestampForDisplay(self.dctExistingCustomer["date_created"]),
                self.dctExistingCustomer["customer_id"])
            ctk.CTkLabel(frmScroll, text=strInfo, font=theme.tplFontSmall,
                         text_color=theme.strColorTextFaint, anchor="w").grid(
                row=9, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 16))
            ctk.CTkLabel(frmScroll, text="To change Active/Inactive status, use the button on "
                                         "the customer's detail screen.",
                         font=theme.tplFontSmall, text_color=theme.strColorTextFaint,
                         anchor="w").grid(row=10, column=0, columnspan=2, sticky="w",
                                          padx=20, pady=(0, 16))

        # Pressing Enter in any single-line box saves the form.
        for objField in self.dctFieldWidgets.values():
            if isinstance(objField, LabeledEntry):
                objField.entInput.bind("<Return>", lambda objEvent: self.handleSaveClick())

        self.handleTypeChange(self.dctFieldWidgets["customer_type"].getValue())

    def buildButtons(self):
        frmButtons = ctk.CTkFrame(self, fg_color="transparent")
        frmButtons.grid(row=2, column=0, sticky="ew", padx=theme.intPadOuter,
                        pady=theme.intPadInner)
        frmButtons.grid_columnconfigure(0, weight=1)
        createButton(frmButtons, "Cancel", self.handleCancelClick, strStyle="secondary").grid(
            row=0, column=1, padx=(0, 10))
        strSaveText = "Save Changes" if self.blnIsEditMode else "Save Customer"
        self.btnSave = createButton(frmButtons, strSaveText, self.handleSaveClick, intWidth=160)
        self.btnSave.grid(row=0, column=2)

    def fillForm(self, dctCustomer):
        for strKey, objField in self.dctFieldWidgets.items():
            objField.setValue(dctCustomer.get(strKey) or "")
        self.handleTypeChange(dctCustomer["customer_type"])

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleTypeChange(self, strCustomerType):
        """Mark Company Name as required (*) only for Business customers."""
        self.dctFieldWidgets["company_name"].setRequired(strCustomerType == "Business")

    def collectInput(self):
        """Read every field's raw text into a dictionary keyed by column name."""
        return {strKey: objField.getValue() for strKey, objField in self.dctFieldWidgets.items()}

    def clearAllErrors(self):
        for objField in self.dctFieldWidgets.values():
            objField.clearError()

    def handleSaveClick(self):
        self.clearAllErrors()
        dctInput = self.collectInput()

        if self.blnIsEditMode:
            strName = customer_service.formatCustomerName(self.dctExistingCustomer, False)
            if not confirmAction(self, "Save changes?",
                                 "Save your changes to {}?".format(strName)):
                return

        try:
            if self.blnIsEditMode:
                customer_service.updateCustomer(self.strCustomerId, dctInput)
                strCustomerId = self.strCustomerId
                strMessage = "Changes saved."
            else:
                strCustomerId = customer_service.createCustomer(dctInput)
                strMessage = "Customer added."
        except ValidationError as objError:
            # Highlight each problem field, then list everything to fix.
            for strKey, strFieldMessage in objError.dctFieldErrors.items():
                if strKey in self.dctFieldWidgets:
                    self.dctFieldWidgets[strKey].setError(strFieldMessage)
            showErrorDialog(self, "Please check the form", objError.strMessage)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not save customer", objError.strMessage)
            return

        if self.blnIsEditMode:
            # Return to the detail screen we came from; it reloads the saved data.
            self.objApp.goBack(strFallbackView="customers")
        else:
            # Replace the form with the new customer's detail screen, so "Back"
            # goes to the customer list instead of the finished form.
            self.objApp.replaceView("customerDetail", strCustomerId=strCustomerId)
        self.objApp.showMessage(strMessage, "success")

    def handleCancelClick(self):
        self.objApp.goBack(strFallbackView="customers")
