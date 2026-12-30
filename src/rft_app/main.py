import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

# Ensure src is added to the sys path
# Need to be in place before MainWindowKD is called

# Get the path of the current file (main.py) as a path object
current_path = Path(__file__)
# Convert the path object to an absolute path (e.g. C:\...\RFT 2026\src\rft_app\main.py )
resolved_path = current_path.resolve()
# Extract the "src" folder path
SRC_ROOT = resolved_path.parent.parent
# Add "src" folder to the sys.path
# This makes the common_modules folder and __init__ file accessible to python at run time
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

# Add all modules of common_modules accessible to python (at run time)
for path_object in SRC_ROOT.iterdir():
    if path_object.is_dir() and str (path_object) not in sys.path:
        sys.path.insert(0, str(path_object))

from ui import application_window_icon
from ui.main_window.main_window import MainWindowKD
from ui.main_window.project_signals import ProjectSignals
from project import ProjectDataManager
from utilities_old.development_functions import DevReloadMixin

# Ensure Logs and icons load correctly (only when frozen into an .exe)
import os
if getattr(sys, "frozen", False):
    os.chdir(getattr(sys,"_MEIPASS"))

class MainWindow(DevReloadMixin, MainWindowKD):
    # Inherited variables (declared here for readability / typing; set by bases)

    # Project
    # MainWindowKD
    project: ProjectDataManager
    project_path: Path | None

    # Module
    # MainWindowKD
    signals: ProjectSignals
    # DevReloadMixin
    _keys_down: set[int]

    # Initialisation Methods
    # MainWindowKD
    """
    (_build_ui)
    (_connect_signals)
    (_check_if_project_has_path)
    (_load_default_project_on_startup)
    """

    def __init__(self) -> None:
        super().__init__()

        # Set project variables

        # Set module variables

        # Initialisation methods


if __name__ == "__main__":
    
    # Create the application logo instead of the python log in the taskbar
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "CyPRES.RFT.Plotter"
            )
    
    app = QApplication(sys.argv)
    app.setWindowIcon(application_window_icon())
    window = MainWindow()
    window.showMaximized()
    sys.exit(app.exec())
