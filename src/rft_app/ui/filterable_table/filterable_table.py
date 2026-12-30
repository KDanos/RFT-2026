from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QRadioButton,
    QSpinBox, QTableWidget, QVBoxLayout,
)

from model_classes import ColumnSpec
from project import ProjectDataManager
from ui import app_icon
from ui.filterable_table.custom_table_view import CustomTableView
from units.units_combo_box import UnitsComboBox
from units import STANDARD_QUANTITIES

import pandas as pd


class FilterableTable(QFrame):
    column_unit_change = pyqtSignal(int, str, str)  # column index, column header and new unit

    # Inherited variables

    # Project
    # None

    # Module
    # None

    # Initialisation Methods
    # None

    def __init__(
        self,
        parent: QObject,
        project: ProjectDataManager,
        df: pd.DataFrame,
        column_specs: list[ColumnSpec],
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.project: ProjectDataManager = project

        # Set module variables
        self.df: pd.DataFrame = df
        self.column_specs: list[ColumnSpec] = column_specs
        self.arithmetic_ops_src_model: str = "full"

        # Initialisation methods
        self._build_ui()
        self._connect_signals()

    #--------Private UI--------

    def _build_ui(self) -> None:
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.widgets_frame = QFrame(self)
        self.main_layout.addWidget(self.widgets_frame)
        self.widgets_layout = QHBoxLayout(self.widgets_frame)

        self.decimals_container = QHBoxLayout()
        self.decimals_check_box = QCheckBox("Round decimals")
        self.decimals_check_box.setCheckState(Qt.CheckState.Checked)
        self.decimal_limit_spin = QSpinBox()
        self.decimal_limit_spin.setValue(1)
        self.decimal_limit_spin.setMaximum(10000)
        self.decimal_limit_spin.setEnabled(True)
        self.decimals_container.addWidget(self.decimals_check_box)
        self.decimals_container.addWidget(self.decimal_limit_spin)
        self.widgets_layout.addLayout(self.decimals_container)
        self.widgets_layout.addStretch()

        self.decimal_limit_spin.setReadOnly(False)
        self.decimal_limit_spin.lineEdit().setReadOnly(False)
        self.decimal_limit_spin.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.decimal_limit_spin.setKeyboardTracking(False)

        self.filtering_radio_layout = QVBoxLayout()

        self.filter_options_label = QLabel("Apply arithmetic operations to:")
        self.filter_options_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.filtering_radio_layout.addWidget(self.filter_options_label)

        self.filtered_dataset_radio = QRadioButton("Filtered Dataset", self.widgets_frame)
        self.full_dataset_radio = QRadioButton("Full Dataset", self.widgets_frame)
        self.filtered_dataset_radio.setChecked(True)
        self.filter_options_group = QButtonGroup(self)
        self.filter_options_group.addButton(self.filtered_dataset_radio)
        self.filter_options_group.addButton(self.full_dataset_radio)
        self.filter_options_group.buttonClicked.connect(self._on_radio_button_change)

        self.radio_btn_layout = QHBoxLayout()
        self.radio_btn_layout.addWidget(self.full_dataset_radio)
        self.radio_btn_layout.addWidget(self.filtered_dataset_radio)
        self.filtering_radio_layout.addLayout(self.radio_btn_layout)

        self.widgets_layout.addLayout(self.filtering_radio_layout)

        self.table_frame = QFrame(self)
        self.table_layout = QVBoxLayout(self.table_frame)
        self.table_layout.setContentsMargins(0, 0, 0, 0)
        self.table_layout.setSpacing(0)
        self.main_layout.addWidget(self.table_frame)

        self.custom_table_view = CustomTableView(
            self,
            self.project,
            self.df,
            self.column_specs,
            self.decimals_check_box,
            self.decimal_limit_spin,
        )

        self.table_layout.addWidget(self.custom_table_view, 1)

        self.clear_filters_btn = QPushButton("Clear all filters")
        self.clear_filters_btn.setIcon(app_icon("mdi.filter-off-outline"))
        self.clear_filters_btn.setEnabled(False)
        self.clear_filters_btn.clicked.connect(self._on_clear_all_filters)
        self.widgets_layout.insertWidget(1, self.clear_filters_btn)

    def _connect_signals(self) -> None:
        self.decimal_limit_spin.valueChanged.connect(self.filterable_table_refresh)
        self.decimals_check_box.toggled.connect(self.filterable_table_refresh)
        self.custom_table_view.horizontalHeader().sectionResized.connect(
            lambda *_: self._sync_units_table_column_widths()
        )
        self.custom_table_view.horizontalScrollBar().valueChanged.connect(
            self._sync_units_horizontal_scroll
            )
        self.custom_table_view.proxy_model.filters_changed.connect(
            self._update_clear_filters_button
            )

    def _create_or_update_units_combos(self) -> None:
        if hasattr(self, "units_table"):
            self.table_layout.removeWidget(self.units_table)
            self.units_table.deleteLater()

        self.units_table = QTableWidget(self.table_frame)
        column_count = self.df.shape[1]
        self.units_table.setColumnCount(column_count)
        self.units_table.setRowCount(1)
        self.units_table.setVerticalHeaderLabels([""])
        self.units_table.horizontalHeader().hide()

        for i in range(column_count):
            spec = self.column_specs[i]
            quantity = STANDARD_QUANTITIES.get(spec.quantity_key)
            if quantity is None or not quantity.is_numeric:
                continue
            units_combo = UnitsComboBox(spec.quantity_key, self.project.current_unit_system)
            if spec.unit:
                unit_idx = units_combo.findText(spec.unit)
                if unit_idx >= 0:
                    units_combo.setCurrentIndex(unit_idx)
            units_combo.currentIndexChanged.connect(
                lambda _, idx=i: self._on_units_change(idx)
            )
            self.units_table.setCellWidget(0, i, units_combo)
        self.table_layout.insertWidget(0, self.units_table)

        self.units_table.resizeRowsToContents()
        row_height = self.units_table.rowHeight(0)
        frame = 2 * self.units_table.frameWidth()
        self.units_table.setFixedHeight(row_height + frame)
        self.units_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.units_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def _on_clear_all_filters(self) -> None:
        self.custom_table_view.proxy_model.clear_all_filters()
        self.project.mark_modified()

    def _on_radio_button_change(self, button: QRadioButton) -> None:
        use_filtered = button is self.filtered_dataset_radio
        self.custom_table_view.proxy_model.use_filtered_rows_for_stats = use_filtered
        self.arithmetic_ops_src_model = "filtered" if use_filtered else "full"

    def _on_units_change(self, idx: int) -> None:
        combo = self.sender()
        if not isinstance(combo, UnitsComboBox):
            return

        spec = self.column_specs[idx]
        new_unit = combo.currentText()
        self.column_specs[idx] = ColumnSpec(spec.name, spec.quantity_key, new_unit)
        self.filterable_table_refresh()
        self.column_unit_change.emit(idx, spec.name, new_unit)

    def _sync_units_horizontal_scroll(self, value: int) -> None:
        if not hasattr(self, "units_table"):
            return
        self.units_table.horizontalScrollBar().setValue(value)

    def _sync_units_table_column_widths(self) -> None:
        if not hasattr(self, "units_table"):
            return

        data_cols = self.custom_table_view.pandas_model.columnCount()
        units_cols = self.units_table.columnCount()
        sync_cols = min(data_cols, units_cols)

        for i in range(sync_cols):
            column_width = self.custom_table_view.columnWidth(i)
            self.units_table.setColumnWidth(i, column_width)

        v_header_width = self.custom_table_view.verticalHeader().width()
        self.units_table.verticalHeader().setFixedWidth(v_header_width)

    def _update_clear_filters_button(self) -> None:
        has_filters = bool(self.custom_table_view.proxy_model.active_filters)
        self.clear_filters_btn.setEnabled(has_filters)

    #--------Public API--------

    def filterable_table_refresh(self) -> None:
        self.custom_table_view.pandas_model.refresh_display()
        self._sync_units_table_column_widths()

    def reload_view_data(
        self,
        df: pd.DataFrame,
        column_specs: list[ColumnSpec],
        column_filters: dict | None = None,
        ) -> None:
        self.df = df
        self.column_specs = column_specs

        self.custom_table_view.apply_dataframe(df, column_specs, column_filters)
        self._create_or_update_units_combos()
        self._sync_units_table_column_widths()
        self._update_clear_filters_button()
