from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget,)

from units.units_manager import FIELD_UNITS, UnitSystem
from units.units_combo_box import UnitsComboBox
from units import STANDARD_QUANTITIES
from ui import app_letter_font, app_letter_stylesheet


class Calculator(QDialog):
    # Inherited variables
    # None

    def __init__(
        self,
        parent: QWidget | None,
        column_names: list[str],
        unit_system: UnitSystem = FIELD_UNITS,
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.unit_system: UnitSystem = unit_system

        # Set module variables
        self.column_names: list[str] = column_names
        self.main_frame: QFrame
        self.main_layout: QGridLayout
        self.name_value: QLineEdit
        self.quantity_value: QComboBox
        self.column_list: QListWidget
        self.equations_line_edit: QLineEdit
        self.button_box: QDialogButtonBox

        # Initialisation methods
        self._build_ui()
        self._connect_signals()
        self.show()

    #--------Private UI--------

    def _build_ui(self) -> None:
        self.setWindowTitle("Calculator")
        self.setWindowIcon(QIcon("resources/images/CY_LOGO.jpg"))

        # Create main layout
        self.main_frame = QFrame(self)
        self.main_layout = QGridLayout()
        self.main_frame.setLayout(self.main_layout)

        vlayout = QVBoxLayout()
        vlayout.addWidget(self.main_frame)

        hlayout = QHBoxLayout()
        hlayout.addLayout(vlayout)
        hlayout.addStretch()

        self.setLayout(hlayout)

        # Define fonts and styles
        letter_font = app_letter_font()
        letter_style = app_letter_stylesheet()
        label_font = QFont()
        label_font.setBold(True)

        # Define grid starting points
        label_row = 3
        columns_column = 0
        arithmetic_column = 3
        logical_column = 5
        more_column = 7

        # Series definition
        self.name_label = QLabel("Name: ")
        self.name_value = QLineEdit()
        self.name_value.setPlaceholderText("New Column")
        self.quantity_label = QLabel("Quantity: ")
        self.quantity_value = QComboBox()
        self.quantity_value.addItem("Dimensionless", None)
        for quantity in STANDARD_QUANTITIES.values():
            self.quantity_value.addItem(quantity.label, quantity)
        self.units_label = QLabel("Units: ")
        # self.units_values = UnitsComboBox(self.quantity_value.currentData().quantity_key, self.unit_system)
        self.main_layout.addWidget(self.name_label, 0, 0)
        self.main_layout.addWidget(self.name_value, 0, 1)
        self.main_layout.addWidget(self.quantity_label, 1, 0)
        self.main_layout.addWidget(self.quantity_value, 1, 1)
        self.main_layout.addWidget(self.units_label, 2, 0)

        # Columns Names
        # Title and search bar
        self.columns_title = QLabel("Available Columns")
        self.columns_title.setFont(label_font)
        self.main_layout.addWidget(self.columns_title, label_row, columns_column)
        self.column_search_label = QLabel("Search: ")
        self.main_layout.addWidget(self.column_search_label, label_row + 1, columns_column)
        self.columns_search_bar = QLineEdit()
        self.main_layout.addWidget(self.columns_search_bar, label_row + 1, columns_column + 1)
        # Column list
        self.column_list = QListWidget(self)
        self.column_list.addItems(self.column_names)
        self.main_layout.addWidget(self.column_list, label_row + 2, columns_column, 3, 2)

        # Create arithmetic btns
        self.arithmetic_label = QLabel("Aritmetic Operators")
        self.main_layout.addWidget(self.arithmetic_label, label_row + 1, arithmetic_column, 1, 2)
        self.arithmetic_label.setFont(label_font)
        # Plus
        self.plus_btn = QPushButton("+", self)
        self.plus_btn.setFont(letter_font)
        self.plus_btn.setStyleSheet(letter_style)
        self.main_layout.addWidget(self.plus_btn, label_row + 2, arithmetic_column)
        # Minus
        self.minus_btn = QPushButton("-", self)
        self.minus_btn.setFont(letter_font)
        self.minus_btn.setStyleSheet(letter_style)
        self.minus_btn.setProperty("token", "-")
        self.main_layout.addWidget(self.minus_btn, label_row + 3, arithmetic_column)
        # Multiply
        self.times_btn = QPushButton("×", self)
        self.times_btn.setFont(letter_font)
        self.times_btn.setStyleSheet(letter_style)
        self.times_btn.setProperty("token", "*")
        self.main_layout.addWidget(self.times_btn, label_row + 2, arithmetic_column + 1)
        # Divide
        self.divide_btn = QPushButton("÷", self)
        self.divide_btn.setFont(letter_font)
        self.divide_btn.setStyleSheet(letter_style)
        self.divide_btn.setProperty("token", "/")
        self.main_layout.addWidget(self.divide_btn, label_row + 3, arithmetic_column + 1)
        # Brackets
        self.bracket_btn = QPushButton("( )", self)
        self.bracket_btn.setFont(letter_font)
        self.bracket_btn.setStyleSheet(letter_style)
        self.bracket_btn.setProperty("token", "( )")
        self.main_layout.addWidget(self.bracket_btn, label_row + 4, arithmetic_column)
        # Power
        self.power_btn = QPushButton("x^y", self)
        self.power_btn.setFont(letter_font)
        self.power_btn.setStyleSheet(letter_style)
        self.power_btn.setProperty("token", "**")
        self.main_layout.addWidget(self.power_btn, label_row + 4, arithmetic_column + 1)

        # Create logical btns
        self.logical_label = QLabel("Logical Operators")
        self.main_layout.addWidget(self.logical_label, label_row + 1, logical_column, 1, 2)
        self.logical_label.setFont(label_font)
        # Less than
        self.less_than_btn = QPushButton("<", self)
        self.less_than_btn.setFont(letter_font)
        self.less_than_btn.setStyleSheet(letter_style)
        self.less_than_btn.setProperty("token", "<")
        self.main_layout.addWidget(self.less_than_btn, label_row + 2, logical_column)
        # Less than or equal
        self.less_than_equal_btn = QPushButton("≤", self)
        self.less_than_equal_btn.setFont(letter_font)
        self.less_than_equal_btn.setStyleSheet(letter_style)
        self.less_than_equal_btn.setProperty("token", "<=")
        self.main_layout.addWidget(self.less_than_equal_btn, label_row + 2, logical_column + 1)
        # Greater than
        self.greater_than_btn = QPushButton(">", self)
        self.greater_than_btn.setFont(letter_font)
        self.greater_than_btn.setStyleSheet(letter_style)
        self.greater_than_btn.setProperty("token", ">")
        self.main_layout.addWidget(self.greater_than_btn, label_row + 3, logical_column)
        # Greater than or equal
        self.greater_than_equal_btn = QPushButton("≥", self)
        self.greater_than_equal_btn.setFont(letter_font)
        self.greater_than_equal_btn.setStyleSheet(letter_style)
        self.greater_than_equal_btn.setProperty("token", ">=")
        self.main_layout.addWidget(self.greater_than_equal_btn, label_row + 3, logical_column + 1)
        # Equals
        self.equals_btn = QPushButton("=", self)
        self.equals_btn.setFont(letter_font)
        self.equals_btn.setStyleSheet(letter_style)
        self.equals_btn.setProperty("token", "==")
        self.main_layout.addWidget(self.equals_btn, label_row + 4, logical_column)
        # Not equal
        self.not_equal_btn = QPushButton("≠", self)
        self.not_equal_btn.setFont(letter_font)
        self.not_equal_btn.setStyleSheet(letter_style)
        self.not_equal_btn.setProperty("token", "!=")
        self.main_layout.addWidget(self.not_equal_btn, label_row + 4, logical_column + 1)

        # Create "More" btns (3 x 4)
        self.more_label = QLabel("More")
        self.main_layout.addWidget(self.more_label, label_row + 1, more_column, 1, 2)
        self.more_label.setFont(label_font)
        # if_
        self.if_btn = QPushButton("if_", self)
        self.if_btn.setFont(letter_font)
        self.if_btn.setStyleSheet(letter_style)
        self.if_btn.setProperty("token", "if_( , , )")
        self.main_layout.addWidget(self.if_btn, label_row + 2, more_column)
        # and
        self.and_btn = QPushButton("and", self)
        self.and_btn.setFont(letter_font)
        self.and_btn.setStyleSheet(letter_style)
        self.and_btn.setProperty("token", " and ")
        self.main_layout.addWidget(self.and_btn, label_row + 2, more_column + 1)
        # or
        self.or_btn = QPushButton("or", self)
        self.or_btn.setFont(letter_font)
        self.or_btn.setStyleSheet(letter_style)
        self.or_btn.setProperty("token", " or ")
        self.main_layout.addWidget(self.or_btn, label_row + 2, more_column + 2)
        # not
        self.not_btn = QPushButton("not", self)
        self.not_btn.setFont(letter_font)
        self.not_btn.setStyleSheet(letter_style)
        self.not_btn.setProperty("token", "not ")
        self.main_layout.addWidget(self.not_btn, label_row + 2, more_column + 3)
        # abs
        self.abs_btn = QPushButton("abs", self)
        self.abs_btn.setFont(letter_font)
        self.abs_btn.setStyleSheet(letter_style)
        self.abs_btn.setProperty("token", "abs( )")
        self.main_layout.addWidget(self.abs_btn, label_row + 3, more_column)
        # min
        self.min_btn = QPushButton("min", self)
        self.min_btn.setFont(letter_font)
        self.min_btn.setStyleSheet(letter_style)
        self.min_btn.setProperty("token", "min( , )")
        self.main_layout.addWidget(self.min_btn, label_row + 3, more_column + 1)
        # max
        self.max_btn = QPushButton("max", self)
        self.max_btn.setFont(letter_font)
        self.max_btn.setStyleSheet(letter_style)
        self.max_btn.setProperty("token", "max( , )")
        self.main_layout.addWidget(self.max_btn, label_row + 3, more_column + 2)
        # round
        self.round_btn = QPushButton("round", self)
        self.round_btn.setFont(letter_font)
        self.round_btn.setStyleSheet(letter_style)
        self.round_btn.setProperty("token", "round( , )")
        self.main_layout.addWidget(self.round_btn, label_row + 3, more_column + 3)
        # is empty
        self.is_empty_btn = QPushButton("is empty", self)
        self.is_empty_btn.setFont(letter_font)
        self.is_empty_btn.setStyleSheet(letter_style)
        self.is_empty_btn.setProperty("token", "is_empty( )")
        self.main_layout.addWidget(self.is_empty_btn, label_row + 4, more_column)
        # coalesce
        self.coalesce_btn = QPushButton("coalesce", self)
        self.coalesce_btn.setFont(letter_font)
        self.coalesce_btn.setStyleSheet(letter_style)
        self.coalesce_btn.setProperty("token", "coalesce( , )")
        self.coalesce_btn.setToolTip(
            """
            # coalesce(a, b): use a if it has a value; otherwise use b.

            # Typical formula use: fill gaps without breaking the expression.
            # Example 1: coalesce(Zone, "Unknown") → keep the zone when present, else "Unknown".
            # Example 2: coalesce(TVDSS, 0) → treat missing depth as 0.
            """
        )
        self.main_layout.addWidget(self.coalesce_btn, label_row + 4, more_column + 1)

        # Output_line
        self.equals_label = QLabel(f"{self.name_value.text() or self.name_value.placeholderText()} = ")
        self.equations_line_edit = QLineEdit()
        self.main_layout.addWidget(self.equals_label, label_row + 5, columns_column)
        self.main_layout.addWidget(self.equations_line_edit, label_row + 5, columns_column + 1, 1, 10)

        # Buttonbox
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
            )
        self.button_box_layout = QHBoxLayout()
        self.button_box_layout.addStretch()
        self.button_box_layout.addWidget(self.button_box)
        vlayout.addLayout(self.button_box_layout)
        vlayout.addStretch()

    def _connect_signals(self) -> None:
        pass

    #--------Public API--------
    # (none)


if __name__ == "__main__":
    from PyQt6.QtWidgets import QApplication
    import sys

    column_names = [
        "Something", "Something else", "Me", "Him", "she", "it", "all", "them", "others",
        "open", "close", "see", "extend", "move", "eliminate", "alter",
        ]
    app = QApplication(sys.argv)
    main = Calculator(None, column_names)
    main.show()
    sys.exit(app.exec())
