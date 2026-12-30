import sys
from pathlib import Path

from PyQt6.QtGui import QIcon

# Change only this name when the brand image file changes.
BRAND_LOGO_FILENAME = "CY_LOGO_RGB.jpg"


def _common_modules_root() -> Path:
    # Frozen .exe: PyInstaller unpacks the bundle here.
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "common_modules"

    # Development: this file is common_modules/utilities/logo_utilities.py
    return Path(__file__).resolve().parent.parent


def brand_logo_path() -> Path:
    return _common_modules_root() / "resources" / "images" / BRAND_LOGO_FILENAME


def brand_window_icon() -> QIcon:
    return QIcon(str(brand_logo_path()))
