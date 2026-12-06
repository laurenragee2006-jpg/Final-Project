"""
widgets.py — Reusable building blocks shared by every screen.

Using these instead of raw CustomTkinter widgets keeps labels, spacing,
colors, and error display identical on every form.

    LabeledEntry      label + text box + inline error message
    LabeledDropdown   label + dropdown (fixed choices) + inline error message
    LabeledComboBox   label + dropdown you can also type in (used for State)
    LabeledTextBox    label + multi-line text box + inline error message
    DataTable         styled ttk.Treeview with scrollbar and an empty-state message
    StatusBadge       colored "pill" showing a status such as Active
    MessageBanner     green/red/blue message strip at the top of the screen
    PlaceholderView   simple screen for sections built in later phases
    createButton      buttons in the three approved styles (primary/secondary/danger)
    confirmAction, showErrorDialog, showInfoDialog   standard pop-up dialogs
"""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

import customtkinter as ctk

from gui import theme


# ---------------------------------------------------------------------------
# Buttons
# ---------------------------------------------------------------------------

def createButton(objMaster, strText, objCommand, strStyle="primary", intWidth=140):
    """
    Create a button in one of three styles:
        "primary"   blue  - the main action on a screen (Save, Add)
        "secondary" gray  - safe actions (Cancel, Back, Clear)
        "danger"    red   - actions that need care (Deactivate)
    """
    dctStyles = {
        "primary": (theme.strColorAccent, theme.strColorAccentHover),
        "secondary": (theme.strColorNeutralButton, theme.strColorNeutralHover),
        "danger": (theme.strColorDanger, theme.strColorDangerHover),
    }
    strColor, strHover = dctStyles.get(strStyle, dctStyles["primary"])
    return ctk.CTkButton(
        objMaster, text=strText, command=objCommand, width=intWidth,
        height=theme.intButtonHeight, corner_radius=theme.intCornerRadius,
        fg_color=strColor, hover_color=strHover, text_color=theme.strColorText,
        font=theme.tplFontBodyBold,
    )


# ---------------------------------------------------------------------------
# Labeled form fields
# ---------------------------------------------------------------------------

