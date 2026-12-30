import csv
from io import StringIO
from typing import Any

import pandas as pd
from PyQt6.QtCore import QSignalBlocker, Qt
from PyQt6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QRadioButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,)

from model_classes import ColumnSpec, DataSetLogEntry
from units import (STANDARD_QUANTITIES, UnitSystem, convert_from_normalised_to_user_units,
    normalise_from_user_units,)
from units.quantity_combo_box import QuantityComboBox
from units.units_combo_box import UnitsComboBox
from units.units_manager import FIELD_UNITS
from utilities import (brand_window_icon, check_against_canonical_names, force_numeric,
    is_numeric, unique_name,)



class ProjectDataLoader(QDialog):
    # Inherited variables
    # None

    def __init__(
        self,
        parent: QWidget | None = None,
        project_unit_system: UnitSystem = FIELD_UNITS,
        application_canonical_names: frozenset[str] = frozenset(),
        application_user_import_suffix: str = "user import",
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.project_unit_system: UnitSystem = project_unit_system
        self.canonical_names: frozenset[str] = application_canonical_names
        self.user_import_suffix: str = application_user_import_suffix
        
        # Set module variables
        self.imported_df: pd.DataFrame | None = None
        self.imported_column_specs: list[ColumnSpec] = []
        self.imported_name: str = ""
        self.info_log: list[DataSetLogEntry] = []
        self.data_rows: list[list[str]] = []
        self.rows_to_ignore: list[int] = []
        self.columns_to_ignore: list[int] = []
        self._is_syncing_columns: bool = False
        self._is_syncing_scroll: bool = False
        self.user_comment: str = ""

        # Initialisation methods
        self._build_ui()
        self._connect_signals()

    #--------Private UI--------

    def _build_ui(self) -> None:
        self.setWindowIcon(brand_window_icon())
        self.setWindowTitle("Data Loader")
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            )

        #Left: import controls
        self.controls_frame = QFrame()
        controls_layout = QVBoxLayout(self.controls_frame)

        # Option to name the dataset
        self.name_line_edit = QLineEdit()
        self.name_line_edit.setPlaceholderText("Dataset Name")
        controls_layout.addWidget(self.name_line_edit)

        # Button to update the clipboard
        self.paste_clipboard_btn = QPushButton("Update Clipboard")
        controls_layout.addWidget(self.paste_clipboard_btn)

        #Define the rows in preview table
        rowsContainer = QHBoxLayout()
        rowLabel = QLabel("Show max rows")

        self.row_limit_spin = QSpinBox()
        self.row_limit_spin.setValue(12)
        self.row_limit_spin.setMaximum(10000)

        #Ensure manual typing works in the rows limit spinbox
        self.row_limit_spin.setReadOnly(False)
        self.row_limit_spin.lineEdit().setReadOnly(False)
        self.row_limit_spin.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.row_limit_spin.setKeyboardTracking(False)

        rowsContainer.addWidget(rowLabel)
        rowsContainer.addWidget(self.row_limit_spin)
        controls_layout.addLayout(rowsContainer)

        self.show_all_data_radio = QRadioButton("Show All")
        controls_layout.addWidget(self.show_all_data_radio)
        
        # User Comment input
        self.user_comment_edit = QPlainTextEdit(self)
        self.user_comment_edit.setPlaceholderText("Add your comment")
        self.user_comment_edit.setMinimumHeight(50)
        self.user_comment_edit.setTabChangesFocus(True)
        controls_layout.addWidget(self.user_comment_edit)
        
        # Import Button
        controls_layout.addStretch()
        self.import_data_btn = QPushButton("Import Data")
        controls_layout.addWidget(self.import_data_btn)

        #Define number of decimals to view
        decimalsContainer = QHBoxLayout()
        self.decimals_check_box = QCheckBox("Round decimals")
        self.decimals_check_box.setCheckState(Qt.CheckState.Checked)
        self.decimal_limit_spin = QSpinBox()
        self.decimal_limit_spin.setValue(1)
        self.decimal_limit_spin.setMaximum(10000)
        self.decimal_limit_spin.setEnabled(True)
        decimalsContainer.addWidget(self.decimals_check_box)
        decimalsContainer.addWidget(self.decimal_limit_spin)
        controls_layout.addLayout(decimalsContainer)

        #Ensure manual typing works in the decimals spinbox
        self.decimal_limit_spin.setReadOnly(False)
        self.decimal_limit_spin.lineEdit().setReadOnly(False)
        self.decimal_limit_spin.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.decimal_limit_spin.setKeyboardTracking(False)

        #Right: preview controls
        self.preview_frame = QFrame()

        #Right-top:column mapping
        self.mapping_table = QTableWidget()
        mapping_hdr = self.mapping_table.horizontalHeader()
        mapping_hdr.setVisible(True)
        mapping_hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

        #Right-bottom: data preview
        self.preview_table = QTableWidget()
        preview_hdr = self.preview_table.horizontalHeader()
        preview_hdr.setVisible(True)
        preview_hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

        preview_layout = QVBoxLayout(self.preview_frame)
        preview_layout.addWidget(self.mapping_table, 0)
        preview_layout.addWidget(self.preview_table, 1)

        # Create the main splitter
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_splitter.addWidget(self.controls_frame)
        main_splitter.addWidget(self.preview_frame)
        main_splitter.setSizes([1000, 5000])
        main_splitter.setChildrenCollapsible(False)

        #Main Layout
        mainLayout = QHBoxLayout()
        mainLayout.addWidget(main_splitter)

        self.setLayout(mainLayout)

        #Update tables
        self._update_preview_table()
        self._update_mapping_table()
        self._sync_initial_table_column_width()

    def _connect_signals(self) -> None:
        self.paste_clipboard_btn.clicked.connect(self._parse_data)
        self.row_limit_spin.valueChanged.connect(self._update_spin_box_manually)
        self.decimals_check_box.toggled.connect(self._on_decimal_check_toggled)
        self.decimal_limit_spin.valueChanged.connect(self._round_decimal_points_in_preview_table)
        self.show_all_data_radio.toggled.connect(self._on_show_all_toggled)
        self.import_data_btn.clicked.connect(self._create_dataframe)
        self.preview_table.horizontalHeader().sectionResized.connect(
            self._sync_resizing_table_column_width
        )
        self.preview_table.itemChanged.connect(self._deletion_selection_changed)
        self.preview_table.horizontalScrollBar().valueChanged.connect(self._sync_scroller_position)

        self.mapping_table.horizontalHeader().sectionResized.connect(
            self._sync_resizing_table_column_width
        )
        self.mapping_table.horizontalScrollBar().valueChanged.connect(self._sync_scroller_position)

    def _create_dataframe(self) -> pd.DataFrame | None:
        #Ensure the rows and columns to ignore list is aligned with the preview_table at its current state
        self._select_rows_to_ignore()
        self._select_columns_to_ignore()

        #Exit the function if there is no data from the clipboard
        if not self.data_rows:
            QMessageBox.information(self, "Data Import", "No data was selected for import")
            return None

        #Define the Column names and assign the units (ColumnSpec)
        selected_mapping_cols = [
            c for c in range(1, self.mapping_table.columnCount()) if c not in self.columns_to_ignore
        ]
        if not selected_mapping_cols:
            QMessageBox.information(self, "Data Import", "No columns have been selected for import")
            return None

        #Extract the list of column names
        col_names = self._define_column_names(selected_mapping_cols, self.mapping_table)
        #Create the Column Specs
        self.imported_column_specs = self._create_column_specs(
            selected_mapping_cols,  
            self.mapping_table, 
            col_names
            )

        #Collect values in the data rows, ignoring the appropriate ones from the preview table
        rows, self.info_log = self._populate_data_rows(
            self.data_rows,
            set(self.rows_to_ignore),
            selected_mapping_cols,
            self.imported_column_specs,
            )

        if not rows:
            QMessageBox.information(self, "Data Import", "No rows were selected for import")
            return None
        mydf = pd.DataFrame(rows, columns=col_names)
        #Remove any lines that are completely empty
        
        for idx in mydf.index[(mydf.isna().all(axis=1))]:
            self.info_log.append(
                DataSetLogEntry(
                    message = f"Row {idx + 1} removed; no numeric data", 
                    level = "warning",
                    row = idx + 1,
                    reason = "All columns null after import"
                                )
                                )
        mydf= mydf.dropna(how="all").reset_index(drop=True)
        
        # Assign the final dataframe to the moduele's variable
        self.imported_df = mydf

        # Create the dataframe metadata
        self.imported_name = self.name_line_edit.text().strip()
        self.user_comment = self.user_comment_edit.toPlainText().strip()
        #Call the preview window of the dataframe
        result = self._create_the_dataframe_preview_table(mydf, self.imported_name)
        if result != QDialog.DialogCode.Accepted:
            self.imported_df = None
            self.imported_column_specs = []
            self.imported_name = ""
            self.info_log = []
            self.user_comment = ""
            return None

        self.accept()
        return mydf

    def _create_column_specs(
        self,
        selected_mapping_columns:list[int],
        mapping_table:QTableWidget,
        column_names:list[str]
        )->list[ColumnSpec]:
        
        column_specs =[]
    
        for idx, mapping_col in enumerate(selected_mapping_columns):
            #Create the column specs, to hold the units
            quantity_combo = mapping_table.cellWidget(0,mapping_col)
            quantity_key = quantity_combo.current_quantity_key() if (
                quantity_combo is not None
                and isinstance(quantity_combo, QuantityComboBox)
                ) else None
            if quantity_key not in STANDARD_QUANTITIES:
                raise ValueError(
                    f"Mapping column {mapping_col} has invalid or missing quantity "
                    f"{quantity_key!r}; choose a quantity or set Ignore"
                )
            units_combo = mapping_table.cellWidget(1,mapping_col)
            units = units_combo.currentText() if units_combo is not None and isinstance(units_combo, UnitsComboBox) else ""
            name = column_names[idx]
            current_spec = ColumnSpec(name,quantity_key, units )
            column_specs.append(current_spec)
        
        return column_specs

    def _create_the_dataframe_preview_table(self, dataframe: pd.DataFrame, name: str) -> int:
        mydf = dataframe

        #Load Preview Widget
        preview_dialog = QDialog(self)
        preview_dialog.setWindowTitle(f"Data Load Preview Table: {name}")
        preview_dialog.setWindowIcon(brand_window_icon())
        preview_dialog.setWindowFlags(
            preview_dialog.windowFlags()
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowMinimizeButtonHint
        )

        preview_table = QTableWidget()
        layout = QVBoxLayout()
        layout.addWidget(preview_table)

        #Create a button box
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=preview_dialog,
        )
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("Import")
        button_box.button(QDialogButtonBox.StandardButton.Cancel).setText("Back to mapping")
        button_box.accepted.connect(preview_dialog.accept)
        button_box.rejected.connect(preview_dialog.reject)

        #Complete the layout
        layout.addWidget(button_box)
        preview_dialog.setLayout(layout)

        #Define the dimensions of the table
        preview_table.setRowCount(len(mydf) + 1)
        preview_table.setColumnCount(len(mydf.columns))
        preview_table.setHorizontalHeaderLabels([str(c) for c in mydf.columns])

        for r in range(preview_table.rowCount()):
            for c in range(len(mydf.columns)):
                #Place the units:
                spec = self.imported_column_specs[c]
                user_unit = spec.unit
                quantity = spec.quantity_key

                if r == 0:
                    item = QTableWidgetItem(spec.unit)
                else:
                    value = mydf.iat[r - 1, c]
                    # Convert from Normalised to display units
                    if is_numeric(value) and user_unit is not None:
                        value = convert_from_normalised_to_user_units(user_unit, quantity, value)

                        # Apply rounding if requested:
                        if self.decimals_check_box.isChecked():
                            decimal_points = self.decimal_limit_spin.value()
                            if decimal_points == 0:
                                value = int(round(float(value), decimal_points))
                            else:
                                value = round(float(value), decimal_points)

                    display_text = "" if pd.isna(value) else str(value)
                    item = QTableWidgetItem(display_text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                preview_table.setItem(r, c, item)
        v_labels = ["Units"] + [str(i + 1) for i in range(len(mydf))]
        preview_table.setVerticalHeaderLabels(v_labels)

        return preview_dialog.exec()

    def _deletion_selection_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != 0 or not (item.flags() & Qt.ItemFlag.ItemIsUserCheckable):
            return
        self._select_rows_to_ignore()

    def _define_column_names(
        self,
        selected_mapping_columns:list[int],
        mapping_table:QTableWidget
        )->list[str]:

        #Define temporary variables to help with the function
        col_names = []
        
        for mapping_col in selected_mapping_columns:
            #Extract the name of the column
            item = mapping_table.item(2,mapping_col)
            name = item.text().strip() if item and item.text().strip() else f"col_{mapping_col}"
            canonical_vetted_name = check_against_canonical_names(
                name, 
                self.canonical_names, 
                self.user_import_suffix)
            uniq_name = unique_name(canonical_vetted_name, col_names)
            
            col_names.append(uniq_name)
        return col_names

    def _import_headers_from_preview_table(self, checked: bool) -> None:
        for c in range(1, self.preview_table.columnCount()):
            item = self.preview_table.item(0, c)
            text = item.text() if item is not None else ""
            if checked:
                self.mapping_table.setItem(2, c, QTableWidgetItem(text))
            else:
                self.mapping_table.setItem(2, c, QTableWidgetItem(""))

    def _make_checkbox_item(self, name: str) -> QTableWidgetItem:
        item = QTableWidgetItem(name)
        item.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsUserCheckable
            | Qt.ItemFlag.ItemIsSelectable
        )
        item.setCheckState(Qt.CheckState.Unchecked)
        return item

    def _on_decimal_check_toggled(self, checked: bool) -> None:
        self.decimal_limit_spin.setEnabled(checked)

        if checked:
            self._round_decimal_points_in_preview_table()
        else:
            self._update_preview_table()

    def _on_show_all_toggled(self) -> None:
        if self.show_all_data_radio.isChecked() and self.data_rows:
            self.row_limit_spin.setValue(len(self.data_rows))
        else:
            current_value = self.row_limit_spin.value()
            self.row_limit_spin.setValue(current_value)

    def _parse_data(self) -> None:
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()

        if not text:
            QMessageBox.warning(self, "Clipboard is empty", "No tabular text found in clipboard.")
            return

        #Identify the delimiter
        sample = text[:1000]
        delimiter = "\t"
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters="\t,;|")
            delimiter = dialect.delimiter
        except csv.Error:
            pass

        reader = csv.reader(StringIO(text), delimiter=delimiter)
        try:
            parsed_rows = [[cell.strip() for cell in row] for row in reader if row]

            #Make every row the same length
            max_cols = max(len(r) for r in parsed_rows)
            self.data_rows = [r + [""] * (max_cols - len(r)) for r in parsed_rows]

            self._update_mapping_table()
            self._update_preview_table()
            self._sync_initial_table_column_width()

        except Exception as e:
            QMessageBox.warning(
                self, "Invalid Clipboard Data", f"Could not parse data from clipboard. \n {e}"
            )
            return

    def _populate_data_rows(
        self,
        data_rows:list[list[str]],
        rows_to_ignore:set[int],
        selected_mapping_columns:list[int],
        imported_column_specs:list[ColumnSpec],
        )->tuple[list[list[Any]],list[DataSetLogEntry]]:
    
        #Define temporary variables to help with the function
        info_log:list[DataSetLogEntry] = [] #reset at each import attempt
        rows:list[list[Any]] = []

        for r in range(len(data_rows)):  
            #Skip any rows that have been clicked to ignore
            if r in rows_to_ignore:
                continue

            row_values_to_import = data_rows[r]
            row_vals_for_df = []
            
            for idx,mapping_col in enumerate(selected_mapping_columns):
                source_column = mapping_col-1
                raw_value = row_values_to_import[source_column] if 0<=source_column<len(row_values_to_import) else ""
                
                # Normalise the numeric data
                spec = imported_column_specs[idx]
                quantity_key = spec.quantity_key
                user_unit = spec.unit
                
                # Is the quantity expected to be numeric?
                qty = STANDARD_QUANTITIES.get(quantity_key)
                if qty is not None and qty.is_numeric:
                    coerced = force_numeric(raw_value)
                
                    if coerced is None and not (
                        raw_value is None 
                        or (isinstance(raw_value,str) and raw_value.strip()=="")):
                        new_log_entry = DataSetLogEntry(
                                        message=f"Non-numeric {quantity_key} value removed; set to None",
                                        level="warning",
                                        row=r+1, # +1 so that the row number reflects the source data row (index starting at 1 instead of 0). Unclear what happens with eliminated rows
                                        column=spec.name,
                                        column_idx= idx,
                                        old_value = raw_value,
                                        new_value = coerced,
                                        quantity_key = quantity_key,
                                        reason = f"Expected a numeric value for {quantity_key}"
                                        )

                        info_log.append(new_log_entry)
                    if coerced is None:
                        value = None
                    elif user_unit:
                        value = normalise_from_user_units(user_unit,quantity_key,coerced)
                    else: value = coerced

                else: # Non-numeric quantities (text, well, etc.)
                    if isinstance (raw_value, str) and raw_value.strip()=="":
                        value = None
                    else:
                        value = raw_value

                row_vals_for_df.append(value)
            rows.append(row_vals_for_df)

        return rows, info_log

    def _recheck_rows_to_ignore(self) -> None:
        if not self.rows_to_ignore:
            return

        self.preview_table.blockSignals(True)
        try:
            for r in self.rows_to_ignore:
                if r < self.preview_table.rowCount():
                    self.preview_table.item(r, 0).setCheckState(Qt.CheckState.Checked)
        finally:
            self.preview_table.blockSignals(False)

    def _refresh_units_for_column(self, col: int) -> None:
        quantity_combo = self.mapping_table.cellWidget(0, col)
        if not isinstance(quantity_combo, QuantityComboBox):
            return
        
        units_combo = self.mapping_table.cellWidget(1, col)
        if not quantity_combo or units_combo is None:
            return

        if not isinstance(units_combo, UnitsComboBox):  # guard in case it is some other kind of widget
            return
        qkey = quantity_combo.current_quantity_key()

        with QSignalBlocker(units_combo):
            if qkey not in STANDARD_QUANTITIES:
                units_combo.clear()
                return
            units_combo.update_units_list(qkey)
            units_combo.set_default_unit(self.project_unit_system)

    def _round_decimal_points_in_preview_table(self, decimal_points: int = 1000) -> None:
        if not self.decimals_check_box.isChecked():
            return

        self.preview_table.blockSignals(True)

        decimal_points = self.decimal_limit_spin.value()
        try:
            for r in range(self.preview_table.rowCount()):
                for c in range(1, self.preview_table.columnCount()):  # skip ignore-row column
                    item = self.preview_table.item(r, c)
                    if item is None:
                        continue
                    if not is_numeric(item.text()):
                        continue
                    value = self.data_rows[r][c - 1]  # mirrored with preview table
                    if decimal_points == 0:
                        value = int(round(float(value), decimal_points))
                    else:
                        value = round(float(value), decimal_points)

                    item.setText(str(value))
        finally:
            self.preview_table.blockSignals(False)

    def _select_columns_to_ignore(self) -> None:
        self.columns_to_ignore = []
        for c in range(self.mapping_table.columnCount()):
            quantity_combo = self.mapping_table.cellWidget(0, c)
            if not isinstance(quantity_combo, QuantityComboBox):
                continue
            
            if quantity_combo and quantity_combo.currentText() == "Ignore":
                self.columns_to_ignore.append(c)

    def _select_rows_to_ignore(self) -> None:
        self.rows_to_ignore = []
        for r in range(self.preview_table.rowCount()):
            item = self.preview_table.item(r, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                self.rows_to_ignore.append(r)

    def _sync_initial_table_column_width(self) -> None:
        for c in range(self.preview_table.columnCount()):
            width = max(self.preview_table.columnWidth(c), self.mapping_table.columnWidth(c))
            self.mapping_table.setColumnWidth(c, width)
            self.preview_table.setColumnWidth(c, width)
        v_header_width = max(
            self.preview_table.verticalHeader().width(),
            self.mapping_table.verticalHeader().width(),
        )
        self.mapping_table.verticalHeader().setFixedWidth(v_header_width)
        self.preview_table.verticalHeader().setFixedWidth(v_header_width)

    def _sync_resizing_table_column_width(
        self,
        logical_index: int,
        _old_size: int,
        new_size: int,
        ) -> None:
        #Exit the function if already in it
        if self._is_syncing_columns:
            return

        sender = self.sender()
        if sender is self.mapping_table.horizontalHeader():
            target = self.preview_table
        elif sender is self.preview_table.horizontalHeader():
            target = self.mapping_table
        else:
            return

        #Protect against column number mismatch during rebuilds
        if logical_index < 0 or logical_index >= target.columnCount():
            return

        #Engage the guard, to avoid ping-pong resizing
        self._is_syncing_columns = True
        try:
            target.setColumnWidth(logical_index, new_size)
        finally:
            #Remove the guard to allow entry into the function again
            self._is_syncing_columns = False

    def _sync_scroller_position(self, new_position_value: int) -> None:
        #Exit the function if already in it
        if self._is_syncing_scroll:
            return

        sender = self.sender()
        if sender is self.mapping_table.horizontalScrollBar():
            target = self.preview_table.horizontalScrollBar()
        elif sender is self.preview_table.horizontalScrollBar():
            target = self.mapping_table.horizontalScrollBar()
        else:
            return

        #Engage the guard to avoid ping-pong scrolling
        self._is_syncing_scroll = True
        try:
            target.setValue(new_position_value)
        finally:
            self._is_syncing_scroll = False

    def _update_mapping_table(self) -> None:
        data_column_count = len(self.data_rows[0]) if self.data_rows else 5
        mapping_col_count = data_column_count + 1

        self.mapping_table.setColumnCount(mapping_col_count)
        self.mapping_table.setRowCount(3)

        #Clear the header labels
        self.mapping_table.setHorizontalHeaderLabels([""] * self.mapping_table.columnCount())

        #Define the row names
        v_header = ["Quantity", "Units", "Column Name"]
        self.mapping_table.setVerticalHeaderLabels(v_header)

        #Create a widget to bring in the headers from the table.
        headers_query = QCheckBox("Headers from row 1?")
        headers_query.toggled.connect(self._import_headers_from_preview_table)
        self.mapping_table.setCellWidget(2, 0, headers_query)

        for c in range(data_column_count):
            mapping_col = c + 1
            quantity_combo = QuantityComboBox()
            quantity_combo.add_ignore_option()

            quantity_combo.currentIndexChanged.connect(
                lambda _, col=mapping_col: self._refresh_units_for_column(col)
            )

            # Default quantity to Ignore
            quantity_combo.blockSignals(True)
            i = quantity_combo.findText("Ignore")
            if i >= 0:
                quantity_combo.setCurrentIndex(i)
            quantity_combo.blockSignals(False)

            #Select the units associated with the quantity
            quantity_chosen = quantity_combo.current_quantity()
            # Guard if the column is selected to be ignored, since the units_combo_box can not populated when quantity combo is set to 'ignore'
            if quantity_chosen is None :
                units_combo = UnitsComboBox("length", self.project_unit_system)
                units_combo.clear()           
            else:   
                units_combo = UnitsComboBox(quantity_chosen.key, self.project_unit_system)

            self.mapping_table.setCellWidget(0, mapping_col, quantity_combo)
            self.mapping_table.setCellWidget(1, mapping_col, units_combo)

    def _update_preview_table(self) -> None:
        data_column_count = len(self.data_rows[0]) if self.data_rows else 5
        preview_column_count = data_column_count + 1

        #Show all data if the radio button is checked
        if self.show_all_data_radio.isChecked():
            self.row_limit_spin.setValue(len(self.data_rows))
        max_rows = self.row_limit_spin.value()

        if self.data_rows:
            max_rows = min(self.row_limit_spin.value(), len(self.data_rows))

        self.preview_table.setColumnCount(preview_column_count)
        self.preview_table.setRowCount(max_rows)

        #Clear the header labels
        self.preview_table.setHorizontalHeaderLabels([""] * self.preview_table.columnCount())

        #Paste the values in the table
        for r in range(max_rows):
            try:
                #Block any change signals during build
                self.preview_table.blockSignals(True)

                #Create the "Ignore" checkbox
                if r < len(self.data_rows):  # empty clipboard: avoid unwanted checkbox
                    self.preview_table.setItem(r, 0, self._make_checkbox_item("Ignore"))
                else:
                    self.preview_table.setItem(r, 0, QTableWidgetItem(""))

                row_values = self.data_rows[r]
                for c in range(data_column_count):
                    text = row_values[c] if c < len(row_values) else ""
                    item = QTableWidgetItem(text)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.preview_table.setItem(r, c + 1, item)

                #Un-block change signals
                self.preview_table.blockSignals(False)
            except Exception:
                return

        #Correct the numbering on the rows
        v_header = [str(i + 1) for i in range(max_rows)]
        self.preview_table.setVerticalHeaderLabels(v_header)
        self.preview_table.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)

        #Check any rows that have been previously selected for deletion
        self._recheck_rows_to_ignore()

        # Round the decimal points
        self._round_decimal_points_in_preview_table()

    def _update_spin_box_manually(self) -> None:
        self.show_all_data_radio.setChecked(False)
        self._update_preview_table()

    #--------Public API--------
    # (none)
