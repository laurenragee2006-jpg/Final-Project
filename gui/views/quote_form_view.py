"""
quote_form_view.py — Create a new quote, or edit a Pending quote.

    showView("quoteForm")                          -> blank "New Quote" form
    showView("quoteForm", strCustomerId="...")     -> new quote for that customer
    showView("quoteForm", strQuoteId="...")        -> edit a Pending quote

The customer is chosen with a small searchable list of ACTIVE customers
(type part of a name, company, or email, then click the customer).

Flow when Save is clicked (handleSaveClick):
    1. Read every field (raw text).
    2. quote_service.getQuoteWarnings() validates everything. Problems are
       highlighted in red. Warnings (e.g. a future Quote Date) are collected.
    3. Ask for confirmation if there are warnings or if this is an edit.
    4. Save with createQuote() or updateQuote(), then open the quote.
"""

from datetime import date

import customtkinter as ctk

import config
from gui import theme
from gui.widgets import (DataTable, LabeledDropdown, LabeledEntry, LabeledTextBox,
                         confirmAction, createButton, showErrorDialog)
from logic import customer_service, quote_service
from logic.errors import CrmError, ValidationError
from validation import validators

strServicePrompt = "Select a service..."


class QuoteFormView(ctk.CTkFrame):

    intSearchDelayMs = 300

    def __init__(self, objMaster, objApp, strQuoteId=None, strCustomerId=None):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strQuoteId = strQuoteId
        self.blnIsEditMode = strQuoteId is not None
        self.dctExistingQuote = None
        self.strSelectedCustomerId = strCustomerId
        self.strPendingSearchId = None
        self.dctFieldWidgets = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Load the quote first (errors go to AppWindow.showView, which explains them).
        if self.blnIsEditMode:
            self.dctExistingQuote = quote_service.getQuote(strQuoteId)
            quote_service.requirePending(self.dctExistingQuote)   # only Pending can be edited
            self.strSelectedCustomerId = self.dctExistingQuote["customer_id"]

        self.buildHeader()
        self.buildForm()
        self.buildButtons()
        if self.blnIsEditMode:
            self.fillForm(self.dctExistingQuote)
        self.loadCustomerChoices()
        self.showSelectedCustomer()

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
        strTitle = ("Edit Quote " + self.dctExistingQuote["quote_number"]) if self.blnIsEditMode \
            else "New Quote"
        ctk.CTkLabel(frmHeader, text=strTitle, font=theme.tplFontTitle,
                     text_color=theme.strColorText, anchor="w").grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(frmHeader, text="Fields marked * are required. New quotes start as Pending.",
                     font=theme.tplFontSmall, text_color=theme.strColorTextFaint, anchor="w").grid(
            row=1, column=1, sticky="w")

    def buildForm(self):
        frmScroll = ctk.CTkScrollableFrame(self, fg_color=theme.strColorPanel,
                                           corner_radius=theme.intCornerRadius)
        frmScroll.grid(row=1, column=0, sticky="nsew", padx=theme.intPadOuter)
        frmScroll.grid_columnconfigure((0, 1), weight=1, uniform="quoteColumns")
        self.frmScroll = frmScroll

        def addSection(intRow, strTitle):
            ctk.CTkLabel(frmScroll, text=strTitle, font=theme.tplFontSection,
                         text_color=theme.strColorText, anchor="w").grid(
                row=intRow, column=0, columnspan=2, sticky="w", padx=20, pady=(16, 4))

        def placeField(objField, strKey, intRow, intColumn, intColumnSpan=1):
            objField.grid(row=intRow, column=intColumn, columnspan=intColumnSpan,
                          sticky="ew", padx=20, pady=6)
            self.dctFieldWidgets[strKey] = objField

        # --- Customer picker -------------------------------------------------
        addSection(0, "Customer *")
        frmPicker = ctk.CTkFrame(frmScroll, fg_color="transparent")
        frmPicker.grid(row=1, column=0, columnspan=2, sticky="ew", padx=20)
        frmPicker.grid_columnconfigure(0, weight=1)
        self.lblSelectedCustomer = ctk.CTkLabel(frmPicker, text="", font=theme.tplFontBodyBold,
                                                text_color=theme.strColorText, anchor="w")
        self.lblSelectedCustomer.grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.entCustomerSearch = ctk.CTkEntry(
            frmPicker, height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, border_color=theme.strColorBorder,
            text_color=theme.strColorText, placeholder_text_color=theme.strColorTextFaint,
            placeholder_text="Search Active customers by name, company, or email...")
        self.entCustomerSearch.grid(row=1, column=0, sticky="ew")
        self.entCustomerSearch.bind("<KeyRelease>", self.handleCustomerSearchTyping)
        self.tblCustomerChoices = DataTable(
            frmPicker, [("display_name", "Customer", 220, "w"), ("company_name", "Company", 220, "w"),
                        ("email", "Email", 240, "w")],
            strEmptyMessage="No Active customers match that search.", intVisibleRows=4)
        self.tblCustomerChoices.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        # A single click picks the customer.
        self.tblCustomerChoices.tblTree.bind("<<TreeviewSelect>>", self.handleCustomerChosen)
        self.lblCustomerError = ctk.CTkLabel(frmPicker, text="", font=theme.tplFontSmall,
                                             text_color="#FCA5A5", anchor="w")
        self.lblCustomerError.grid(row=3, column=0, sticky="w")

        # --- Project ---------------------------------------------------------
        addSection(2, "Project")
        placeField(LabeledEntry(frmScroll, "Project Name", blnRequired=True), "project_name", 3, 0)
        objService = LabeledDropdown(frmScroll, "Service Type", (strServicePrompt,) + config.tplServiceTypes,
                                     blnRequired=True)
        objService.setValue(strServicePrompt)
        placeField(objService, "service_type", 3, 1)
        placeField(LabeledTextBox(frmScroll, "Project Description", blnRequired=True, intHeight=90,
                                  strHint="up to 5,000 characters"),
                   "project_description", 4, 0, intColumnSpan=2)

        # --- Pricing and dates ---------------------------------------------
        addSection(5, "Pricing & Schedule")
        placeField(LabeledEntry(frmScroll, "Quote Amount", blnRequired=True, strHint="e.g. 1,250.00"),
                   "quote_amount", 6, 0)
        frmDates = ctk.CTkFrame(frmScroll, fg_color="transparent")
        frmDates.grid(row=6, column=1, sticky="ew", padx=20, pady=6)
        frmDates.grid_columnconfigure((0, 1), weight=1)
        objQuoteDate = LabeledEntry(frmDates, "Quote Date", blnRequired=True, strHint="MM/DD/YYYY")
        objQuoteDate.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        objQuoteDate.setValue(date.today().strftime(config.strDisplayDateFormat))   # default: today
        self.dctFieldWidgets["quote_date"] = objQuoteDate
        objDueDate = LabeledEntry(frmDates, "Est. Completion", blnRequired=True, strHint="MM/DD/YYYY")
        objDueDate.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        self.dctFieldWidgets["estimated_completion_date"] = objDueDate

        # --- Internal notes --------------------------------------------------
        addSection(7, "Internal")
        placeField(LabeledTextBox(frmScroll, "Internal Notes", intHeight=70,
                                  strHint="optional · not shown to the customer"),
                   "internal_notes", 8, 0, intColumnSpan=2)
        ctk.CTkLabel(frmScroll, text="", height=8).grid(row=9, column=0)

    def buildButtons(self):
        frmButtons = ctk.CTkFrame(self, fg_color="transparent")
        frmButtons.grid(row=2, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)
        frmButtons.grid_columnconfigure(0, weight=1)
        createButton(frmButtons, "Cancel", self.handleCancelClick, strStyle="secondary").grid(
            row=0, column=1, padx=(0, 10))
        self.btnSave = createButton(frmButtons, "Save Changes" if self.blnIsEditMode else "Save Quote",
                                    self.handleSaveClick, intWidth=160)
        self.btnSave.grid(row=0, column=2)

    def fillForm(self, dctQuote):
        self.dctFieldWidgets["project_name"].setValue(dctQuote["project_name"])
        self.dctFieldWidgets["service_type"].setValue(dctQuote["service_type"])
        self.dctFieldWidgets["project_description"].setValue(dctQuote["project_description"])
        # Stored cents -> fltQuoteAmount dollars -> "1250.50" in the box.
        fltQuoteAmount = validators.convertCentsToDollars(dctQuote["quote_amount_cents"])
        self.dctFieldWidgets["quote_amount"].setValue("{:.2f}".format(fltQuoteAmount))
        self.dctFieldWidgets["quote_date"].setValue(
            validators.formatIsoDateForDisplay(dctQuote["quote_date"]))
        self.dctFieldWidgets["estimated_completion_date"].setValue(
            validators.formatIsoDateForDisplay(dctQuote["estimated_completion_date"]))
        self.dctFieldWidgets["internal_notes"].setValue(dctQuote["internal_notes"] or "")

    # ------------------------------------------------------------------
    # Customer picker
    # ------------------------------------------------------------------

    def loadCustomerChoices(self):
        self.strPendingSearchId = None
        try:
            lstCustomers = customer_service.searchCustomers(self.entCustomerSearch.get(), False)
        except CrmError as objError:
            showErrorDialog(self, "Could not load customers", objError.strMessage)
            return
        for dctCustomer in lstCustomers:
            dctCustomer["display_name"] = customer_service.formatCustomerName(dctCustomer, False)
        self.tblCustomerChoices.loadRows(lstCustomers, "customer_id")
        # Keep the current choice highlighted if it is in the list.
        if self.strSelectedCustomerId and self.tblCustomerChoices.tblTree.exists(self.strSelectedCustomerId):
            self.tblCustomerChoices.tblTree.selection_set(self.strSelectedCustomerId)
            self.tblCustomerChoices.tblTree.see(self.strSelectedCustomerId)

    def handleCustomerSearchTyping(self, objEvent=None):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
        self.strPendingSearchId = self.after(self.intSearchDelayMs, self.loadCustomerChoices)

    def handleCustomerChosen(self, objEvent=None):
        strCustomerId = self.tblCustomerChoices.getSelectedId()
        if strCustomerId:
            self.strSelectedCustomerId = strCustomerId
            self.lblCustomerError.configure(text="")
            self.showSelectedCustomer()

    def showSelectedCustomer(self):
        """Show who the quote is for (or a prompt if nobody is chosen yet)."""
        if not self.strSelectedCustomerId:
            self.lblSelectedCustomer.configure(text="No customer selected — click one below.",
                                               text_color=theme.strColorTextFaint)
            return
        try:
            dctCustomer = customer_service.getCustomer(self.strSelectedCustomerId)
        except CrmError:
            self.strSelectedCustomerId = None
            self.lblSelectedCustomer.configure(text="No customer selected — click one below.",
                                               text_color=theme.strColorTextFaint)
            return
        strText = "Selected: " + customer_service.formatCustomerName(dctCustomer)
        if dctCustomer["customer_status"] != "Active":
            strText += "  (Inactive — reactivate before saving)"
        self.lblSelectedCustomer.configure(text=strText, text_color=theme.strColorText)

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------

    def collectInput(self):
        dctInput = {strKey: objField.getValue() for strKey, objField in self.dctFieldWidgets.items()}
        if dctInput["service_type"] == strServicePrompt:
            dctInput["service_type"] = ""
        dctInput["customer_id"] = self.strSelectedCustomerId or ""
        return dctInput

    def clearAllErrors(self):
        for objField in self.dctFieldWidgets.values():
            objField.clearError()
        self.lblCustomerError.configure(text="")

    def handleSaveClick(self):
        self.clearAllErrors()
        dctInput = self.collectInput()
        try:
            lstWarnings = quote_service.getQuoteWarnings(dctInput)    # validates everything
        except ValidationError as objError:
            self.showFieldErrors(objError)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not check quote", objError.strMessage)
            return

        # Confirm when there are warnings, and always before saving an edit.
        if lstWarnings or self.blnIsEditMode:
            lstLines = []
            if lstWarnings:
                lstLines.append("Please double-check:")
                lstLines.extend("  • " + strWarning for strWarning in lstWarnings)
                lstLines.append("")
            lstLines.append("Save changes to {}?".format(self.dctExistingQuote["quote_number"])
                            if self.blnIsEditMode else "Save this quote anyway?")
            if not confirmAction(self, "Please confirm", "\n".join(lstLines),
                                 blnIsWarning=bool(lstWarnings)):
                return

        try:
            if self.blnIsEditMode:
                quote_service.updateQuote(self.strQuoteId, dctInput)
            else:
                strQuoteId, strQuoteNumber = quote_service.createQuote(dctInput)
        except ValidationError as objError:
            self.showFieldErrors(objError)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not save quote", objError.strMessage)
            return

        if self.blnIsEditMode:
            self.objApp.goBack(strFallbackView="quotes")
            self.objApp.showMessage("Changes to {} saved.".format(self.dctExistingQuote["quote_number"]))
        else:
            self.objApp.replaceView("quoteDetail", strQuoteId=strQuoteId)
            self.objApp.showMessage("Quote {} created (Pending).".format(strQuoteNumber))

    def showFieldErrors(self, objError):
        for strKey, strMessage in objError.dctFieldErrors.items():
            if strKey == "customer_id":
                self.lblCustomerError.configure(text=strMessage)
            elif strKey in self.dctFieldWidgets:
                self.dctFieldWidgets[strKey].setError(strMessage)
        showErrorDialog(self, "Please check the quote", objError.strMessage)

    def handleCancelClick(self):
        self.objApp.goBack(strFallbackView="quotes")

    def destroy(self):
        if self.strPendingSearchId:
            self.after_cancel(self.strPendingSearchId)
            self.strPendingSearchId = None
        super().destroy()