class LabeledField(ctk.CTkFrame):
    """
    Shared base for labeled inputs: a label on top, the input in the middle,
    and a small red error line underneath (empty until setError() is called).
    """

    def __init__(self, objMaster, strLabel, blnRequired=False, strHint=""):
        super().__init__(objMaster, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self.strLabel = strLabel

        # A red asterisk marks required fields.
        strLabelText = strLabel + (" *" if blnRequired else "")
        self.lblFieldLabel = ctk.CTkLabel(self, text=strLabelText, font=theme.tplFontSmallBold,
                                          text_color=theme.strColorTextMuted, anchor="w")
        self.lblFieldLabel.grid(row=0, column=0, sticky="w")

        # Optional hint shows the expected format, e.g. "(931) 555-0123".
        if strHint:
            self.lblHint = ctk.CTkLabel(self, text=strHint, font=theme.tplFontSmall,
                                        text_color=theme.strColorTextFaint, anchor="e")
            self.lblHint.grid(row=0, column=0, sticky="e")

        self.lblError = ctk.CTkLabel(self, text="", font=theme.tplFontSmall,
                                     text_color="#FCA5A5", anchor="w", justify="left",
                                     wraplength=380)
        self.lblError.grid(row=2, column=0, sticky="w")
        self.lblError.grid_remove()          # hidden until there is an error

    def setRequired(self, blnRequired):
        """Add or remove the * on the label (e.g. Company is required for Business)."""
        self.lblFieldLabel.configure(text=self.strLabel + (" *" if blnRequired else ""))

    def setError(self, strMessage):
        """Show a red message under the field and outline it in red."""
        self.lblError.configure(text=strMessage)
        self.lblError.grid()
        self.setBorderColor(theme.strColorDanger)

    def clearError(self):
        """Hide the error message and restore the normal outline."""
        self.lblError.configure(text="")
        self.lblError.grid_remove()
        self.setBorderColor(theme.strColorBorder)

    def handleUserEdit(self, objEvent=None):
        """Called when the employee types or picks a value: remove a stale error."""
        if self.lblError.cget("text"):
            self.clearError()

    def setBorderColor(self, strColor):
        """Overridden by subclasses whose input widget supports a border color."""


class LabeledEntry(LabeledField):
    """A single-line text box with a label."""

    def __init__(self, objMaster, strLabel, blnRequired=False, strHint="", strPlaceholder=""):
        super().__init__(objMaster, strLabel, blnRequired, strHint)
        self.entInput = ctk.CTkEntry(
            self, height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, border_color=theme.strColorBorder,
            text_color=theme.strColorText, placeholder_text=strPlaceholder or None,
            placeholder_text_color=theme.strColorTextFaint,
        )
        self.entInput.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        # As soon as the employee edits the box, its old red error disappears.
        self.entInput.bind("<KeyRelease>", self.handleUserEdit, add="+")

    def getValue(self):
        return self.entInput.get()

    def setValue(self, strValue):
        self.entInput.delete(0, tk.END)
        if strValue:
            self.entInput.insert(0, strValue)

    def setBorderColor(self, strColor):
        self.entInput.configure(border_color=strColor)


class LabeledDropdown(LabeledField):
    """A dropdown limited to fixed choices (employees cannot type a wrong value)."""

    def __init__(self, objMaster, strLabel, tplValues, blnRequired=False, strHint="",
                 objOnChange=None):
        super().__init__(objMaster, strLabel, blnRequired, strHint)
        self.cmbInput = ctk.CTkOptionMenu(
            self, values=list(tplValues), height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, button_color=theme.strColorAccent,
            button_hover_color=theme.strColorAccentHover, text_color=theme.strColorText,
            dropdown_font=theme.tplFontBody, dynamic_resizing=False,
            command=self.handleChoiceChange,
        )
        self.cmbInput.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        self.objOnChange = objOnChange

    def handleChoiceChange(self, strValue):
        """A new choice clears the old error, then runs the screen's own handler (if any)."""
        self.clearError()
        if self.objOnChange:
            self.objOnChange(strValue)

    def getValue(self):
        return self.cmbInput.get()

    def setValue(self, strValue):
        self.cmbInput.set(strValue)


class LabeledComboBox(LabeledField):
    """
    A dropdown that also accepts typing. Used for State: the list of 51
    choices is long, so employees can simply type "TN". The validator
    still checks that the typed value is a real state code.
    """

    def __init__(self, objMaster, strLabel, tplValues, blnRequired=False, strHint=""):
        super().__init__(objMaster, strLabel, blnRequired, strHint)
        self.cmbInput = ctk.CTkComboBox(
            self, values=list(tplValues), height=theme.intInputHeight, font=theme.tplFontBody,
            fg_color=theme.strColorInput, border_color=theme.strColorBorder,
            button_color=theme.strColorAccent, button_hover_color=theme.strColorAccentHover,
            text_color=theme.strColorText, dropdown_font=theme.tplFontBody,
            command=self.handleUserEdit,
        )
        self.cmbInput.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        self.cmbInput.bind("<KeyRelease>", self.handleUserEdit, add="+")

    def getValue(self):
        return self.cmbInput.get()

    def setValue(self, strValue):
        self.cmbInput.set(strValue or "")

    def setBorderColor(self, strColor):
        self.cmbInput.configure(border_color=strColor)


class LabeledTextBox(LabeledField):
    """A multi-line text box with a label (for notes and descriptions)."""

    def __init__(self, objMaster, strLabel, blnRequired=False, strHint="", intHeight=120):
        super().__init__(objMaster, strLabel, blnRequired, strHint)
        self.txtInput = ctk.CTkTextbox(
            self, height=intHeight, font=theme.tplFontBody, wrap="word",
            fg_color=theme.strColorInput, border_color=theme.strColorBorder, border_width=2,
            text_color=theme.strColorText,
        )
        self.txtInput.grid(row=1, column=0, sticky="nsew", pady=(2, 0))
        # Row 1 (the text box) absorbs extra space, and gives some up when the
        # window is short, so buttons below it are never pushed off-screen.
        self.grid_rowconfigure(1, weight=1)
        self.txtInput.bind("<KeyRelease>", self.handleUserEdit, add="+")

    def getValue(self):
        # "1.0" = line 1, character 0; "end-1c" skips the newline Tk adds at the end.
        return self.txtInput.get("1.0", "end-1c")

    def setValue(self, strValue):
        self.txtInput.delete("1.0", tk.END)
        if strValue:
            self.txtInput.insert("1.0", strValue)

    def setBorderColor(self, strColor):
        self.txtInput.configure(border_color=strColor)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

class DataTable(ctk.CTkFrame):
    """
    A dark-blue table built on tkinter's ttk.Treeview (CustomTkinter has no
    table widget). Shows a friendly message when there are no rows.

    lstColumns: list of (strKey, strHeading, intWidth, strAnchor) tuples.
    objOnOpen: called with the row's ID when a row is double-clicked or
                Enter is pressed (e.g. open the customer's details).
    """

    def __init__(self, objMaster, lstColumns, strEmptyMessage="No records to show.",
                 objOnOpen=None, intVisibleRows=10):
        super().__init__(objMaster, fg_color=theme.strColorPanel,
                         corner_radius=theme.intCornerRadius)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.lstColumns = lstColumns
        self.objOnOpen = objOnOpen

        tplColumnKeys = tuple(tplColumn[0] for tplColumn in lstColumns)
        self.tblTree = ttk.Treeview(self, columns=tplColumnKeys, show="headings",
                                    style="Crm.Treeview", height=intVisibleRows,
                                    selectmode="browse")
        for strKey, strHeading, intWidth, strAnchor in lstColumns:
            self.tblTree.heading(strKey, text=strHeading, anchor=strAnchor)
            self.tblTree.column(strKey, width=intWidth, minwidth=40, anchor=strAnchor,
                                stretch=False)

        # Row colors: alternating stripes, and faded text for inactive records.
        self.tblTree.tag_configure("even", background=theme.strColorPanel)
        self.tblTree.tag_configure("odd", background=theme.strColorPanelAlt)
        self.tblTree.tag_configure("muted", foreground=theme.strColorTextFaint)

        objScrollbar = ctk.CTkScrollbar(self, command=self.tblTree.yview,
                                        button_color=theme.strColorBorder,
                                        button_hover_color=theme.strColorNeutralHover)
        self.tblTree.configure(yscrollcommand=objScrollbar.set)
        self.tblTree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        objScrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 4), pady=8)

        self.lblEmpty = ctk.CTkLabel(self, text=strEmptyMessage, font=theme.tplFontBody,
                                     text_color=theme.strColorTextFaint,
                                     fg_color=theme.strColorPanel)

        # UI event bindings: double-click or Enter opens the selected row.
        self.tblTree.bind("<Double-1>", self.handleOpenEvent)
        self.tblTree.bind("<Return>", self.handleOpenEvent)
        # Whenever the table is resized, scale the columns to fit its width,
        # so no column is ever pushed out of sight on smaller screens.
        self.intTotalBaseWidth = sum(tplColumn[2] for tplColumn in lstColumns)
        self.intLastFitWidth = 0
        self.tblTree.bind("<Configure>", self.handleResize, add="+")
        # Readability: thin vertical lines between columns, and cell text
        # shortened with "…" so one column's text never runs into the next.
        # The rows last loaded are kept so they can be re-fitted on resize.
        self.objCellFont = tkfont.Font(font=theme.tplFontBody)
        self.lstDividers = []
        self.lstLoadedRows = []
        self.strLoadedIdKey = ""
        self.objLoadedIsMuted = None

    def handleResize(self, objEvent):
        """Keep every column visible: share the table's width in the original proportions."""
        intAvailable = objEvent.width - 4
        if intAvailable <= 0 or abs(intAvailable - self.intLastFitWidth) < 2:
            return
        self.intLastFitWidth = intAvailable
        fltScale = intAvailable / float(self.intTotalBaseWidth)
        for strKey, strHeading, intWidth, strAnchor in self.lstColumns:
            self.tblTree.column(strKey, width=max(50, int(intWidth * fltScale)))
        self.drawDividers()
        if self.lstLoadedRows:
            # Columns changed width: re-shorten the text to fit the new widths.
            self.loadRows(self.lstLoadedRows, self.strLoadedIdKey, self.objLoadedIsMuted)

    def drawDividers(self):
        """Draw a 1-pixel line at the right edge of every column except the last."""
        for frmLine in self.lstDividers:
            frmLine.destroy()
        self.lstDividers = []
        intX = 0
        for tplColumn in self.lstColumns[:-1]:
            intX += int(self.tblTree.column(tplColumn[0], "width"))
            frmLine = tk.Frame(self.tblTree, width=1, bg=theme.strColorBorder, highlightthickness=0)
            frmLine.place(x=intX, y=0, relheight=1)
            self.lstDividers.append(frmLine)

    def fitText(self, strText, intWidth):
        """Return strText, shortened with "…" if it is wider than the column (minus padding)."""
        strText = str(strText)
        intRoom = intWidth - 16
        if self.objCellFont.measure(strText) <= intRoom:
            return strText
        while strText and self.objCellFont.measure(strText + "…") > intRoom:
            strText = strText[:-1]
        return strText.rstrip() + "…"

    def loadRows(self, lstRows, strIdKey, objIsMuted=None):
        """
        Replace the table contents.
        lstRows: list of dictionaries; each needs a value for every column key.
        strIdKey: which dictionary key holds the unique ID (used as the row ID).
        objIsMuted: optional function(dctRow) -> True to show the row in faded text.
        """
        self.lstLoadedRows, self.strLoadedIdKey, self.objLoadedIsMuted = lstRows, strIdKey, objIsMuted
        self.tblTree.delete(*self.tblTree.get_children())
        for intIndex, dctRow in enumerate(lstRows):
            tplValues = tuple(self.fitText(dctRow.get(tplColumn[0], "") or "",
                                           int(self.tblTree.column(tplColumn[0], "width")))
                              for tplColumn in self.lstColumns)
            lstTags = ["odd" if intIndex % 2 else "even"]
            if objIsMuted and objIsMuted(dctRow):
                lstTags.append("muted")
            self.tblTree.insert("", tk.END, iid=dctRow[strIdKey], values=tplValues,
                                tags=tuple(lstTags))

        # Show the "no records" message only when the table is empty.
        if lstRows:
            self.lblEmpty.place_forget()
        else:
            self.lblEmpty.place(relx=0.5, rely=0.5, anchor="center")

    def getSelectedId(self):
        """Return the ID of the selected row, or None if nothing is selected."""
        tplSelection = self.tblTree.selection()
        return tplSelection[0] if tplSelection else None

    def handleOpenEvent(self, objEvent=None):
        strRowId = self.getSelectedId()
        if strRowId and self.objOnOpen:
            self.objOnOpen(strRowId)


