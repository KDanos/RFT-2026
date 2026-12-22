from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
    QWidget,)

from units.quantity_combo_box import QuantityComboBox
from utilities import unique_name
from ui.project_data_loader.project_data_loader_management import check_against_canonical_names
from units.units_manager import FIELD_UNITS, QuantityType, UnitSystem
from units.units_combo_box import UnitsComboBox
from ui import app_letter_font, app_letter_stylesheet


class Calculator(QDialog):
    # Inherited variables
    # None

    def __init__(
        self,
        parent: QWidget | None,
        column_names: list[str],
        taken_names: list[str]|None = None,
        unit_system: UnitSystem = FIELD_UNITS,
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.unit_system: UnitSystem = unit_system

        # Set module variables
        self.column_names: list[str] = column_names
        self.taken_names:list[str] = list(taken_names) if taken_names is not None else []
        self.calculator_buttons: list[QPushButton]=[]
        self.returned_name:str = ""
        self.returned_quantity:QuantityType|None = None
        self.returned_unit: str = ""
        self.returned_equation:str = ""

        # Initialisation methods
        self._build_ui()
        self._connect_signals()
        

    #--------Private UI--------

    def _build_buttons(self)->None:
        # Create arithmetic btns
        # Label
        self.arithmetic_label = QLabel("Aritmetic Operators")
        self.main_layout.addWidget(self.arithmetic_label, self.label_row + 1, self.arithmetic_column, 1, 2)
        self.arithmetic_label.setFont(self.label_font)
        # Plus
        self.plus_btn = QPushButton("+", self)
        self.plus_btn.setFont(self.letter_font)
        self.plus_btn.setStyleSheet(self.letter_style)
        self.plus_btn.setProperty("token", "+")
        self.main_layout.addWidget(self.plus_btn, self.label_row + 2, self.arithmetic_column)
        self.calculator_buttons.append(self.plus_btn)
        # Minus
        self.minus_btn = QPushButton("-", self)
        self.minus_btn.setFont(self.letter_font)
        self.minus_btn.setStyleSheet(self.letter_style)
        self.minus_btn.setProperty("token", "-")
        self.main_layout.addWidget(self.minus_btn, self.label_row + 3, self.arithmetic_column)
        self.calculator_buttons.append(self.minus_btn)
        # Multiply
        self.times_btn = QPushButton("×", self)
        self.times_btn.setFont(self.letter_font)
        self.times_btn.setStyleSheet(self.letter_style)
        self.times_btn.setProperty("token", "*")
        self.main_layout.addWidget(self.times_btn, self.label_row + 2, self.arithmetic_column + 1)
        self.calculator_buttons.append(self.times_btn)
        # Divide
        self.divide_btn = QPushButton("÷", self)
        self.divide_btn.setFont(self.letter_font)
        self.divide_btn.setStyleSheet(self.letter_style)
        self.divide_btn.setProperty("token", "/")
        self.main_layout.addWidget(self.divide_btn, self.label_row + 3, self.arithmetic_column + 1)
        self.calculator_buttons.append(self.divide_btn)
        # Brackets
        self.bracket_btn = QPushButton("( )", self)
        self.bracket_btn.setFont(self.letter_font)
        self.bracket_btn.setStyleSheet(self.letter_style)
        self.bracket_btn.setProperty("token", "( )")
        self.main_layout.addWidget(self.bracket_btn, self.label_row + 4, self.arithmetic_column)
        self.calculator_buttons.append(self.bracket_btn)
        # Power
        self.power_btn = QPushButton("x^y", self)
        self.power_btn.setFont(self.letter_font)
        self.power_btn.setStyleSheet(self.letter_style)
        self.power_btn.setProperty("token", "**")
        self.main_layout.addWidget(self.power_btn, self.label_row + 4, self.arithmetic_column + 1)
        self.calculator_buttons.append(self.power_btn)

        # Create logical btns
        self.logical_label = QLabel("Logical Operators")
        self.main_layout.addWidget(self.logical_label, self.label_row + 1, self.logical_column, 1, 2)
        self.logical_label.setFont(self.label_font)
        # Less than
        self.less_than_btn = QPushButton("<", self)
        self.less_than_btn.setFont(self.letter_font)
        self.less_than_btn.setStyleSheet(self.letter_style)
        self.less_than_btn.setProperty("token", "<")
        self.main_layout.addWidget(self.less_than_btn, self.label_row + 2, self.logical_column)
        self.calculator_buttons.append(self.less_than_btn)
        # Less than or equal
        self.less_than_equal_btn = QPushButton("≤", self)
        self.less_than_equal_btn.setFont(self.letter_font)
        self.less_than_equal_btn.setStyleSheet(self.letter_style)
        self.less_than_equal_btn.setProperty("token", "<=")
        self.main_layout.addWidget(self.less_than_equal_btn, self.label_row + 2, self.logical_column + 1)
        self.calculator_buttons.append(self.less_than_equal_btn)
        # Greater than
        self.greater_than_btn = QPushButton(">", self)
        self.greater_than_btn.setFont(self.letter_font)
        self.greater_than_btn.setStyleSheet(self.letter_style)
        self.greater_than_btn.setProperty("token", ">")
        self.main_layout.addWidget(self.greater_than_btn, self.label_row + 3, self.logical_column)
        self.calculator_buttons.append(self.greater_than_btn)
        # Greater than or equal
        self.greater_than_equal_btn = QPushButton("≥", self)
        self.greater_than_equal_btn.setFont(self.letter_font)
        self.greater_than_equal_btn.setStyleSheet(self.letter_style)
        self.greater_than_equal_btn.setProperty("token", ">=")
        self.main_layout.addWidget(self.greater_than_equal_btn, self.label_row + 3, self.logical_column + 1)
        self.calculator_buttons.append(self.greater_than_equal_btn)
        # Equals
        self.equals_btn = QPushButton("=", self)
        self.equals_btn.setFont(self.letter_font)
        self.equals_btn.setStyleSheet(self.letter_style)
        self.equals_btn.setProperty("token", "==")
        self.main_layout.addWidget(self.equals_btn, self.label_row + 4, self.logical_column)
        self.calculator_buttons.append(self.equals_btn)
        # Not equal
        self.not_equal_btn = QPushButton("≠", self)
        self.not_equal_btn.setFont(self.letter_font)
        self.not_equal_btn.setStyleSheet(self.letter_style)
        self.not_equal_btn.setProperty("token", "!=")
        self.main_layout.addWidget(self.not_equal_btn, self.label_row + 4, self.logical_column + 1)
        self.calculator_buttons.append(self.not_equal_btn)

        # Create "More" btns (3 x 4)
        self.more_label = QLabel("More")
        self.main_layout.addWidget(self.more_label, self.label_row + 1, self.more_column, 1, 2)
        self.more_label.setFont(self.label_font)
        # if_
        self.if_btn = QPushButton("if_", self)
        self.if_btn.setFont(self.letter_font)
        self.if_btn.setStyleSheet(self.letter_style)
        self.if_btn.setProperty("token", "if_( , , )")
        self.main_layout.addWidget(self.if_btn, self.label_row + 2, self.more_column)
        self.calculator_buttons.append(self.if_btn)
        # and
        self.and_btn = QPushButton("and", self)
        self.and_btn.setFont(self.letter_font)
        self.and_btn.setStyleSheet(self.letter_style)
        self.and_btn.setProperty("token", " and ")
        self.main_layout.addWidget(self.and_btn, self.label_row + 2, self.more_column + 1)
        self.calculator_buttons.append(self.and_btn)
        # or
        self.or_btn = QPushButton("or", self)
        self.or_btn.setFont(self.letter_font)
        self.or_btn.setStyleSheet(self.letter_style)
        self.or_btn.setProperty("token", " or ")
        self.main_layout.addWidget(self.or_btn, self.label_row + 2, self.more_column + 2)
        self.calculator_buttons.append(self.or_btn)
        # not
        self.not_btn = QPushButton("not", self)
        self.not_btn.setFont(self.letter_font)
        self.not_btn.setStyleSheet(self.letter_style)
        self.not_btn.setProperty("token", "not ")
        self.main_layout.addWidget(self.not_btn, self.label_row + 2, self.more_column + 3)
        self.calculator_buttons.append(self.not_btn)
        # abs
        self.abs_btn = QPushButton("abs", self)
        self.abs_btn.setFont(self.letter_font)
        self.abs_btn.setStyleSheet(self.letter_style)
        self.abs_btn.setProperty("token", "abs( )")
        self.main_layout.addWidget(self.abs_btn, self.label_row + 3, self.more_column)
        self.calculator_buttons.append(self.abs_btn)
        # min
        self.min_btn = QPushButton("min", self)
        self.min_btn.setFont(self.letter_font)
        self.min_btn.setStyleSheet(self.letter_style)
        self.min_btn.setProperty("token", "min( , )")
        self.main_layout.addWidget(self.min_btn, self.label_row + 3, self.more_column + 1)
        self.calculator_buttons.append(self.min_btn)
        # max
        self.max_btn = QPushButton("max", self)
        self.max_btn.setFont(self.letter_font)
        self.max_btn.setStyleSheet(self.letter_style)
        self.max_btn.setProperty("token", "max( , )")
        self.main_layout.addWidget(self.max_btn, self.label_row + 3, self.more_column + 2)
        self.calculator_buttons.append(self.max_btn)
        # round
        self.round_btn = QPushButton("round", self)
        self.round_btn.setFont(self.letter_font)
        self.round_btn.setStyleSheet(self.letter_style)
        self.round_btn.setProperty("token", "round( , )")
        self.main_layout.addWidget(self.round_btn, self.label_row + 3, self.more_column + 3)
        self.calculator_buttons.append(self.round_btn)
        # is empty
        self.is_empty_btn = QPushButton("is empty", self)
        self.is_empty_btn.setFont(self.letter_font)
        self.is_empty_btn.setStyleSheet(self.letter_style)
        self.is_empty_btn.setProperty("token", "is_empty( )")
        self.main_layout.addWidget(self.is_empty_btn, self.label_row + 4, self.more_column)
        self.calculator_buttons.append(self.is_empty_btn)
        # coalesce
        self.coalesce_btn = QPushButton("coalesce", self)
        self.coalesce_btn.setFont(self.letter_font)
        self.coalesce_btn.setStyleSheet(self.letter_style)
        self.coalesce_btn.setProperty("token", "coalesce( , )")
        self.coalesce_btn.setToolTip(
            """
            # coalesce(a, b): use a if it has a value; otherwise use b.

            # Typical formula use: fill gaps without breaking the expression.
            # Example 1: coalesce(Zone, "Unknown") → keep the zone when present, else "Unknown".
            # Example 2: coalesce(TVDSS, 0) → treat missing depth as 0.
            """
        )
        self.main_layout.addWidget(self.coalesce_btn, self.label_row + 4, self.more_column + 1)
        self.calculator_buttons.append(self.coalesce_btn)
    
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
        self.letter_font = app_letter_font()
        self.letter_style = app_letter_stylesheet()
        self.label_font = QFont()
        self.label_font.setBold(True)

        # Define grid starting points
        self.label_row = 3
        columns_column = 0
        self.arithmetic_column = 3
        self.logical_column = 5
        self.more_column = 7

        # Series definition
        # Series Name
        self.name_label = QLabel("Name: ")
        self.name_value = QLineEdit()
        self.name_value.setPlaceholderText("New Column")
        self.main_layout.addWidget(self.name_label, 0, 0)
        self.main_layout.addWidget(self.name_value, 0, 1)
        # Quantity Selection
        self.quantity_label = QLabel("Quantity: ")
        self.quantity_value_combo = QuantityComboBox()
        self.quantity_value_combo.add_none_option()
        
        self.main_layout.addWidget(self.quantity_label, 1, 0)
        self.main_layout.addWidget(self.quantity_value_combo, 1, 1)

        # # Create the filtering functionality
        # self.quantity_value_combo.setEditable(True)
        # self.quantity_value_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)  # dont add the typed text to the options
        # self.quantity_value_combo.completer().setCompletionMode(
        #     QCompleter.CompletionMode.PopupCompletion
        # )
        # self.quantity_value_combo.completer().setFilterMode(Qt.MatchFlag.MatchContains)

        # self.quantity_value_combo.addItem("Dimensionless", None)
        # for quantity in STANDARD_QUANTITIES.values():
        #     self.quantity_value_combo.addItem(quantity.label, quantity)
        # Units
        self.units_label = QLabel("Units: ")
        self.units_value_combo = UnitsComboBox(
            "length",self.unit_system)
        self.units_value_combo.clear()
        self.main_layout.addWidget(self.units_label, 2, 0)
        self.main_layout.addWidget(self.units_value_combo, 2,1)

        # Columns Names
        # Title and search bar
        self.columns_title = QLabel("Available Columns")
        self.columns_title.setFont(self.label_font)
        self.main_layout.addWidget(self.columns_title, self.label_row, columns_column)
        self.column_search_label = QLabel("Search: ")
        self.main_layout.addWidget(self.column_search_label, self.label_row + 1, columns_column)
        self.columns_search_bar = QLineEdit()
        self.main_layout.addWidget(self.columns_search_bar, self.label_row + 1, columns_column + 1)
        # Column list
        self.column_list = QListWidget(self)
        self.column_list.addItems(self.column_names)
        self.main_layout.addWidget(self.column_list, self.label_row + 2, columns_column, 3, 2)
        
        # Calulator buttons
        self._build_buttons()
        
        # Output_line
        self.equals_label = QLabel(f"{self.name_value.text() or self.name_value.placeholderText()} = ")
        self.equals_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.equation_line_edit = QLineEdit()
        self.main_layout.addWidget(self.equals_label, self.label_row + 5, columns_column)
        self.main_layout.addWidget(self.equation_line_edit, self.label_row + 5, columns_column + 1, 1, 10)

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
        self.name_value.textChanged.connect(self._on_name_changed)
        self.quantity_value_combo.currentIndexChanged.connect(self._on_quantity_changed)
        for btn in self.calculator_buttons:
            btn.clicked.connect(self._on_calculator_button_pressed)
        self.columns_search_bar.textChanged.connect(self._on_column_search_changed)
        self.column_list.itemDoubleClicked.connect(self._on_column_name_clicked)
        self.button_box.accepted.connect(self._on_accept)
        self.button_box.rejected.connect(self.reject)
    
    def _on_accept(self)->None:
        # Name conditioning
        name = self.name_value.text().strip()
        name = check_against_canonical_names(name)
        name = unique_name(name, self.taken_names)

        # Store the variables to be passed out of the calculator
        self.returned_name = name
        self.returned_quantity = self.quantity_value_combo.current_quantity()
        self.returned_unit = self.units_value_combo.currentText()
        self.returned_equation = self.equation_line_edit.text()

        # Accept and close the window
        if self.returned_equation.strip() =="": 
            choice = QMessageBox.warning(
                self,
                "Calculation Warning",
                "No equation has been entered. An empty column will be added tot the data. ",
                QMessageBox.StandardButton.Ok| QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel
                 )
            if choice==QMessageBox.StandardButton.Cancel: 
                return
        self.accept()

    def _on_calculator_button_pressed(self)->None:
        sender= self.sender()
        token = sender.property("token").strip()
        token = f" {token} "
        self.equation_line_edit.insert(token)
        # Take the cursor back into the line editor
        self.equation_line_edit.setFocus()   
    
    def _on_column_name_clicked(self, item: QListWidgetItem)->None: 
        name = item.text()
        self.equation_line_edit.insert (f" {name} ")
        # Take the cursor back into the line editor
        self.equation_line_edit.setFocus()

    def _on_column_search_changed(self)->None:
        self.column_list.clear()
        seed = self.columns_search_bar.text().strip()
        
        if seed =="":
            self.column_list.addItems(self.column_names)
            return 

        self.column_list.addItems([column for column in self.column_names if seed.lower() in column.lower()])

    def _on_name_changed(self) -> None:
        name = self.name_value.text().strip()
        name = check_against_canonical_names(name)
        name = unique_name(name, self.taken_names)
        self.equals_label.setText(f"{name} =")

    def _on_quantity_changed(self) -> None:
        quantity = self.quantity_value_combo.current_quantity()
        if quantity is not None:
            self.units_value_combo.update_units_list(quantity.key)
        else:
            self.units_value_combo.clear()

    #--------Public API--------
    # (none)


# if __name__ == "__main__":
#     from PyQt6.QtWidgets import QApplication
#     import sys

#     column_names = [
#         "Something", "Something else", "Me", "Him", "she", "it", "all", "them", "others",
#         "open", "close", "see", "extend", "move", "eliminate", "alter",
#         ]
#     app = QApplication(sys.argv)
#     main = Calculator(None, column_names)
#     main.show()
#     sys.exit(app.exec())
