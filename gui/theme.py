"""
theme.py — The SwollenHippo Industries visual identity in one place.

Every screen imports its colors, fonts, and spacing from here, so the whole
app looks consistent and the look can be adjusted by editing one file.

Palette (approved in AGENTS.md): deep navy/slate panels, royal/steel blue
accents, off-white text, and high-contrast status badges. All text colors
below were chosen to stay readable on the dark backgrounds.
"""

from tkinter import ttk

import customtkinter as ctk

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------
strColorSidebar = "#0F172A"        # deep navy: sidebar and window edges
strColorBackground = "#1E293B"     # slate: main content area
strColorPanel = "#162033"          # cards, tables, and form panels
strColorPanelAlt = "#1A263B"       # alternate table rows
strColorInput = "#0F172A"          # text boxes and dropdowns
strColorBorder = "#334155"         # subtle outlines

strColorAccent = "#2563EB"         # royal blue: primary buttons, selection
strColorAccentHover = "#1D4ED8"    # darker blue when the mouse is over a button
strColorNavActive = "#1D4ED8"      # highlighted sidebar button

strColorText = "#F8FAFC"           # main text (off-white)
strColorTextMuted = "#CBD5E1"      # labels and secondary text (light slate)
strColorTextFaint = "#94A3B8"      # hints, placeholders, inactive rows

strColorSuccess = "#16A34A"        # green
strColorDanger = "#DC2626"         # red: errors, deactivate
strColorDangerHover = "#B91C1C"
strColorWarning = "#D97706"        # amber
strColorHighlight = "#F59E0B"      # SwollenHippo amber accent: table headings, dashboard numbers
strColorNeutralButton = "#334155"  # secondary buttons (Cancel, Back)
strColorNeutralHover = "#475569"

# Status badge colors: (background, text). Every pair has strong contrast.
dctBadgeColors = {
    "Active": ("#166534", "#DCFCE7"),
    "Inactive": ("#475569", "#F1F5F9"),
    "Pending": ("#92400E", "#FEF3C7"),
    "Accepted": ("#1E40AF", "#DBEAFE"),
    "Declined": ("#7F1D1D", "#FEE2E2"),
    "Scheduled": ("#3730A3", "#E0E7FF"),
    "In-Progress": ("#0E7490", "#CFFAFE"),
    "Ready To Ship": ("#6B21A8", "#F3E8FF"),
    "Shipped": ("#115E59", "#CCFBF1"),
    "Delivered": ("#166534", "#DCFCE7"),
    "Cancelled": ("#7F1D1D", "#FEE2E2"),
}

# ---------------------------------------------------------------------------
# Fonts (tuples work with both CustomTkinter and ttk widgets)
# ---------------------------------------------------------------------------
strFontFamily = "Roboto"  # bundled with CustomTkinter; Tk falls back if missing
tplFontTitle = (strFontFamily, 24, "bold")
tplFontSubtitle = (strFontFamily, 17, "bold")
tplFontSection = (strFontFamily, 15, "bold")
tplFontBody = (strFontFamily, 14)
tplFontBodyBold = (strFontFamily, 14, "bold")
tplFontSmall = (strFontFamily, 12)
tplFontSmallBold = (strFontFamily, 12, "bold")
tplFontBrand = (strFontFamily, 18, "bold")
tplFontNav = (strFontFamily, 15)
tplFontMetric = (strFontFamily, 34, "bold")     # big dashboard numbers

# ---------------------------------------------------------------------------
# Spacing and sizes
# ---------------------------------------------------------------------------
intPadOuter = 24        # space around each screen
intPadInner = 12        # space between widgets
intPadSmall = 6
intCornerRadius = 8
intSidebarWidth = 230
intInputHeight = 34
intButtonHeight = 36

# Window size: designed for 1366x768 screens; the minimum keeps everything
# visible on such a screen even after the taskbar and title bar take space.
strDefaultGeometry = "1366x768"
intMinWindowWidth = 1180
intMinWindowHeight = 680


def applyGlobalTheme():
    """Set CustomTkinter's dark mode and blue base theme (call before creating windows)."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")


def applyTreeviewStyle(objRoot):
    """
    Style ttk.Treeview tables to match the dark-blue theme.

    ttk widgets do not follow CustomTkinter colors automatically, so we
    create a named style ("Crm.Treeview") and every DataTable uses it.
    The "clam" base theme is used because it allows custom colors on all
    operating systems.
    """
    objStyle = ttk.Style(objRoot)
    objStyle.theme_use("clam")

    objStyle.configure(
        "Crm.Treeview",
        background=strColorPanel,
        fieldbackground=strColorPanel,
        foreground=strColorText,
        rowheight=32,
        borderwidth=0,
        font=tplFontBody,
    )
    objStyle.map(
        "Crm.Treeview",
        background=[("selected", strColorAccent)],
        foreground=[("selected", strColorText)],
    )
    objStyle.configure(
        "Crm.Treeview.Heading",
        background=strColorSidebar,
        foreground=strColorHighlight,
        relief="flat",
        borderwidth=0,
        font=tplFontSmallBold,
        padding=(8, 8),
    )
    objStyle.map(
        "Crm.Treeview.Heading",
        background=[("active", strColorBorder)],
    )
    # Remove the default dotted focus border around tables.
    objStyle.layout("Crm.Treeview", [("Crm.Treeview.treearea", {"sticky": "nswe"})])