# ---------------------------------------------------------------------------
# Status badge and message banner
# ---------------------------------------------------------------------------

class StatusBadge(ctk.CTkLabel):
    """A small colored pill showing a status (colors from theme.dctBadgeColors)."""

    def __init__(self, objMaster, strStatus):
        super().__init__(objMaster, text="", font=theme.tplFontSmallBold,
                         corner_radius=12, height=26, padx=12)
        self.setStatus(strStatus)

    def setStatus(self, strStatus):
        strBackground, strText = theme.dctBadgeColors.get(
            strStatus, (theme.strColorBorder, theme.strColorText))
        self.configure(text=strStatus, fg_color=strBackground, text_color=strText)


class MessageBanner(ctk.CTkFrame):
    """
    A colored strip at the top of the content area for success and info
    messages (e.g. "Customer saved."). It hides itself after a few seconds.
    """

    dctKindColors = {
        "success": ("#14532D", "#DCFCE7"),
        "error": ("#7F1D1D", "#FEE2E2"),
        "info": ("#1E3A8A", "#DBEAFE"),
        "warning": ("#78350F", "#FEF3C7"),
    }

    def __init__(self, objMaster):
        super().__init__(objMaster, corner_radius=theme.intCornerRadius, height=40)
        self.grid_columnconfigure(0, weight=1)
        self.lblMessage = ctk.CTkLabel(self, text="", font=theme.tplFontBodyBold, anchor="w")
        self.lblMessage.grid(row=0, column=0, sticky="ew", padx=14, pady=8)
        self.btnClose = ctk.CTkButton(self, text="✕", width=30, height=26,
                                      fg_color="transparent", hover_color=theme.strColorBorder,
                                      command=self.hideMessage)
        self.btnClose.grid(row=0, column=1, padx=8)
        self.strAfterId = None

    def showMessage(self, strText, strKind="success", intSeconds=6):
        strBackground, strTextColor = self.dctKindColors.get(strKind, self.dctKindColors["info"])
        self.configure(fg_color=strBackground)
        self.lblMessage.configure(text=strText, text_color=strTextColor, fg_color=strBackground)
        self.btnClose.configure(text_color=strTextColor)
        self.grid()
        # Cancel any earlier timer, then hide this message after intSeconds.
        if self.strAfterId:
            self.after_cancel(self.strAfterId)
        self.strAfterId = self.after(intSeconds * 1000, self.hideMessage)

    def hideMessage(self):
        self.strAfterId = None
        self.grid_remove()


