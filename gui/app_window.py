"""
app_window.py — The single main window of the SwollenHippo CRM.

Layout:
    ┌──────────────┬───────────────────────────────────────┐
    │  Sidebar     │  Message banner (hidden until needed) │
    │  (logo +     ├───────────────────────────────────────┤
    │  navigation) │  Current screen ("view")              │
    └──────────────┴───────────────────────────────────────┘

How navigation works:
    showView("customerDetail", strCustomerId="...") destroys the current
    screen and builds the requested one inside the content area. Every screen
    reloads its data from the database when it is built, so information is
    always current. goBack() returns to the previous screen.

Safety net:
    report_callback_exception() catches ANY unexpected error raised by a
    button click or other event, logs the details, and shows a friendly
    message, so the application never crashes on a bad click.
"""

import logging
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

from gui import brand_assets, theme
from gui.views.customer_detail_view import CustomerDetailView
from gui.views.customer_form_view import CustomerFormView
from gui.views.customer_list_view import CustomerListView
from gui.views.dashboard_view import DashboardView
from gui.views.order_detail_view import OrderDetailView
from gui.views.order_list_view import OrderListView
from gui.views.quote_detail_view import QuoteDetailView
from gui.views.quote_form_view import QuoteFormView
from gui.views.quote_list_view import QuoteListView
from gui.views.shipping_form_view import ShippingFormView
from gui.views.shipping_list_view import ShippingListView
from gui.widgets import MessageBanner, PlaceholderView, showErrorDialog
from logic.errors import CrmError

objLogger = logging.getLogger(__name__)


