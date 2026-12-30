from PyQt6.QtCore import QPoint, Qt, QSignalBlocker, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (QDialog, QFrame, QMenu, QMessageBox, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,)

from model_classes import ColumnSpec
from project import AnalysisObject, AnalysisView, ProjectDataManager
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ui.analysis_view import AnalysisViewWidget
from utilities import brand_window_icon, check_against_canonical_names, unique_name
from model.canonical_names import RESERVED_CANONICAL_NAMES, USER_IMPORT_SUFFIX
from ui.analysis_view.analysis_view_data_manager import add_user_column, equation_to_series
from ui.main_window.project_signals import ProjectSignals
from ui.widgets import Calculator, DataframeTree
from ui.widgets.dialog_edit_analysis_dataset import DialogEditViewAnalysisDataSet
from utilities_old import make_tree_item_checkable

class TabularSidebar(QFrame):
    view_df_changed = pyqtSignal()

    # Inherited variables
    # None

    def __init__(
        self,
        parent: QWidget | None = None,
        project: ProjectDataManager | None = None,
        analysis: AnalysisObject | None = None,
        view: AnalysisView | None = None,
        signals: ProjectSignals | None = None,
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.project: ProjectDataManager | None = project
        self.analysis: AnalysisObject | None = analysis
        self.view: AnalysisView | None = view
        self.signals: ProjectSignals | None = signals

        # Set module variables
        self.main_layout: QVBoxLayout
        self.analysis_data_tree: DataframeTree
        self.user_data_tree: QTreeWidget
        self.view_widget: AnalysisViewWidget | None = self.parent()

        # Initialisation methods
        self._build_ui()
        self._connect_signals()

    #--------Private UI--------

    def _build_ui(self) -> None:
        self.main_layout = QVBoxLayout(self)
        self.build_analysis_data_tree()
        self.build_user_data_tree()

    def _connect_signals(self) -> None:
        self.connect_analysis_data_tree_signals()

    def _delete_user_column(self, item: QTreeWidgetItem) -> None:
        name = item.data(0, Qt.ItemDataRole.UserRole)

        # Message window to confirm deletion
        box = QMessageBox(self)
        box.setWindowIcon(brand_window_icon())
        box.setWindowTitle("Confirm Deletion")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(f"Please confirm deletion of the column {name}.")
        box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        box.button(QMessageBox.StandardButton.Ok).setText("Delete")
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        confirm = box.exec()
        if confirm != QMessageBox.StandardButton.Ok:
            return

        # Remove the column from the SSOT view object
        if self.view.user_dataset is None:
            return
        df = self.view.user_dataset.dataframe
        df.drop(columns=[name], inplace=True)
        # Remove the tree item
        with QSignalBlocker(self.user_data_tree):
            item.parent().removeChild(item)

        # Remove the corresponding column_spec
        specs = self.view.user_dataset.column_specs
        specs[:] = [s for s in specs if s.name != name]

        self.signals.user_dataset_changed.emit()
        self.view_df_changed.emit()
        self.project.mark_modified()

    def _initiate_rename_user_column(self, item: QTreeWidgetItem) -> None:
        item.treeWidget().editItem(item, 0)

    def _make_items_not_selectable(
        self,
        tree: QTreeWidget,
        node: QTreeWidgetItem,
        count: int,
        ) -> None:
        for i in range(count):
            item = node.child(i)
            item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)

    def _on_analysis_columns_selection_change(
        self,
        item: QTreeWidgetItem,
        column: int,
        ) -> None:
        if column != 0:
            return
        if item.parent() is not self.analysis_data_tree.columns_level:
            return
        index = item.parent().indexOfChild(item)
        if index <= 1:
            with QSignalBlocker(self.analysis_data_tree):
                item.setCheckState(0, Qt.CheckState.Checked)
                return
        self.view_df_changed.emit()

    def _on_change_analysis_dataset_requested(self) -> None:
        dlg = DialogEditViewAnalysisDataSet(
            parent=self,
            project=self.project,
            analysis=self.analysis,
            signals=self.signals,
            )
        dlg.exec()

    def _on_data_tree_context_menu_requested(self, position: QPoint) -> None:
        tree = self.analysis_data_tree
        self.actionChangeAnalysisDataset = QAction("Change Analysis Dataset", tree)
        self.actionChangeAnalysisDataset.triggered.connect(
            self._on_change_analysis_dataset_requested
            )
        menu = QMenu(tree)
        menu.addAction(self.actionChangeAnalysisDataset)
        pos = tree.mapToGlobal(position)
        menu.exec(pos)

    def _on_new_user_column_requested(self) -> None:
        column_names_analysis = [header for header in self.analysis.analysis_dataset.dataframe.columns]
        column_names_user = (
            list(self.view.user_dataset.dataframe.columns)
            if self.view.user_dataset is not None
            else []
            )
        column_names = column_names_analysis+column_names_user
        
        calc = Calculator(
            parent = self,
            column_names = column_names,
            taken_names = column_names, 
            unit_system= self.project.current_unit_system)
        if calc.exec()!=QDialog.DialogCode.Accepted:
            return
        name = calc.returned_name
        quantity_key = calc.returned_quantity.key if calc.returned_quantity is not None else None
        unit = calc.returned_unit
        equation = calc.returned_equation
        
        # Create a pandas series from a string
        combined_df = self.analysis.analysis_dataset.dataframe
        if self.view.user_dataset is not None:
            combined_df = combined_df.join(self.view.user_dataset.dataframe)
        
        new_series = equation_to_series(equation, combined_df)

        name = add_user_column(
            view=self.view,
            name=name,
            quantity_key=quantity_key,
            unit=unit,
            series = new_series,
            )
        
        self.build_user_data_tree()

        with QSignalBlocker(self.user_data_tree):
            top = self.user_data_tree.top_node
            for i in range(top.childCount()):
                item = top.child(i)
                if item.text(0) == name:
                    item.setCheckState(0, Qt.CheckState.Checked)
                    break

        self.signals.user_dataset_changed.emit()
        self.view_df_changed.emit()

        top = getattr(self.user_data_tree, "top_node", None)
        if top is not None:
            top.setExpanded(True)

    def _on_user_columns_selection_change(
        self,
        item: QTreeWidgetItem,
        column: int,
        ) -> None:
        if column != 0:
            return
        top = getattr(self.user_data_tree, "top_node", None)
        if top is None or item.parent() is not top:
            return
        self.view_df_changed.emit()

    def _on_user_data_header_context_menu_requested(self, position: QPoint) -> None:
        tree = self.user_data_tree
        self.actionAddColumn = QAction("Add column", tree)
        self.actionAddColumn.triggered.connect(self._on_new_user_column_requested)
        menu = QMenu(tree)
        menu.addAction(self.actionAddColumn)
        pos = tree.mapToGlobal(position)
        menu.exec(pos)

    def _on_user_data_item_context_menu_requested(self, position: QPoint) -> None:
        item = self.user_data_tree.itemAt(position)
        top = getattr(self.user_data_tree, "top_node", None)
        if item is None or top is None:
            return
        if item is not top and item.parent() is not top:
            return

        menu = QMenu(self.user_data_tree)

        # Define actions
        actionAdd = QAction("Add Column", self.user_data_tree)
        actionRename = QAction("Rename Column", self.user_data_tree)
        actionDelete = QAction("Delete Column", self.user_data_tree)
        
        # The "Add"action is available to all tree items
        menu.addAction(actionAdd)
        
        # Add additional actions to the columns items
        if item.parent() is self.user_data_tree.top_node:
            menu.addAction(actionRename)
            menu.addAction(actionDelete)

        # Assign slots to the actions
        actionAdd.triggered.connect(self._on_new_user_column_requested)
        actionRename.triggered.connect(lambda: self._initiate_rename_user_column(item))
        actionDelete.triggered.connect(lambda: self._delete_user_column(item))

        menu.exec(self.user_data_tree.viewport().mapToGlobal(position))

    def _on_user_data_tree_item_changed(self, item: QTreeWidgetItem, col: int) -> None:
        if col != 0:
            return
        top = getattr(self.user_data_tree, "top_node", None)
        if top is None or item.parent() is not top:
            return

        old_name = item.data(0, Qt.ItemDataRole.UserRole)
        # Action if the change is renaming
        if old_name is not None and old_name != item.text(0):
            self._rename_user_column(item)
            return
        else:
            # Action if the change is ticking/unticking of a column
            self._on_user_columns_selection_change(item, col)

    def _rename_user_column(self, item: QTreeWidgetItem) -> None:
        # Extract the old and new names
        old_name = item.data(0, Qt.ItemDataRole.UserRole)
        new_name = item.text(0)
        if (
            old_name is None
            or self.view.user_dataset is None
            or old_name == new_name
            ):
            return

        # Extract the SSOT object
        df = self.view.user_dataset.dataframe
        specs = self.view.user_dataset.column_specs
        # Ensure name uniqueness
        new_name = check_against_canonical_names(new_name, RESERVED_CANONICAL_NAMES, USER_IMPORT_SUFFIX)
        taken_analysis = list(self.view.analysis_object.analysis_dataset.dataframe.columns)
        taken_user = [name for name in df.columns if name != old_name]
        new_name = unique_name(new_name, taken_analysis + taken_user)

        # Update the name on the tree and its user role data
        with QSignalBlocker(self.user_data_tree):
            item.setText(0, new_name)
            item.setData(0, Qt.ItemDataRole.UserRole, new_name)

        # Rename the column in the user dataset
        df.rename(columns={old_name: new_name}, inplace=True)
        # Rename the columns in the user column specs
        for i, spec in enumerate(specs):
            if spec.name == old_name:
                specs[i] = ColumnSpec(
                    name=new_name,
                    quantity_key=spec.quantity_key,
                    unit=spec.unit,
                    )
                break
        # Update the filter spec dictionary to the new name
        filters = self.view.column_filters
        if old_name in filters:
            filters[new_name] = filters.pop(old_name)

        self.signals.user_dataset_changed.emit()
        self.view_df_changed.emit()
        self.project.mark_modified()

    #--------Public API--------

    def build_analysis_data_tree(self) -> None:
        old = getattr(self, "analysis_data_tree", None)
        if old:
            self.main_layout.removeWidget(old)
            old.deleteLater()

        analysis_dataset = self.analysis.analysis_dataset
        self.analysis_data_tree = DataframeTree(self, analysis_dataset, "Analysis Data")
        self.analysis_data_tree.header().setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
            )
        self.main_layout.addWidget(self.analysis_data_tree)
        with QSignalBlocker(self.analysis_data_tree):
            make_tree_item_checkable(self.analysis_data_tree.columns_level)
        self._make_items_not_selectable(
            self.analysis_data_tree,
            self.analysis_data_tree.columns_level,
            2,
            )
        self.sync_checkboxes_from_view(self.view)

    def build_user_data_tree(self) -> None:
        old = getattr(self, "user_data_tree", None)
        if old:
            self.main_layout.removeWidget(old)
            old.deleteLater()

        if self.view.user_dataset is None:
            self.user_data_tree = QTreeWidget(self)
            self.user_data_tree.setHeaderLabel("User Data")
            self.user_data_tree.addTopLevelItem(QTreeWidgetItem(["None"]))
        else:
            user_dataset = self.view.user_dataset
            # Create the tree, the header and top node
            self.user_data_tree = QTreeWidget(self)
            self.user_data_tree.setHeaderLabel("User Data")
            top_node = QTreeWidgetItem(["Columns"])
            self.user_data_tree.top_node = top_node
            self.user_data_tree.addTopLevelItem(top_node)

            # Add the user columns as tree widget items
            for header in user_dataset.dataframe.columns:
                tree_item = QTreeWidgetItem([header])
                top_node.addChild(tree_item)
                # Ensure the item is editable, to rename
                tree_item.setFlags(tree_item.flags() | Qt.ItemFlag.ItemIsEditable)
                # Add the name of the column as data to the item, to be extracted on rename
                tree_item.setData(0, Qt.ItemDataRole.UserRole, header)

            # Ensure the columns items are checkable reflect the previous user selection
            make_tree_item_checkable(top_node)
            self.sync_checkboxes_from_view(self.view)

        # Allow a menu on the tree (tied to the items)
        self.user_data_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.user_data_tree.customContextMenuRequested.connect(self._on_user_data_item_context_menu_requested)
        # Allow a menu on the header (to add columns)
        self.user_data_tree.header().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.user_data_tree.header().customContextMenuRequested.connect(self._on_user_data_header_context_menu_requested)
        # Remove the frame around the tree
        self.user_data_tree.setFrameShape(QFrame.Shape.NoFrame)
        # Wire the checkboxes of the items to the application
        self.user_data_tree.itemChanged.connect(self._on_user_data_tree_item_changed)
        # Add a stretch under the tree
        last = self.main_layout.itemAt(self.main_layout.count() - 1)
        if last is not None and last.spacerItem() is not None:
            self.main_layout.removeItem(last)
        self.main_layout.addWidget(self.user_data_tree)
        self.main_layout.addStretch()

    def connect_analysis_data_tree_signals(self) -> None:
        self.analysis_data_tree.itemChanged.connect(
            self._on_analysis_columns_selection_change
            )
        self.analysis_data_tree.header().customContextMenuRequested.connect(
            self._on_data_tree_context_menu_requested
            )

    def selected_analysis_columns(self) -> list[str]:
        names: list[str] = []
        columns_level = self.analysis_data_tree.columns_level
        for i in range(columns_level.childCount()):
            item = columns_level.child(i)
            if item.checkState(0) == Qt.CheckState.Checked:
                names.append(item.text(0))
        return names

    def selected_user_columns(self) -> list[str]:
        if self.view.user_dataset is None:
            return []
        names: list[str] = []
        columns_level = self.user_data_tree.top_node
        for i in range(columns_level.childCount()):
            item = columns_level.child(i)
            if item.checkState(0) == Qt.CheckState.Checked:
                names.append(item.text(0))
        return names

    def sync_checkboxes_from_view(self, view: AnalysisView) -> None:
        """Reflect which columns are currently in view.df on both trees."""
        in_view = set(view.df.columns)

        with QSignalBlocker(self.analysis_data_tree):
            columns_level = self.analysis_data_tree.columns_level
            for i in range(2, columns_level.childCount()):
                item = columns_level.child(i)
                checked = item.text(0) in in_view
                item.setCheckState(
                    0,
                    Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked,
                    )

        tree = getattr(self, "user_data_tree", None)
        if tree is None:
            return
        top = getattr(tree, "top_node", None)
        if top is None:
            return
        with QSignalBlocker(tree):
            for i in range(top.childCount()):
                item = top.child(i)
                checked = item.text(0) in in_view
                item.setCheckState(
                    0,
                    Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked,
                    )