# ---------------------------------------------------------------------------
# Placeholder screen for sections built in later phases
# ---------------------------------------------------------------------------

class PlaceholderView(ctk.CTkFrame):
    """A tidy "coming soon" screen so navigation works before every section exists."""

    def __init__(self, objMaster, objApp, strTitle="", strMessage="", imgLogo=None):
        super().__init__(objMaster, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        frmCenter = ctk.CTkFrame(self, fg_color=theme.strColorPanel,
                                 corner_radius=theme.intCornerRadius)
        frmCenter.grid(row=0, column=0, padx=theme.intPadOuter, pady=theme.intPadOuter)
        if imgLogo is not None:
            ctk.CTkLabel(frmCenter, text="", image=imgLogo).pack(padx=60, pady=(40, 10))
        ctk.CTkLabel(frmCenter, text=strTitle, font=theme.tplFontTitle,
                     text_color=theme.strColorText).pack(padx=60, pady=(30 if imgLogo is None else 6, 8))
        ctk.CTkLabel(frmCenter, text=strMessage, font=theme.tplFontBody,
                     text_color=theme.strColorTextMuted, wraplength=520,
                     justify="center").pack(padx=60, pady=(0, 40))


# ---------------------------------------------------------------------------
# Standard dialogs (the only pop-ups in the app)
# ---------------------------------------------------------------------------

def confirmAction(objParent, strTitle, strMessage, blnIsWarning=False):
    """Ask Yes/No before a significant action. Returns True only if the user clicks Yes."""
    return messagebox.askyesno(strTitle, strMessage, parent=objParent.winfo_toplevel(),
                               icon=messagebox.WARNING if blnIsWarning else messagebox.QUESTION)


def showErrorDialog(objParent, strTitle, strMessage):
    """Explain what went wrong and how to fix it."""
    messagebox.showerror(strTitle, strMessage, parent=objParent.winfo_toplevel())


def showInfoDialog(objParent, strTitle, strMessage):
    messagebox.showinfo(strTitle, strMessage, parent=objParent.winfo_toplevel())
