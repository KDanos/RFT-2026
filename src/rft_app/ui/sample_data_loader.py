from PyQt6.QtWidgets import QDialog


class SampleDataLoader(QDialog):
    # Inherited variables
    # None

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        # Set project variables

        # Set module variables

        # Initialisation methods
        self._build_ui()
        self._connect_signals()

    #--------Private UI--------

    def _build_ui(self) -> None:
        pass

    def _connect_signals(self) -> None:
        pass

    #--------Public API--------
    # (none)