class AppWindow(ctk.CTk):
    """The main application window: sidebar navigation + swappable content area."""

    # Sidebar buttons: (section key, button text, view to open).
    tplNavItems = (
        ("dashboard", "Dashboard", "dashboard"),
        ("customers", "Customers", "customers"),
        ("quotes", "Quotes", "quotes"),
        ("orders", "Orders", "orders"),
        ("shipping", "Shipping", "shipping"),
    )

    # Which sidebar section each view belongs to (for highlighting).
    dctViewSections = {
        "dashboard": "dashboard",
        "customers": "customers",
        "customerDetail": "customers",
        "customerForm": "customers",
        "quotes": "quotes",
        "quoteForm": "quotes",
        "quoteDetail": "quotes",
        "orders": "orders",
        "orderDetail": "orders",
        "shipping": "shipping",
        "shippingForm": "shipping",
    }

    def __init__(self):
        theme.applyGlobalTheme()
        super().__init__()

        self.title("SwollenHippo Industries CRM")
        self.geometry(theme.strDefaultGeometry)
        self.minsize(theme.intMinWindowWidth, theme.intMinWindowHeight)
        self.configure(fg_color=theme.strColorBackground)
        theme.applyTreeviewStyle(self)
        brand_assets.setWindowIcon(self)

        # Column 0 = sidebar (fixed width), column 1 = content (stretches).
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.frmCurrentView = None
        self.strCurrentViewName = None
        self.dctCurrentParams = {}
        self.lstViewHistory = []          # stack of (view name, params) for "Back"
        # The last employee name typed for a quote/order action, used to pre-fill
        # the "Your Name" box during this session (never saved to disk).
        self.strLastEmployeeName = ""
        self.dctNavButtons = {}

        self.enableMouseWheelOnNewerLinuxTk()

        self.imgSidebarLogo = brand_assets.loadLogoImage(56)

        self.buildSidebar()
        self.buildContentArea()
        self.showView("dashboard", blnAddToHistory=False)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def buildSidebar(self):
        """Create the navy sidebar with the logo, company name, and nav buttons."""
        self.frmSidebar = ctk.CTkFrame(self, width=theme.intSidebarWidth, corner_radius=0,
                                       fg_color=theme.strColorSidebar)
        self.frmSidebar.grid(row=0, column=0, sticky="nsw")
        self.frmSidebar.grid_propagate(False)      # keep the fixed width
        self.frmSidebar.grid_columnconfigure(0, weight=1)

        # Brand block: logo image (or a text fallback) + company name.
        frmBrand = ctk.CTkFrame(self.frmSidebar, fg_color="transparent")
        frmBrand.grid(row=0, column=0, sticky="ew", padx=18, pady=(24, 28))
        if self.imgSidebarLogo is not None:
            ctk.CTkLabel(frmBrand, text="", image=self.imgSidebarLogo).grid(
                row=0, column=0, rowspan=2, padx=(0, 10))
        else:
            ctk.CTkLabel(frmBrand, text="SH", font=theme.tplFontTitle,
                         text_color=theme.strColorAccent).grid(row=0, column=0, rowspan=2,
                                                               padx=(0, 10))
        ctk.CTkLabel(frmBrand, text="SwollenHippo", font=theme.tplFontBrand,
                     text_color=theme.strColorText, anchor="w").grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(frmBrand, text="Industries CRM", font=theme.tplFontSmall,
                     text_color=theme.strColorHighlight, anchor="w").grid(row=1, column=1,
                                                                          sticky="w")

        # Navigation buttons. "lambda strView=strView:" captures each button's
        # own view name; without it every button would open the last view.
        for intIndex, (strSection, strText, strView) in enumerate(self.tplNavItems, start=1):
            btnNav = ctk.CTkButton(
                self.frmSidebar, text="   " + strText, anchor="w", height=42,
                corner_radius=theme.intCornerRadius, font=theme.tplFontNav,
                fg_color="transparent", hover_color=theme.strColorBorder,
                text_color=theme.strColorTextMuted,
                command=lambda strView=strView: self.navigateFromSidebar(strView),
            )
            btnNav.grid(row=intIndex, column=0, sticky="ew", padx=14, pady=3)
            self.dctNavButtons[strSection] = btnNav

        # Push the footer to the bottom of the sidebar.
        self.frmSidebar.grid_rowconfigure(len(self.tplNavItems) + 1, weight=1)
        ctk.CTkLabel(self.frmSidebar, text="Cookeville, Tennessee", font=theme.tplFontSmall,
                     text_color=theme.strColorTextFaint).grid(
            row=len(self.tplNavItems) + 2, column=0, pady=(0, 16))

    def buildContentArea(self):
        """Create the right-hand area: message banner on top, current view below."""
        self.frmContentArea = ctk.CTkFrame(self, corner_radius=0,
                                           fg_color=theme.strColorBackground)
        self.frmContentArea.grid(row=0, column=1, sticky="nsew")
        self.frmContentArea.grid_columnconfigure(0, weight=1)
        self.frmContentArea.grid_rowconfigure(1, weight=1)

        self.objBanner = MessageBanner(self.frmContentArea)
        self.objBanner.grid(row=0, column=0, sticky="ew",
                            padx=theme.intPadOuter, pady=(theme.intPadInner, 0))
        self.objBanner.hideMessage()

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def createView(self, strViewName, dctParams):
        """Build and return the frame for a view name."""
        if strViewName == "customers":
            return CustomerListView(self.frmContentArea, self, **dctParams)
        if strViewName == "customerDetail":
            return CustomerDetailView(self.frmContentArea, self, **dctParams)
        if strViewName == "customerForm":
            return CustomerFormView(self.frmContentArea, self, **dctParams)
        if strViewName == "quotes":
            return QuoteListView(self.frmContentArea, self, **dctParams)
        if strViewName == "quoteForm":
            return QuoteFormView(self.frmContentArea, self, **dctParams)
        if strViewName == "quoteDetail":
            return QuoteDetailView(self.frmContentArea, self, **dctParams)
        if strViewName == "orders":
            return OrderListView(self.frmContentArea, self, **dctParams)
        if strViewName == "orderDetail":
            return OrderDetailView(self.frmContentArea, self, **dctParams)
        if strViewName == "shipping":
            return ShippingListView(self.frmContentArea, self, **dctParams)
        if strViewName == "shippingForm":
            return ShippingFormView(self.frmContentArea, self, **dctParams)
        if strViewName == "dashboard":
            return DashboardView(self.frmContentArea, self, **dctParams)
        # Unknown view name (should not happen): show a tidy placeholder.
        return PlaceholderView(
            self.frmContentArea, self, strTitle="Coming Soon",
            strMessage="This section is being built and will be available in a later build.")

    def showView(self, strViewName, blnAddToHistory=True, **dctParams):
        """Replace the current screen with strViewName (extra keyword values go to the view)."""
        try:
            frmNewView = self.createView(strViewName, dctParams)
        except CrmError as objError:
            # An expected problem (e.g. the customer no longer exists). The
            # service already logged anything technical; just explain it.
            showErrorDialog(self, "Could not open screen", objError.strMessage)
            return
        except Exception:
            # Unexpected: keep the current screen, explain, and log the details.
            objLogger.exception("Could not open the %s screen", strViewName)
            showErrorDialog(self, "Could not open screen",
                            "This screen could not be opened. Details were saved to "
                            "data/crm_errors.log.")
            return

        if blnAddToHistory and self.strCurrentViewName is not None:
            self.lstViewHistory.append((self.strCurrentViewName, self.dctCurrentParams))
        if self.frmCurrentView is not None:
            self.frmCurrentView.destroy()

        self.frmCurrentView = frmNewView
        self.strCurrentViewName = strViewName
        self.dctCurrentParams = dctParams
        self.frmCurrentView.grid(row=1, column=0, sticky="nsew")
        self.highlightNavButton(self.dctViewSections.get(strViewName, strViewName))

    def navigateFromSidebar(self, strViewName):
        """Sidebar clicks start a fresh trail, so "Back" doesn't jump between sections."""
        self.lstViewHistory.clear()
        self.objBanner.hideMessage()
        self.showView(strViewName, blnAddToHistory=False)

    def goBack(self, strFallbackView="dashboard"):
        """Return to the previous screen (or the fallback if there is none)."""
        if self.lstViewHistory:
            strViewName, dctParams = self.lstViewHistory.pop()
            self.showView(strViewName, blnAddToHistory=False, **dctParams)
        else:
            self.showView(strFallbackView, blnAddToHistory=False)

    def replaceView(self, strViewName, **dctParams):
        """Open a view WITHOUT adding the current one to history (e.g. after saving a form)."""
        self.showView(strViewName, blnAddToHistory=False, **dctParams)

    def highlightNavButton(self, strActiveSection):
        for strSection, btnNav in self.dctNavButtons.items():
            if strSection == strActiveSection:
                btnNav.configure(fg_color=theme.strColorNavActive, text_color=theme.strColorText)
            else:
                btnNav.configure(fg_color="transparent", text_color=theme.strColorTextMuted)

    def showMessage(self, strText, strKind="success"):
        """Show a banner message at the top of the content area."""
        self.objBanner.showMessage(strText, strKind)

    # ------------------------------------------------------------------
    # Mouse-wheel compatibility (Linux + Tk 8.7 or newer)
    # ------------------------------------------------------------------

    def enableMouseWheelOnNewerLinuxTk(self):
        """
        On Linux, Tk 8.6 reports wheel scrolling as Button-4/Button-5 clicks,
        which is what CustomTkinter's scrollable panels listen for. Tk 8.7/9
        reports it as a <MouseWheel> event instead, so those panels would not
        scroll. On those versions only, we listen for <MouseWheel> ourselves.
        (Windows, macOS, and Linux with Tk 8.6 are unaffected.)
        """
        if sys.platform.startswith("linux") and float(tk.TkVersion) >= 8.7:
            self.bind_all("<MouseWheel>", self.handleLinuxMouseWheel, add="+")

    def handleLinuxMouseWheel(self, objEvent):
        objWidget = objEvent.widget
        if isinstance(objWidget, str):              # internal Tk widget: look it up
            try:
                objWidget = self.nametowidget(objWidget)
            except (KeyError, tk.TclError):
                return
        # Tables and multi-line text boxes scroll themselves when they have more
        # rows/lines than fit. If they DON'T (e.g. a short list), the wheel
        # scrolls the surrounding form instead, so the form never feels stuck.
        if isinstance(objWidget, (tk.Text, ttk.Treeview)) and objWidget.yview() != (0.0, 1.0):
            return
        # Walk up from the widget under the mouse to the nearest scrollable panel.
        objCurrent = objWidget
        while objCurrent is not None:
            if isinstance(objCurrent, ctk.CTkScrollableFrame):
                objCanvas = objCurrent._parent_canvas    # the canvas that does the scrolling
                if objCanvas.yview() != (0.0, 1.0):      # only if there is something to scroll
                    objCanvas.yview_scroll(-1 if objEvent.delta > 0 else 1, "units")
                return
            objCurrent = getattr(objCurrent, "master", None)

    # ------------------------------------------------------------------
    # Global safety net
    # ------------------------------------------------------------------

    def report_callback_exception(self, objExcType, objExcValue, objTraceback):
        """
        Tkinter calls this when an event handler raises an error nobody caught.
        We log the technical details and show a calm message instead of crashing.
        """
        objLogger.error("Unexpected error in a screen action",
                        exc_info=(objExcType, objExcValue, objTraceback))
        messagebox.showerror(
            "Something went wrong",
            "An unexpected problem occurred, but your saved data is safe.\n\n"
            "Please try again. Technical details were saved to data/crm_errors.log.",
            parent=self)
