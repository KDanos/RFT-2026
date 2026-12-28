import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

# Ensure src/common_modules is added to the sys path
# Need to be in place before MainWindowKD is called
SRC_ROOT = Path(__file__).resolve().parent.parent
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))


from ui.main_window.main_window import MainWindowKD
from ui.main_window.project_signals import ProjectSignals
from project import ProjectDataManager
from utilities_old.development_functions import DevReloadMixin

# Ensure Logs and icons load correctly
import os
if getattr(sys, "frozen", False):
    os.chdir(sys._MEIPASS)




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
    app = QApplication(sys.argv)
    window = MainWindow()
    window.showMaximized()
    sys.exit(app.exec())
