"""
quote_detail_view.py — One quote: its details and the Accept / Decline decision.

    showView("quoteDetail", strQuoteId="...")

Pending quotes show:
  * Edit Quote button
  * a Decision panel: Employee Name + "Accept Quote" + "Decline Quote"
      - Accept asks for confirmation, then creates the linked order in one
        step (quote_service.acceptQuote). Blocked if the customer is Inactive.
      - Decline asks for confirmation; declined quotes are final.
Accepted quotes show the order that was created. Declined quotes explain that
the decision is final. Nothing can be deleted.
"""

import customtkinter as ctk

from gui import theme
from gui.widgets import (LabeledEntry, StatusBadge, confirmAction, createButton, showErrorDialog)
from logic import quote_service
from logic.errors import CrmError, ValidationError
from validation import validators


class QuoteDetailView(ctk.CTkFrame):

    def __init__(self, objMaster, objApp, strQuoteId):
        super().__init__(objMaster, fg_color="transparent")
        self.objApp = objApp
        self.strQuoteId = strQuoteId
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.dctQuote = quote_service.getQuote(strQuoteId)
        self.dctOrder = quote_service.getOrderForQuote(strQuoteId)
        self.blnIsPending = self.dctQuote["quote_status"] == "Pending"

        self.buildHeader()
        self.buildBody()
        self.buildDecisionBar()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildHeader(self):
        frmHeader = ctk.CTkFrame(self, fg_color="transparent")
        frmHeader.grid(row=0, column=0, sticky="ew", padx=theme.intPadOuter,
                       pady=(theme.intPadOuter, theme.intPadInner))
        frmHeader.grid_columnconfigure(2, weight=1)
        createButton(frmHeader, "← Back", self.handleBackClick, strStyle="secondary",
                     intWidth=90).grid(row=0, column=0, padx=(0, 16))
        ctk.CTkLabel(frmHeader, text="Quote " + self.dctQuote["quote_number"], font=theme.tplFontTitle,
                     text_color=theme.strColorText).grid(row=0, column=1, sticky="w")
        StatusBadge(frmHeader, self.dctQuote["quote_status"]).grid(row=0, column=2, sticky="w", padx=12)
        createButton(frmHeader, "Open Customer", self.handleOpenCustomerClick, strStyle="secondary",
                     intWidth=150).grid(row=0, column=3, padx=(0, 10))
        if self.blnIsPending:
            self.btnEditQuote = createButton(frmHeader, "Edit Quote", self.handleEditClick, intWidth=130)
            self.btnEditQuote.grid(row=0, column=4)

    def buildBody(self):
        """Scrollable details so nothing is cut off on smaller screens."""
        frmBody = ctk.CTkScrollableFrame(self, fg_color=theme.strColorPanel,
                                         corner_radius=theme.intCornerRadius)
        frmBody.grid(row=1, column=0, sticky="nsew", padx=theme.intPadOuter)
        frmBody.grid_columnconfigure((0, 1, 2), weight=1, uniform="quoteDetail")
        dctQuote = self.dctQuote

        lstItems = [
            ("Customer", quote_service.formatQuoteCustomer(dctQuote)),
            ("Project Name", dctQuote["project_name"]),
            ("Service Type", dctQuote["service_type"]),
            ("Quote Amount", validators.formatCentsAsCurrency(dctQuote["quote_amount_cents"])),
            ("Quote Date", validators.formatIsoDateForDisplay(dctQuote["quote_date"])),
            ("Est. Completion", validators.formatIsoDateForDisplay(dctQuote["estimated_completion_date"])),
            ("Created", validators.formatTimestampForDisplay(dctQuote["date_created"])),
            ("Decision Date", validators.formatTimestampForDisplay(dctQuote["decision_date"]) or "—"),
            ("Customer Status", dctQuote["customer_status"]),
        ]
        for intIndex, (strLabel, strValue) in enumerate(lstItems):
            intRow, intColumn = divmod(intIndex, 3)
            self.addField(frmBody, strLabel, strValue, intRow, intColumn)

        self.addParagraph(frmBody, "Project Description", dctQuote["project_description"], 3)
        self.addParagraph(frmBody, "Internal Notes", dctQuote["internal_notes"] or "—", 4)

    def addField(self, frmParent, strLabel, strValue, intRow, intColumn):
        frmItem = ctk.CTkFrame(frmParent, fg_color="transparent")
        frmItem.grid(row=intRow, column=intColumn, sticky="nw", padx=20, pady=(14, 2))
        ctk.CTkLabel(frmItem, text=strLabel.upper(), font=theme.tplFontSmallBold,
                     text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
        ctk.CTkLabel(frmItem, text=strValue, font=theme.tplFontBody, text_color=theme.strColorText,
                     anchor="w", justify="left", wraplength=320).pack(anchor="w")

    def addParagraph(self, frmParent, strLabel, strValue, intRow):
        frmItem = ctk.CTkFrame(frmParent, fg_color="transparent")
        frmItem.grid(row=intRow, column=0, columnspan=3, sticky="ew", padx=20, pady=(14, 4))
        ctk.CTkLabel(frmItem, text=strLabel.upper(), font=theme.tplFontSmallBold,
                     text_color=theme.strColorTextFaint, anchor="w").pack(anchor="w")
        ctk.CTkLabel(frmItem, text=strValue, font=theme.tplFontBody, text_color=theme.strColorText,
                     anchor="w", justify="left", wraplength=980).pack(anchor="w")

    def buildDecisionBar(self):
        """Bottom panel: decision controls (Pending) or the outcome (Accepted/Declined)."""
        frmBar = ctk.CTkFrame(self, fg_color=theme.strColorSidebar, corner_radius=theme.intCornerRadius)
        frmBar.grid(row=2, column=0, sticky="ew", padx=theme.intPadOuter, pady=theme.intPadInner)
        frmBar.grid_columnconfigure(1, weight=1)

        if self.blnIsPending:
            ctk.CTkLabel(frmBar, text="Decision", font=theme.tplFontSection,
                         text_color=theme.strColorText).grid(row=0, column=0, padx=16, pady=(12, 0), sticky="w")
            if self.dctQuote["customer_status"] != "Active":
                strHelp = ("This customer is Inactive. Reactivate them (Open Customer) "
                           "before accepting this quote.")
                strHelpColor = "#FDE68A"
            else:
                strHelp = "Accepting creates a linked order automatically. Both decisions are final."
                strHelpColor = theme.strColorTextFaint
            ctk.CTkLabel(frmBar, text=strHelp, font=theme.tplFontSmall, text_color=strHelpColor,
                         anchor="w").grid(row=1, column=0, columnspan=2, padx=16, sticky="w")
            self.objEmployeeName = LabeledEntry(frmBar, "Your Name (recorded on the order)",
                                                blnRequired=True)
            self.objEmployeeName.grid(row=0, column=2, rowspan=2, padx=(16, 12), pady=10, sticky="e")
            self.objEmployeeName.entInput.configure(width=260)
            if getattr(self.objApp, "strLastEmployeeName", ""):
                self.objEmployeeName.setValue(self.objApp.strLastEmployeeName)
            self.btnDecline = createButton(frmBar, "Decline Quote", self.handleDeclineClick,
                                           strStyle="danger", intWidth=150)
            self.btnDecline.grid(row=0, column=3, rowspan=2, padx=(0, 10), pady=10)
            self.btnAccept = createButton(frmBar, "Accept Quote", self.handleAcceptClick, intWidth=150)
            self.btnAccept.grid(row=0, column=4, rowspan=2, padx=(0, 16), pady=10)
        elif self.dctQuote["quote_status"] == "Accepted":
            strText = "Accepted on {}.".format(
                validators.formatTimestampForDisplay(self.dctQuote["decision_date"]))
            if self.dctOrder:
                strText += "  Order {} was created (status: {}).".format(
                    self.dctOrder["order_number"], self.dctOrder["order_status"])
            ctk.CTkLabel(frmBar, text=strText, font=theme.tplFontBodyBold, text_color="#BBF7D0",
                         anchor="w").grid(row=0, column=0, columnspan=2, padx=16, pady=14, sticky="w")
            if self.dctOrder:
                self.btnOpenOrder = createButton(frmBar, "Open Order", self.handleOpenOrderClick, intWidth=140)
                self.btnOpenOrder.grid(row=0, column=2, padx=16, pady=10, sticky="e")
        else:
            ctk.CTkLabel(frmBar, text="Declined on {}. Declined quotes are final — create a new quote "
                                      "to revisit this work.".format(
                                          validators.formatTimestampForDisplay(self.dctQuote["decision_date"])),
                         font=theme.tplFontBodyBold, text_color="#FECACA", anchor="w").grid(
                row=0, column=0, columnspan=2, padx=16, pady=14, sticky="w")

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def handleBackClick(self):
        self.objApp.goBack(strFallbackView="quotes")

    def handleOpenCustomerClick(self):
        self.objApp.showView("customerDetail", strCustomerId=self.dctQuote["customer_id"])

    def handleOpenOrderClick(self):
        self.objApp.showView("orderDetail", strOrderId=self.dctOrder["order_id"])

    def handleEditClick(self):
        self.objApp.showView("quoteForm", strQuoteId=self.strQuoteId)

    def handleAcceptClick(self):
        self.objEmployeeName.clearError()
        strEmployee = self.objEmployeeName.getValue().strip()
        if not strEmployee:
            self.objEmployeeName.setError("Enter your name to accept the quote.")
            showErrorDialog(self, "Name required",
                            "Please enter your name. It is recorded on the new order's history.")
            return
        strMessage = ("Accept quote {} for {}?\n\nProject: {}\nAmount: {}\n\n"
                      "This creates a new order automatically. Accepted quotes can no longer be "
                      "edited.").format(
            self.dctQuote["quote_number"], quote_service.formatQuoteCustomer(self.dctQuote),
            self.dctQuote["project_name"],
            validators.formatCentsAsCurrency(self.dctQuote["quote_amount_cents"]))
        if not confirmAction(self, "Accept quote?", strMessage):
            return
        try:
            strOrderId, strOrderNumber = quote_service.acceptQuote(self.strQuoteId, strEmployee)
        except ValidationError as objError:
            self.objEmployeeName.setError(objError.dctFieldErrors.get("employee_name", ""))
            showErrorDialog(self, "Could not accept quote", objError.strMessage)
            return
        except CrmError as objError:
            showErrorDialog(self, "Could not accept quote", objError.strMessage)
            return
        self.objApp.strLastEmployeeName = strEmployee     # pre-fill it next time
        self.objApp.replaceView("quoteDetail", strQuoteId=self.strQuoteId)
        self.objApp.showMessage("Quote {} accepted. Order {} was created.".format(
            self.dctQuote["quote_number"], strOrderNumber))

    def handleDeclineClick(self):
        if not confirmAction(self, "Decline quote?",
                             "Decline quote {} for {}?\n\nDeclined quotes are final and cannot be "
                             "accepted or edited later.".format(
                                 self.dctQuote["quote_number"],
                                 quote_service.formatQuoteCustomer(self.dctQuote)),
                             blnIsWarning=True):
            return
        try:
            quote_service.declineQuote(self.strQuoteId)
        except CrmError as objError:
            showErrorDialog(self, "Could not decline quote", objError.strMessage)
            return
        self.objApp.replaceView("quoteDetail", strQuoteId=self.strQuoteId)
        self.objApp.showMessage("Quote {} declined.".format(self.dctQuote["quote_number"]), "info")
