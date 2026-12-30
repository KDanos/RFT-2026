"""Project data loader: mapping, clipboard parse, QuantityComboBox, import."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QCheckBox, QDialog, QMessageBox, QTableWidget, QTableWidgetItem

COMMON_MODULES = Path(__file__).resolve().parents[2]
if str(COMMON_MODULES) not in sys.path:
    sys.path.insert(0, str(COMMON_MODULES))
SRC_ROOT = Path(__file__).resolve().parents[3]
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from model_classes import ColumnSpec  # noqa: E402
from project_data_loader import ProjectDataLoader  # noqa: E402
from units.quantity_combo_box import QuantityComboBox  # noqa: E402
from units.units_combo_box import UnitsComboBox  # noqa: E402
from units.units_manager import FIELD_UNITS, STANDARD_QUANTITIES  # noqa: E402
from units.units_normalisation import normalise_from_user_units  # noqa: E402
from utilities import check_against_canonical_names, unique_name  # noqa: E402


TAB_TABLE = "Depth\tPressure\tNote\n1.0\t14.7\thello\n2.0\t15.0\tworld\n"
FIELD_LENGTH_M = 0.3048  # 1 ft in metres
RESERVED_CANONICAL_NAMES = frozenset({
    "Vertical Depth",
    "Formation Pressure",
    "Excess Pressure",
    })
USER_IMPORT_SUFFIX = "user import"
CANONICAL_VERTICAL_DEPTH = "Vertical Depth"
CANONICAL_FORMATION_PRESSURE = "Formation Pressure"


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def message_boxes(monkeypatch) -> list[tuple[str, str, str]]:
    calls: list[tuple[str, str, str]] = []

    def _record(kind: str):
        def _fn(parent, title, text, *args, **kwargs):
            calls.append((kind, str(title), str(text)))
            return QMessageBox.StandardButton.Ok
        return _fn

    monkeypatch.setattr(QMessageBox, "information", _record("information"))
    monkeypatch.setattr(QMessageBox, "warning", _record("warning"))
    return calls


@pytest.fixture
def loader(qapp, message_boxes) -> ProjectDataLoader:
    dlg = ProjectDataLoader(
        project_unit_system=FIELD_UNITS,
        application_canonical_names=RESERVED_CANONICAL_NAMES,
        application_user_import_suffix=USER_IMPORT_SUFFIX,
        )
    yield dlg
    dlg.close()


def _paste(dlg: ProjectDataLoader, text: str) -> None:
    QApplication.clipboard().setText(text)
    dlg._parse_data()


def _quantity_combo(dlg: ProjectDataLoader, col: int) -> QuantityComboBox:
    widget = dlg.mapping_table.cellWidget(0, col)
    assert isinstance(widget, QuantityComboBox)
    return widget


def _units_combo(dlg: ProjectDataLoader, col: int) -> UnitsComboBox:
    widget = dlg.mapping_table.cellWidget(1, col)
    assert isinstance(widget, UnitsComboBox)
    return widget


def _map_column(
    dlg: ProjectDataLoader,
    col: int,
    quantity_key: str,
    name: str,
    unit: str | None = None,
    ) -> None:
    _quantity_combo(dlg, col).set_default(quantity_key)
    if unit is not None:
        units = _units_combo(dlg, col)
        idx = units.findText(unit)
        assert idx >= 0, f"Unit {unit!r} missing for {quantity_key}"
        units.setCurrentIndex(idx)
    dlg.mapping_table.setItem(2, col, QTableWidgetItem(name))


def _accept_preview(monkeypatch) -> None:
    monkeypatch.setattr(
        ProjectDataLoader,
        "_create_the_dataframe_preview_table",
        lambda self, dataframe, name: QDialog.DialogCode.Accepted,
        )


def _reject_preview(monkeypatch) -> None:
    monkeypatch.setattr(
        ProjectDataLoader,
        "_create_the_dataframe_preview_table",
        lambda self, dataframe, name: QDialog.DialogCode.Rejected,
        )


#--------Shared naming helpers--------

def test_check_against_canonical_names_suffixes_reserved_headers() -> None:
    assert check_against_canonical_names(
        "Depth", RESERVED_CANONICAL_NAMES, USER_IMPORT_SUFFIX
        ) == "Depth"
    assert check_against_canonical_names(
        f"  {CANONICAL_VERTICAL_DEPTH}  ",
        RESERVED_CANONICAL_NAMES,
        USER_IMPORT_SUFFIX,
        ) == f"{CANONICAL_VERTICAL_DEPTH} ({USER_IMPORT_SUFFIX})"
    assert check_against_canonical_names(
        CANONICAL_FORMATION_PRESSURE,
        RESERVED_CANONICAL_NAMES,
        USER_IMPORT_SUFFIX,
        ) == f"{CANONICAL_FORMATION_PRESSURE} ({USER_IMPORT_SUFFIX})"


def test_unique_name_keeps_free_name_and_suffixes_taken_name() -> None:
    assert unique_name("Depth", []) == "Depth"
    assert unique_name("Depth", ["Depth"]) == "Depth_0"
    assert unique_name("Depth", ["Depth", "Depth_0"]) == "Depth_1"


#--------Loader helper methods--------

def test_define_column_names_defaults_uniques_and_canonical(loader) -> None:
    table = QTableWidget(3, 4)
    table.setItem(2, 1, QTableWidgetItem("Depth"))
    table.setItem(2, 2, QTableWidgetItem("Depth"))
    table.setItem(2, 3, QTableWidgetItem(CANONICAL_VERTICAL_DEPTH))

    names = loader._define_column_names([1, 2, 3], table)

    assert names[0] == "Depth"
    assert names[1] == "Depth_0"
    assert names[2] == f"{CANONICAL_VERTICAL_DEPTH} ({USER_IMPORT_SUFFIX})"

    empty = QTableWidget(3, 2)
    assert loader._define_column_names([1], empty) == ["col_1"]


def test_create_column_specs_reads_quantity_combo_key(loader) -> None:
    _paste(loader, TAB_TABLE)
    _map_column(loader, 1, "length", "Depth", "ft")
    _map_column(loader, 2, "pressure", "Pressure", "psi")
    specs = loader._create_column_specs([1, 2], loader.mapping_table, ["Depth", "Pressure"])
    assert specs == [
        ColumnSpec("Depth", "length", "ft"),
        ColumnSpec("Pressure", "pressure", "psi"),
        ]


def test_create_column_specs_rejects_ignore(loader) -> None:
    _paste(loader, TAB_TABLE)
    with pytest.raises(ValueError, match="invalid or missing quantity"):
        loader._create_column_specs([1], loader.mapping_table, ["Depth"])


def test_populate_data_rows_normalises_skips_and_logs(loader) -> None:
    specs = [
        ColumnSpec("Depth", "length", "ft"),
        ColumnSpec("Pressure", "pressure", "psi"),
        ColumnSpec("Note", "text", ""),
        ]
    rows_in = [
        ["1.0", "14.7", "hello"],
        ["skip", "skip", "skip"],
        ["bad", "", "world"],
        ]
    rows, log = loader._populate_data_rows(rows_in, {1}, [1, 2, 3], specs)

    assert len(rows) == 2
    assert rows[0][0] == pytest.approx(FIELD_LENGTH_M)
    assert rows[0][1] == pytest.approx(normalise_from_user_units("psi", "pressure", 14.7))
    assert rows[0][2] == "hello"
    assert rows[1][0] is None
    assert rows[1][1] is None
    assert rows[1][2] == "world"
    assert any(entry.old_value == "bad" for entry in log)


#--------Dialog mapping / QuantityComboBox--------

def test_empty_loader_builds_placeholder_mapping_with_ignore_default(loader) -> None:
    assert loader.mapping_table.columnCount() == 6  # ignore col + 5 placeholders
    combo = _quantity_combo(loader, 1)
    assert combo.currentText() == "Ignore"
    assert combo.current_quantity() is None
    assert combo.current_quantity_key() == ""
    assert _units_combo(loader, 1).count() == 0


def test_quantity_combo_lists_ignore_then_alphabetical_quantities(loader) -> None:
    combo = _quantity_combo(loader, 1)
    labels = [combo.itemText(i) for i in range(combo.count())]
    assert labels[0] == "Ignore"
    quantity_labels = labels[1:]
    expected = sorted(
        (q.label for q in STANDARD_QUANTITIES.values()),
        key=str.casefold,
        )
    assert quantity_labels == expected
    length_idx = combo.findText("Length")
    assert isinstance(combo.itemData(length_idx), type(STANDARD_QUANTITIES["length"]))
    assert combo.itemData(length_idx).key == "length"


def test_changing_quantity_fills_project_default_units(loader) -> None:
    _paste(loader, TAB_TABLE)
    _quantity_combo(loader, 1).set_default("length")
    units = _units_combo(loader, 1)
    assert units.count() > 0
    default_unit = FIELD_UNITS.units_by_quantity["length"]
    assert units.currentText() == default_unit

    _quantity_combo(loader, 1).setCurrentIndex(_quantity_combo(loader, 1).findText("Ignore"))
    assert _units_combo(loader, 1).count() == 0


def test_parse_tab_clipboard_pads_ragged_rows_and_rebuilds_mapping(loader) -> None:
    _paste(loader, "A,B\n1\n2,3,4\n")
    assert loader.data_rows
    width = len(loader.data_rows[0])
    assert all(len(row) == width for row in loader.data_rows)
    assert loader.mapping_table.columnCount() == width + 1
    assert isinstance(loader.mapping_table.cellWidget(0, 1), QuantityComboBox)
    assert loader.preview_table.item(0, 1) is not None


def test_parse_tab_separated_clipboard(loader) -> None:
    _paste(loader, TAB_TABLE)
    assert loader.data_rows[0] == ["Depth", "Pressure", "Note"]
    assert loader.data_rows[1] == ["1.0", "14.7", "hello"]
    assert loader.preview_table.rowCount() == 3
    assert loader.preview_table.item(1, 1).text() == "1.0"


def test_empty_clipboard_warns(loader, message_boxes) -> None:
    QApplication.clipboard().setText("   ")
    loader._parse_data()
    assert any(kind == "warning" and "Clipboard is empty" in title for kind, title, _ in message_boxes)
    assert loader.data_rows == []


def test_headers_from_row_1_copies_and_clears_names(loader) -> None:
    _paste(loader, TAB_TABLE)
    headers_query = loader.mapping_table.cellWidget(2, 0)
    assert isinstance(headers_query, QCheckBox)
    headers_query.setChecked(True)
    assert loader.mapping_table.item(2, 1).text() == "Depth"
    assert loader.mapping_table.item(2, 2).text() == "Pressure"
    headers_query.setChecked(False)
    assert loader.mapping_table.item(2, 1).text() == ""


def test_row_limit_and_show_all(loader) -> None:
    lines = ["H1\tH2"] + [f"{i}\t{i}" for i in range(20)]
    _paste(loader, "\n".join(lines))
    assert loader.preview_table.rowCount() == 12
    loader.show_all_data_radio.setChecked(True)
    assert loader.preview_table.rowCount() == 21
    loader.row_limit_spin.setValue(5)
    assert loader.show_all_data_radio.isChecked() is False
    assert loader.preview_table.rowCount() == 5


def test_decimal_rounding_toggle_updates_preview(loader) -> None:
    _paste(loader, "Val\n1.2345\n")
    loader.decimals_check_box.setChecked(True)
    loader.decimal_limit_spin.setValue(1)
    loader._round_decimal_points_in_preview_table()
    assert loader.preview_table.item(1, 1).text() == "1.2"
    loader.decimals_check_box.setChecked(False)
    assert loader.preview_table.item(1, 1).text() == "1.2345"


def test_column_width_sync_after_parse(loader) -> None:
    _paste(loader, TAB_TABLE)
    loader.mapping_table.setColumnWidth(1, 180)
    loader._sync_initial_table_column_width()
    assert loader.preview_table.columnWidth(1) == loader.mapping_table.columnWidth(1)


#--------Import path--------

def test_import_without_data_shows_message(loader, message_boxes, monkeypatch) -> None:
    _accept_preview(monkeypatch)
    assert loader._create_dataframe() is None
    assert any("No data was selected" in text for _, _, text in message_boxes)


def test_import_with_all_columns_ignored_shows_message(loader, message_boxes, monkeypatch) -> None:
    _accept_preview(monkeypatch)
    _paste(loader, TAB_TABLE)
    assert loader._create_dataframe() is None
    assert any("No columns have been selected" in text for _, _, text in message_boxes)


def test_successful_import_normalises_and_stores_metadata(loader, monkeypatch) -> None:
    _accept_preview(monkeypatch)
    _paste(loader, TAB_TABLE)
    _map_column(loader, 1, "length", "Depth", "ft")
    _map_column(loader, 2, "pressure", "Pressure", "psi")
    _map_column(loader, 3, "text", "Note")
    loader.name_line_edit.setText("Well A")
    loader.user_comment_edit.setPlainText("first load")

    df = loader._create_dataframe()

    assert df is not None
    assert list(df.columns) == ["Depth", "Pressure", "Note"]
    assert df.loc[1, "Depth"] == pytest.approx(FIELD_LENGTH_M)
    assert loader.imported_name == "Well A"
    assert loader.user_comment == "first load"
    assert [spec.quantity_key for spec in loader.imported_column_specs] == [
        "length", "pressure", "text",
        ]
    assert loader.result() == QDialog.DialogCode.Accepted


def test_ignored_column_and_row_are_excluded(loader, monkeypatch) -> None:
    _accept_preview(monkeypatch)
    _paste(loader, TAB_TABLE)
    _map_column(loader, 1, "length", "Depth", "ft")
    _map_column(loader, 2, "pressure", "Pressure", "psi")
    loader.preview_table.item(1, 0).setCheckState(Qt.CheckState.Checked)

    df = loader._create_dataframe()

    assert df is not None
    assert list(df.columns) == ["Depth", "Pressure"]
    assert len(df) == 1
    assert df.loc[0, "Depth"] == pytest.approx(2.0 * FIELD_LENGTH_M)


def test_preview_cancel_clears_import_state(loader, monkeypatch) -> None:
    _reject_preview(monkeypatch)
    _paste(loader, TAB_TABLE)
    _map_column(loader, 1, "length", "Depth", "ft")
    _map_column(loader, 2, "pressure", "Pressure", "psi")
    _map_column(loader, 3, "text", "Note")

    assert loader._create_dataframe() is None
    assert loader.imported_df is None
    assert loader.imported_column_specs == []
    assert loader.imported_name == ""
    assert loader.result() != QDialog.DialogCode.Accepted


def test_all_null_imported_row_is_dropped_and_logged(loader, monkeypatch) -> None:
    _accept_preview(monkeypatch)
    _paste(loader, "Depth\n\nbad\n3\n")
    _map_column(loader, 1, "length", "Depth", "ft")

    df = loader._create_dataframe()

    assert df is not None
    assert len(df) == 1
    assert df.loc[0, "Depth"] == pytest.approx(3.0 * FIELD_LENGTH_M)
    assert any("removed" in entry.message for entry in loader.info_log)


def test_canonical_header_is_renamed_on_import(loader, monkeypatch) -> None:
    _accept_preview(monkeypatch)
    _paste(loader, f"{CANONICAL_VERTICAL_DEPTH}\n10\n")
    _map_column(loader, 1, "length", CANONICAL_VERTICAL_DEPTH, "ft")

    df = loader._create_dataframe()

    assert df is not None
    assert list(df.columns) == [f"{CANONICAL_VERTICAL_DEPTH} ({USER_IMPORT_SUFFIX})"]
