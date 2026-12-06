"""
customer_detail_view.py — Everything about one customer on a single screen.

    showView("customerDetail", strCustomerId="...")

Sections:
  * Header: Back button, customer name, status badge, Edit and
    Deactivate/Reactivate buttons.
  * Profile card: company, type, email, phone, address, date created.
  * Tabs:
      Notes  - "Add a Note" form on the left, all notes (newest first) on the right
      Quotes - this customer's quotes (+ New Quote; double-click to open one)
      Orders - this customer's orders (double-click to open one)

Deactivating asks for confirmation first and warns if the customer still has
open orders. Nothing is ever deleted; the customer is only marked Inactive.
"""

import customtkinter as ctk

import config
from gui import theme
from gui.widgets import (DataTable, LabeledDropdown, LabeledEntry, LabeledTextBox,
                         StatusBadge, confirmAction, createButton, showErrorDialog)
from logic import customer_service, note_service
from logic.errors import CrmError, ValidationError
from validation import validators


class CustomerDetailView(ctk.CTkFrame):

    def __init__(self, objMaster, objApp, strCustomerId):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strCustomerId = strCustomerId
        # Short "cool-down" after a note is saved so an accidental double-click
        # can't fire a second, empty save (see lockAddNoteButton).
        self.blnNoteButtonLocked = False
        self.strUnlockAfterId = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Load everything first. If the customer doesn't exist or the database
        # fails, the error goes to AppWindow.showView(), which explains it.
        self.dctCustomer = customer_service.getCustomer(strCustomerId)
        self.dctActivity = customer_service.getCustomerActivity(strCustomerId)

        self.buildHeader()
        self.buildProfileCard()
        self.buildTabs()

    # ------------------------------------------------------------------
    # Header and profile
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(2, weight=1)

        createButton(frmHeader, "← Back", self.handleBackClick, strStyle="secondary",
                     intWidth=90).grid(row=0, column=0, padx=(0, 16))
        ctk.CTkLabel(frmHeader, text=customer_service.formatCustomerName(self.dctCustomer, False),
                     font=theme.tplFontTitle, text_color=theme.strColorText).grid(
            row=0, column=1, sticky="w")
        StatusBadge(frmHeader, self.dctCustomer["customer_status"]).grid(
            row=0, column=2, sticky="w", padx=12)

        createButton(frmHeader, "Edit Customer", self.handleEditClick, intWidth=150).grid(
            row=0, column=3, padx=(0, 10))
        if self.dctCustomer["customer_status"] == "Active":
            self.btnToggleStatus = createButton(frmHeader, "Deactivate", self.handleToggleStatusClick,
                                                strStyle="danger", intWidth=130)
        else:
            self.btnToggleStatus = createButton(frmHeader, "Reactivate", self.handleToggleStatusClick,
                                                strStyle="primary", intWidth=130)
        self.btnToggleStatus.grid(row=0, column=4)

    def buildProfileCard(self):
        frmCard = ctk.CTkFrame(self, fg_color=theme.strColorPanel,
                               corner_radius=theme.intCornerRadius)
        frmCard.grid(row=1, column=0, sticky="ew", padx=theme.intPadOuter,
                     pady=(0, theme.intPadInner))
        frmCard.grid_columnconfigure((0, 1, 2), weight=1, uniform="profileColumns")

        dctCustomer = self.dctCustomer
        strAddress = "{}\n{}, {} {}".format(dctCustomer["street_address"], dctCustomer["city"],
                                           dctCustomer["state"], dctCustomer["zip_code"])
        lstItems = [
            ("Company", dctCustomer["company_name"] or "—"),
            ("Customer Type", dctCustomer["customer_type"]),
            ("Date Created", validators.formatTimestampForDisplay(dctCustomer["date_created"])),
            ("Email", dctCustomer["email"]),
            ("Phone", dctCustomer["phone"]),
            ("Address", strAddress),
        ]
        for intIndex, (strLabel, strValue) in enumerate(lstItems):
            intRow, intColumn = divmod(intIndex, 3)
            frmItem = ctk.CTkFrame(frmCard, fg_color="transparent")
            frmItem.grid(row=intRow, column=intColumn, sticky="nw", padx=20,
                         pady=(14 if intRow == 0 else 4, 14 if intRow == 1 else 4))
            ctk.CTkLabel(frmItem, text=strLabel.upper(), font=theme.tplFontSmallBold,
                         text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
            ctk.CTkLabel(frmItem, text=strValue, font=theme.tplFontBody, justify="left",
                         text_color=theme.strColorText, anchor="w", wraplength=330).pack(anchor="w")

        if dctCustomer["customer_status"] == "Inactive":
            ctk.CTkLabel(frmCard, text="This customer is Inactive. Their records are kept, but "
                                       "they are hidden from the customer list and cannot "
                                       "receive new quotes. Notes can still be added.",
                         font=theme.tplFontSmall, text_color="#FDE68A", anchor="w",
                         wraplength=1000, justify="left").grid(
                row=2, column=0, columnspan=3, sticky="w", padx=20, pady=(0, 14))

    # ------------------------------------------------------------------
    # Tabs
    # ------------------------------------------------------------------

    def buildTabs(self):
        self.tabCustomerDetail = ctk.CTkTabview(
            self, fg_color=theme.strColorPanel, corner_radius=theme.intCornerRadius,
            segmented_button_fg_color=theme.strColorSidebar,
            segmented_button_selected_color=theme.strColorAccent,
            segmented_button_selected_hover_color=theme.strColorAccentHover,
            segmented_button_unselected_color=theme.strColorSidebar,
            segmented_button_unselected_hover_color=theme.strColorBorder,
            text_color=theme.strColorText, anchor="w")
        self.tabCustomerDetail.grid(row=2, column=0, sticky="nsew", padx=theme.intPadOuter,
                                    pady=(0, theme.intPadOuter))

        frmNotesTab = self.tabCustomerDetail.add("Notes")
        frmQuotesTab = self.tabCustomerDetail.add("Quotes")
        frmOrdersTab = self.tabCustomerDetail.add("Orders")
        self.buildNotesTab(frmNotesTab)
        self.buildQuotesTab(frmQuotesTab)
        self.buildOrdersTab(frmOrdersTab)

    def buildNotesTab(self, frmTab):
        frmTab.grid_columnconfigure(0, weight=2, uniform="notesColumns")
        frmTab.grid_columnconfigure(1, weight=3, uniform="notesColumns")
        frmTab.grid_rowconfigure(0, weight=1)

        # Left: Add a Note form.
        frmForm = ctk.CTkFrame(frmTab, fg_color=theme.strColorBackground,
                               corner_radius=theme.intCornerRadius)
        frmForm.grid(row=0, column=0, sticky="nsew", padx=(4, 10), pady=4)
        frmForm.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frmForm, text="Add a Note", font=theme.tplFontSection,
                     text_color=theme.strColorText).grid(row=0, column=0, sticky="w",
                                                         padx=16, pady=(14, 4))
        ctk.CTkLabel(frmForm, text="The date and time are recorded automatically.",
                     font=theme.tplFontSmall, text_color=theme.strColorTextFaint).grid(
            row=1, column=0, sticky="w", padx=16)

        # Employee Name and Category share one row to save vertical space.
        frmNoteFields = ctk.CTkFrame(frmForm, fg_color="transparent")
        frmNoteFields.grid(row=2, column=0, sticky="ew", padx=16, pady=(8, 4))
        frmNoteFields.grid_columnconfigure((0, 1), weight=1, uniform="noteFields")
        self.objEmployeeName = LabeledEntry(frmNoteFields, "Employee Name", blnRequired=True)
        if getattr(self.objApp, "strLastEmployeeName", ""):
            self.objEmployeeName.setValue(self.objApp.strLastEmployeeName)   # same person, fewer keystrokes
        self.objEmployeeName.grid(row=0, column=0, sticky="new", padx=(0, 6))
        self.objNoteCategory = LabeledDropdown(frmNoteFields, "Category", config.tplNoteCategories,
                                               blnRequired=True)
        self.objNoteCategory.setValue("General Note")
        self.objNoteCategory.grid(row=0, column=1, sticky="new", padx=(6, 0))

        # The note box takes whatever height is left (row weight = 1), so the
        # Add Note button below it always stays on screen, even on a short
        # window or while a message banner is showing.
        self.objNoteText = LabeledTextBox(frmForm, "Note", blnRequired=True, intHeight=90,
                                          strHint="up to 5,000 characters")
        self.objNoteText.grid(row=3, column=0, sticky="nsew", padx=16, pady=4)
        frmForm.grid_rowconfigure(3, weight=1)
        self.btnAddNote = createButton(frmForm, "Add Note", self.handleAddNoteClick, intWidth=130)
        self.btnAddNote.grid(row=4, column=0, sticky="e", padx=16, pady=(6, 14))

        # Right: existing notes, newest first.
        frmList = ctk.CTkFrame(frmTab, fg_color="transparent")
        frmList.grid(row=0, column=1, sticky="nsew", padx=(10, 4), pady=4)
        frmList.grid_columnconfigure(0, weight=1)
        frmList.grid_rowconfigure(1, weight=1)
        self.lblNotesHeading = ctk.CTkLabel(frmList, text="", font=theme.tplFontSection,
                                            text_color=theme.strColorText, anchor="w")
        self.lblNotesHeading.grid(row=0, column=0, sticky="w", pady=(6, 6))
        self.frmNotesList = ctk.CTkScrollableFrame(frmList, fg_color=theme.strColorBackground,
                                                   corner_radius=theme.intCornerRadius)
        self.frmNotesList.grid(row=1, column=0, sticky="nsew")
        self.frmNotesList.grid_columnconfigure(0, weight=1)
        self.showNotes(self.dctActivity["notes"])

    def showNotes(self, lstNotes):
        """Rebuild the notes list. lstNotes is already sorted newest first."""
        for objChild in self.frmNotesList.winfo_children():
            objChild.destroy()
        intCount = len(lstNotes)
        self.lblNotesHeading.configure(
            text="Notes ({}) — newest first".format(intCount) if intCount else "Notes")

        if not lstNotes:
            ctk.CTkLabel(self.frmNotesList, text="No notes yet. Add the first one using the "
                                                 "form on the left.",
                         font=theme.tplFontBody, text_color=theme.strColorTextFaint).grid(
                row=0, column=0, pady=30)
            return

        for intIndex, dctNote in enumerate(lstNotes):
            frmCard = ctk.CTkFrame(self.frmNotesList, fg_color=theme.strColorPanel,
                                   corner_radius=theme.intCornerRadius, border_width=1,
                                   border_color=theme.strColorBorder)
            frmCard.grid(row=intIndex, column=0, sticky="ew", padx=6, pady=5)
            frmCard.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(frmCard, text=dctNote["note_category"], font=theme.tplFontSmallBold,
                         fg_color=theme.strColorAccentHover, text_color=theme.strColorText,
                         corner_radius=10, padx=10, height=24).grid(
                row=0, column=0, sticky="w", padx=(12, 8), pady=(10, 4))
            ctk.CTkLabel(frmCard, text="{}  ·  {}".format(
                validators.formatTimestampForDisplay(dctNote["note_timestamp"]),
                dctNote["employee_name"]),
                font=theme.tplFontSmall, text_color=theme.strColorTextMuted, anchor="w").grid(
                row=0, column=1, sticky="w", pady=(10, 4))
            ctk.CTkLabel(frmCard, text=dctNote["note_text"], font=theme.tplFontBody,
                         text_color=theme.strColorText, anchor="w", justify="left",
                         wraplength=560).grid(row=1, column=0, columnspan=2, sticky="w",
                                              padx=12, pady=(0, 12))

    def buildQuotesTab(self, frmTab):
        frmTab.grid_columnconfigure(0, weight=1)
        frmTab.grid_rowconfigure(1, weight=1)

        # Toolbar: New Quote (Active customers only) + hint.
        frmQuoteBar = ctk.CTkFrame(frmTab, fg_color="transparent")
        frmQuoteBar.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 4))
        frmQuoteBar.grid_columnconfigure(0, weight=1)
        if self.dctCustomer["customer_status"] == "Active":
            strHint = "Double-click a quote to open it."
        else:
            strHint = "Inactive customers cannot receive new quotes. Reactivate to create one."
        ctk.CTkLabel(frmQuoteBar, text=strHint, font=theme.tplFontSmall,
                     text_color=theme.strColorTextFaint).grid(row=0, column=0, sticky="w")
        self.btnNewQuote = createButton(frmQuoteBar, "+ New Quote", self.handleNewQuoteClick,
                                        intWidth=140)
        self.btnNewQuote.grid(row=0, column=1, sticky="e")
        if self.dctCustomer["customer_status"] != "Active":
            self.btnNewQuote.configure(state="disabled")
        lstColumns = [
            ("quote_number", "Quote #", 120, "w"),
            ("project_name", "Project", 240, "w"),
            ("service_type", "Service", 230, "w"),
            ("amount_display", "Amount", 120, "e"),
            ("quote_date_display", "Quote Date", 110, "w"),
            ("quote_status", "Status", 100, "w"),
        ]
        lstQuotes = self.dctActivity["quotes"]
        for dctQuote in lstQuotes:
            dctQuote["amount_display"] = validators.formatCentsAsCurrency(
                dctQuote["quote_amount_cents"])
            dctQuote["quote_date_display"] = validators.formatIsoDateForDisplay(
                dctQuote["quote_date"])
        self.tblCustomerQuotes = DataTable(
            frmTab, lstColumns, intVisibleRows=6, objOnOpen=self.openQuote,
            strEmptyMessage="No quotes for this customer yet.")
        self.tblCustomerQuotes.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.tblCustomerQuotes.loadRows(lstQuotes, "quote_id")

    def buildOrdersTab(self, frmTab):
        frmTab.grid_columnconfigure(0, weight=1)
        frmTab.grid_rowconfigure(0, weight=1)
        lstColumns = [
            ("order_number", "Order #", 120, "w"),
            ("project_name", "Project", 240, "w"),
            ("service_type", "Service", 230, "w"),
            ("amount_display", "Amount", 120, "e"),
            ("due_display", "Est. Completion", 130, "w"),
            ("order_status", "Status", 120, "w"),
        ]
        lstOrders = self.dctActivity["orders"]
        for dctOrder in lstOrders:
            dctOrder["amount_display"] = validators.formatCentsAsCurrency(
                dctOrder["order_amount_cents"])
            dctOrder["due_display"] = validators.formatIsoDateForDisplay(
                dctOrder["estimated_completion_date"])
        tblOrders = DataTable(frmTab, lstColumns, intVisibleRows=6, objOnOpen=self.openOrder,
                              strEmptyMessage="No orders for this customer yet.")
        tblOrders.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        tblOrders.loadRows(lstOrders, "order_id")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleBackClick(self):
        self.objApp.goBack(strFallbackView="customers")

    def handleEditClick(self):
        self.objApp.showView("customerForm", strCustomerId=self.strCustomerId)

    def handleNewQuoteClick(self):
        """Start a new quote with this customer already selected."""
        self.objApp.showView("quoteForm", strCustomerId=self.strCustomerId)

    def openQuote(self, strQuoteId):
        self.objApp.showView("quoteDetail", strQuoteId=strQuoteId)

    def openOrder(self, strOrderId):
        self.objApp.showView("orderDetail", strOrderId=strOrderId)

    def handleToggleStatusClick(self):
        """Deactivate or reactivate after confirmation (never deletes anything)."""
        strName = customer_service.formatCustomerName(self.dctCustomer, False)
        blnDeactivating = self.dctCustomer["customer_status"] == "Active"

        try:
            if blnDeactivating:
                strNewStatus = "Inactive"
                intOpenOrders = customer_service.countOpenOrders(self.strCustomerId)
                strMessage = ("Deactivate {}?\n\nInactive customers are hidden from the customer "
                              "list and cannot receive new quotes. All of their notes, quotes, "
                              "and orders are kept, and you can reactivate them at any time."
                              ).format(strName)
                if intOpenOrders:
                    strMessage += ("\n\nWARNING: {} has {} open order{}. Those orders will "
                                   "continue through production and shipping as normal."
                                   ).format(strName, intOpenOrders, "" if intOpenOrders == 1 else "s")
                blnConfirmed = confirmAction(self, "Deactivate customer?", strMessage,
                                             blnIsWarning=True)
            else:
                strNewStatus = "Active"
                blnConfirmed = confirmAction(
                    self, "Reactivate customer?",
                    "Reactivate {}? They will appear in the customer list again and can "
                    "receive new quotes.".format(strName))

            if not blnConfirmed:
                return
            customer_service.setCustomerStatus(self.strCustomerId, strNewStatus)
        except CrmError as objError:
            showErrorDialog(self, "Could not change status", objError.strMessage)
            return

        # Rebuild this screen with the new status (without adding a Back step).
        self.objApp.replaceView("customerDetail", strCustomerId=self.strCustomerId)
        self.objApp.showMessage("{} is now {}.".format(strName, strNewStatus), "success")

    def handleAddNoteClick(self):
        # Ignore clicks during the short cool-down after a successful save.
        if self.blnNoteButtonLocked:
            return
        for objField in (self.objEmployeeName, self.objNoteCategory, self.objNoteText):
            objField.clearError()
        dctInput = {
            "employee_name": self.objEmployeeName.getValue(),
            "note_category": self.objNoteCategory.getValue(),
            "note_text": self.objNoteText.getValue(),
        }
        dctFieldsByKey = {
            "employee_name": self.objEmployeeName,
            "note_category": self.objNoteCategory,
            "note_text": self.objNoteText,
        }
        try:
            note_service.addNote(self.strCustomerId, dctInput)
            lstNotes = note_service.listNotes(self.strCustomerId)
        except ValidationError as objError:
            for strKey, strMessage in objError.dctFieldErrors.items():
                dctFieldsByKey[strKey].setError(strMessage)
            showErrorDialog(self, "Please check the note", objError.strMessage)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not add note", objError.strMessage)
            return

        # Success: clear only the note text (the same employee often adds several
        # notes in a row), refresh the list, and confirm with a banner.
        self.lockAddNoteButton()
        self.objApp.strLastEmployeeName = validators.cleanText(dctInput["employee_name"])
        self.objNoteText.setValue("")
        self.showNotes(lstNotes)
        self.objApp.showMessage("Note added.", "success")

    def lockAddNoteButton(self, intMilliseconds=800):
        """
        Disable "Add Note" briefly after a save. A double-click sends two clicks;
        without this, the second click would find the (now empty) note box and
        show a confusing "Note is required" message.
        """
        self.blnNoteButtonLocked = True
        self.btnAddNote.configure(state="disabled")
        self.strUnlockAfterId = self.after(intMilliseconds, self.unlockAddNoteButton)

    def unlockAddNoteButton(self):
        self.strUnlockAfterId = None
        self.blnNoteButtonLocked = False
        self.btnAddNote.configure(state="normal")

    def destroy(self):
        # Cancel a pending unlock so it never runs on a screen that has closed.
        if self.strUnlockAfterId:
            self.after_cancel(self.strUnlockAfterId)
            self.strUnlockAfterId = None
        super().destroy()
