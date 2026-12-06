"""
brand_assets.py — Draws and loads the SwollenHippo Industries logo with Pillow.

There is no logo file from the client, so the app draws its own the first
time it starts (approved decision): a navy rounded square holding a royal-blue
hexagon with horizontal "print layer" bands (a nod to 3D printing) and a
blocky off-white "SH" monogram.

The letters are drawn from rectangles instead of a font, so the logo looks
identical on every computer and needs no font files.

Functions:
    generateLogo(strOutputPath)  draw the PNG and save it
    ensureLogoExists()           draw it only if it is missing (called at startup)
    loadLogoImage(intSize)       return a CTkImage for the sidebar/dashboard
    setWindowIcon(objWindow)     use the logo as the window/taskbar icon
"""

import logging
import math
import os

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageTk

import config

objLogger = logging.getLogger(__name__)

# Logo colors (RGB tuples), matching gui/theme.py.
tplNavy = (15, 23, 42)          # #0F172A
tplRoyalBlue = (29, 78, 216)    # #1D4ED8
tplBrightBlue = (37, 99, 235)   # #2563EB
tplSteelBlue = (59, 130, 246)   # #3B82F6 (thin highlight on the bands)
tplOffWhite = (248, 250, 252)   # #F8FAFC

intLogoSize = 512  # drawn large, then scaled down so it stays sharp


def buildHexagonPoints(fltCenterX, fltCenterY, fltRadius):
    """Return the 6 corner points of a pointy-top hexagon around a center point."""
    lstPoints = []
    for intCorner in range(6):
        fltAngle = math.radians(60 * intCorner - 90)   # start at the top corner
        lstPoints.append((fltCenterX + fltRadius * math.cos(fltAngle),
                          fltCenterY + fltRadius * math.sin(fltAngle)))
    return lstPoints


def drawLetterS(objDraw, fltLeft, fltTop, fltWidth, fltHeight, fltStroke, tplColor):
    """Draw a blocky 'S' from five rectangles (top, upper-left, middle, lower-right, bottom)."""
    fltMiddle = fltTop + fltHeight / 2
    lstBars = [
        (fltLeft, fltTop, fltLeft + fltWidth, fltTop + fltStroke),
        (fltLeft, fltTop, fltLeft + fltStroke, fltMiddle + fltStroke / 2),
        (fltLeft, fltMiddle - fltStroke / 2, fltLeft + fltWidth, fltMiddle + fltStroke / 2),
        (fltLeft + fltWidth - fltStroke, fltMiddle - fltStroke / 2,
         fltLeft + fltWidth, fltTop + fltHeight),
        (fltLeft, fltTop + fltHeight - fltStroke, fltLeft + fltWidth, fltTop + fltHeight),
    ]
    for tplBar in lstBars:
        objDraw.rectangle(tplBar, fill=tplColor)


def drawLetterH(objDraw, fltLeft, fltTop, fltWidth, fltHeight, fltStroke, tplColor):
    """Draw a blocky 'H' from three rectangles (left post, right post, crossbar)."""
    fltMiddle = fltTop + fltHeight / 2
    objDraw.rectangle((fltLeft, fltTop, fltLeft + fltStroke, fltTop + fltHeight), fill=tplColor)
    objDraw.rectangle((fltLeft + fltWidth - fltStroke, fltTop,
                       fltLeft + fltWidth, fltTop + fltHeight), fill=tplColor)
    objDraw.rectangle((fltLeft, fltMiddle - fltStroke / 2,
                       fltLeft + fltWidth, fltMiddle + fltStroke / 2), fill=tplColor)


