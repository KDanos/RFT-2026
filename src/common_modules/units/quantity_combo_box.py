from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QComboBox, QCompleter

from units.units_manager import STANDARD_QUANTITIES, QuantityType


class QuantityComboBox(QComboBox):
    # Inherited variables
    # None

    def __init__(self) -> None:
        super().__init__()

        # Set project variables

        # Set module variables

        # Initialisation methods
        self._build_ui()
        self._connect_signals()

    #--------Private UI--------

    def _build_ui(self) -> None:
        
        
        
        # Add all available quantities
        quantities = sorted(
            STANDARD_QUANTITIES.values(),
            key = lambda q: q.label.casefold()
            ) 
        
        for q in quantities:
            self.addItem(q.label, q)

        # Create filtering functionality
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)  # do not add the typed text to the options
        self.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer().setFilterMode(Qt.MatchFlag.MatchContains)

    def _connect_signals(self) -> None:
        self.lineEdit().editingFinished.connect(self._snap_to_valid_item)

    def _snap_to_valid_item(self) -> None:
        starting_idx = self.currentIndex()

        seed = self.currentText().strip().lower()
        if seed == "":
            self.setCurrentIndex(starting_idx)
            return

        idx = self.findText(seed, Qt.MatchFlag.MatchContains)
        if idx < 0:
            self.setCurrentIndex(starting_idx)
        else:
            self.setCurrentIndex(idx)

    #--------Public API--------

    def add_ignore_option(self) -> None:
        self.insertItem(0, "Ignore", None)

    def add_none_option(self) -> None:
        self.insertItem(0, "None", None)

    def current_quantity(self) -> QuantityType | None:
        return self.currentData()

    def current_quantity_key(self) -> str:
        if self.currentData() is None:
            return ""
        return self.currentData().key

    def set_default(self, quantity_key: str) -> None:
        if quantity_key not in STANDARD_QUANTITIES:
            raise ValueError(f"Quantity {quantity_key} not in the list of Standard Quantities")

        quantity = STANDARD_QUANTITIES[quantity_key]
        idx = self.findData(quantity)
        # Gate in case the payload is not found
        if idx < 0:
            return
        self.setCurrentIndex(idx)