def generateLogo(strOutputPath, intSize=intLogoSize):
    """Draw the logo and save it as a PNG at strOutputPath. Returns the PIL image."""
    fltSize = float(intSize)
    imgLogo = Image.new("RGBA", (intSize, intSize), (0, 0, 0, 0))   # transparent canvas
    objDraw = ImageDraw.Draw(imgLogo)

    # 1. Navy rounded square background.
    objDraw.rounded_rectangle((0, 0, intSize - 1, intSize - 1),
                              radius=int(fltSize * 0.18), fill=tplNavy)

    # 2. Royal-blue hexagon in the middle.
    lstHexPoints = buildHexagonPoints(fltSize / 2, fltSize / 2, fltSize * 0.42)
    objDraw.polygon(lstHexPoints, fill=tplRoyalBlue)

    # 3. "Print layer" bands: draw stripes on a separate layer, then keep only
    #    the parts that fall inside the hexagon (using the hexagon as a mask).
    imgHexMask = Image.new("L", (intSize, intSize), 0)
    ImageDraw.Draw(imgHexMask).polygon(lstHexPoints, fill=255)
    imgBands = Image.new("RGBA", (intSize, intSize), (0, 0, 0, 0))
    objBandDraw = ImageDraw.Draw(imgBands)
    fltBandHeight = fltSize * 0.045
    for intBand in range(3):
        # Three bands stacked near the bottom, like layers building up.
        fltBandTop = fltSize * (0.66 + intBand * 0.075)
        objBandDraw.rectangle((0, fltBandTop, fltSize, fltBandTop + fltBandHeight),
                              fill=tplBrightBlue)
        objBandDraw.rectangle((0, fltBandTop, fltSize, fltBandTop + fltSize * 0.008),
                              fill=tplSteelBlue)
    imgBandMask = ImageChops.multiply(imgHexMask, imgBands.split()[3])
    imgLogo.paste(imgBands, (0, 0), imgBandMask)

    # 4. Off-white "SH" monogram centered in the upper part of the hexagon.
    objDraw = ImageDraw.Draw(imgLogo)
    fltLetterHeight = fltSize * 0.27
    fltLetterWidth = fltSize * 0.16
    fltStroke = fltSize * 0.05
    fltGap = fltSize * 0.06
    fltLeft = (fltSize - (2 * fltLetterWidth + fltGap)) / 2
    fltTop = fltSize * 0.30
    drawLetterS(objDraw, fltLeft, fltTop, fltLetterWidth, fltLetterHeight, fltStroke, tplOffWhite)
    drawLetterH(objDraw, fltLeft + fltLetterWidth + fltGap, fltTop,
                fltLetterWidth, fltLetterHeight, fltStroke, tplOffWhite)

    # Save, creating the assets/ folder if needed.
    strFolder = os.path.dirname(strOutputPath)
    if strFolder:
        os.makedirs(strFolder, exist_ok=True)
    imgLogo.save(strOutputPath, "PNG")
    return imgLogo


def ensureLogoExists(strLogoPath=None):
    """
    Create the logo PNG if it does not exist yet. Returns True if it was created.
    Called once by main.py at startup, so a deleted logo is simply redrawn.
    """
    strPath = strLogoPath or config.strLogoPath
    if os.path.exists(strPath):
        return False
    generateLogo(strPath)
    return True


def openLogo():
    """Open the logo file, redrawing it first if it is missing. Returns a PIL image."""
    ensureLogoExists()
    with Image.open(config.strLogoPath) as imgFile:
        return imgFile.convert("RGBA")


def loadLogoImage(intDisplaySize):
    """
    Return the logo as a CTkImage at the requested size (in pixels), or None
    if it cannot be loaded. Callers show a text wordmark when this is None.
    """
    try:
        imgLogo = openLogo()
        return ctk.CTkImage(light_image=imgLogo, dark_image=imgLogo,
                            size=(intDisplaySize, intDisplaySize))
    except Exception:  # any Pillow/file problem: log it and fall back to text
        objLogger.exception("Could not load the logo image")
        return None


def setWindowIcon(objWindow):
    """Use the logo as the window and taskbar icon. Failures are logged, not shown."""
    try:
        imgIcon = openLogo().resize((64, 64), Image.LANCZOS)
        # Keep a reference on the window; otherwise Python frees the image
        # and the icon disappears.
        objWindow.imgWindowIcon = ImageTk.PhotoImage(imgIcon)
        objWindow.iconphoto(True, objWindow.imgWindowIcon)
    except Exception:
        objLogger.exception("Could not set the window icon")
