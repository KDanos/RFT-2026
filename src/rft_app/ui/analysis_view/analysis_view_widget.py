import pandas as pd
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from model.canonical_names import (CANONICAL_EXCESS_PRESSURE, CANONICAL_FORMATION_PRESSURE,
    CANONICAL_VERTICAL_DEPTH,)
from model.fluid_model import Fluid
from model.view_state import ViewWidgetSidebar
from project import AnalysisObject, AnalysisView, ProjectDataManager
from ui.analysis_view.new_fluid_dialog import NewFluidDialog
from ui.filterable_table.filterable_table import FilterableTable
from ui.filterable_table.proxy_model import ProxyFilterModel
from ui.main_window.project_signals import ProjectSignals

from .analysis_view_data_manager import (calculate_excess_pressure_column,
    refresh_view_object_from_column_tree_selection,)
from .graphical_frame import GraphicalFrame
from .graphical_sidebar import GraphicalSidebar
from .tabular_sidebar import TabularSidebar


class AnalysisViewWidget(QWidget):
    # Inherited variables
    # None

    def __init__(
        self,
        parent: QWidget,
        project: ProjectDataManager,
        analysis: AnalysisObject,
        analysis_view_object: AnalysisView,
        signals: ProjectSignals,
        ) -> None:
        super().__init__(parent)

        # Set project variables
        self.project: ProjectDataManager = project
        self.analysis: AnalysisObject = analysis
        self.view: AnalysisView = analysis_view_object
        self.signals: ProjectSignals = signals
        self.sidebar_summary: ViewWidgetSidebar = self.view.sidebar

        # Set module variables
        self.new_fluid_dialog: NewFluidDialog | None = None
        self.visible_fluids: list[Fluid] = list(self.view.sidebar.visible_fluids)

        # Initialisation methods
        self._build_ui()
        self._connect_signals()

    #--------Private UI--------

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)

        self.tabular_sidebar = TabularSidebar(
            parent = self, 
            project = self.project, 
            analysis = self.analysis, 
            view = self.view,
            signals = self.signals)

        self._load_filterable_table()
        self.proxy = self.filterable_table.custom_table_view.proxy_model

        self.graphical_frame = GraphicalFrame(
            parent=self,
            project=self.project,
            col_specs=self.view.column_specs,
            view=self.view,
            signals=self.signals,
            )

        self.graphical_sidebar = GraphicalSidebar(
            self,
            self.project,
            self.view.column_specs,
            self.signals,
            )

        # Splitter definition
        self.graphical_row_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.graphical_row_splitter.addWidget(self.graphical_sidebar)
        self.graphical_row_splitter.addWidget(self.graphical_frame)
        self.graphical_row_splitter.setSizes([1000, 5000])

        self.tabular_row_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.tabular_row_splitter.addWidget(self.tabular_sidebar)
        self.tabular_row_splitter.addWidget(self.filterable_table)
        self.tabular_row_splitter.setSizes([1000, 5000])

        self.main_frame_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_frame_splitter.addWidget(self.graphical_row_splitter)
        self.main_frame_splitter.addWidget(self.tabular_row_splitter)
        self.main_frame_splitter.setSizes([5000, 2000])
        self.main_frame_splitter.setStretchFactor(0, 1)
        self.main_frame_splitter.setStretchFactor(1, 1)

        main_layout.addWidget(self.main_frame_splitter)

        # Check if the excess pressure column should be calculated.
        ref_fluid = self.graphical_sidebar.ref_fluid_combo.currentData()
        self._on_reference_fluid_change(ref_fluid)

        # Pass the filtered dataframe to the plots
        self._pass_df_to_plots()

        # Ensure the series are plotted on load
        self.graphical_sidebar.define_scatters_for_plotting()

    def _connect_signals(self) -> None:
        self.tabular_sidebar.view_df_changed.connect(self._on_view_df_change)
        self.filterable_table.column_unit_change.connect(self._on_column_unit_change)
        self.proxy.filters_changed.connect(self._pass_df_to_plots)
        self.proxy.filters_changed.connect(self.graphical_sidebar.define_scatters_for_plotting)
        self.graphical_sidebar.reference_fluid_changed.connect(self._on_reference_fluid_change)

    def _load_filterable_table(self) -> None:
        analysis_columns = self.tabular_sidebar.selected_analysis_columns()
        user_columns = self.tabular_sidebar.selected_user_columns()
        
        refresh_view_object_from_column_tree_selection(
            self.view, 
            self.analysis, 
            self.project, 
            analysis_columns,
            user_columns
            )
        self.filterable_table = FilterableTable(
            self, self.project, self.view.df, self.view.column_specs
            )
        self.filterable_table.reload_view_data(
            self.view.df, self.view.column_specs, self.view.column_filters
            )

    def _on_column_unit_change(self, col: int, header: str, unit: str) -> None:
        chart_headers = {
            CANONICAL_VERTICAL_DEPTH,
            CANONICAL_FORMATION_PRESSURE,
            CANONICAL_EXCESS_PRESSURE,
        }
        if header in chart_headers:
            for plot in [
                self.graphical_frame.pressure_chart,
                self.graphical_frame.xs_pressure_chart
            ]:
                plot._extract_quantity_and_units()
                plot._format_chart()

        self._pass_df_to_plots()
        self.graphical_sidebar.define_scatters_for_plotting()

        self.project.mark_modified()

    def _on_reference_fluid_change(self, reference_fluid: Fluid | None) -> None:
        calculate_excess_pressure_column(self.view.df, reference_fluid)

        # Make the excess pressure chart visible
        show_xs = reference_fluid is not None
        self.graphical_frame.xs_pressure_frame.setVisible(show_xs)
        self.graphical_frame.xs_pressure_chart.setVisible(show_xs)

        # Update the table
        self.filterable_table.reload_view_data(
            self.view.df,
            self.view.column_specs,
            self.view.column_filters,
            )

        # Ensure that all plots are refreshed (cheating, we only need to refresh the xs-pressure plot)
        self._pass_df_to_plots()

        self.graphical_sidebar.define_scatters_for_plotting()

        self.project.mark_modified()

    def _on_view_df_change(self) -> None:
        # Extract the names of the columns selected from the tree
        analysis_columns = self.tabular_sidebar.selected_analysis_columns()
        user_columns = self.tabular_sidebar.selected_user_columns()

        # Rebuild the persisted AnalysisView (df and column specs)
        refresh_view_object_from_column_tree_selection(
            self.view, 
            self.analysis, 
            self.project, 
            analysis_columns,
            user_columns
            )

        # Recalculate the excess pressure values
        calculate_excess_pressure_column(self.view.df, self.graphical_sidebar.ref_fluid)

        # Identifiers must match the new view.df before anything triggers scatter
        self.graphical_sidebar.populate_identifier_combo(self.graphical_sidebar.primary_identifier_combo)
        self.graphical_sidebar.populate_identifier_combo(self.graphical_sidebar.secondary_identifier_combo)
        
        # Load the rebuild view into the filterable table
        self.filterable_table.reload_view_data(
            self.view.df,
            self.view.column_specs,
            self.view.column_filters,
        )

        # Push the changes to the plots
        self._pass_df_to_plots()
        self.project.mark_modified()

    def _pass_df_to_plots(self) -> None:
        df = self.extract_visible_df_from_proxy()
        for plot in [
            self.graphical_frame.pressure_chart,
            self.graphical_frame.xs_pressure_chart]:

            # Pass on the updated df from the proxy model
            plot.df = df
            # Update all items
            plot.refresh_self()
        
        #Sync the y-axis of the plots
        self.graphical_frame.fit_and_sync_y_from_pressure_plots()


    #--------Public API--------

    def extract_visible_df_from_proxy(self, proxy: ProxyFilterModel | None = None) -> pd.DataFrame:
        # Default to avoid finding the proxy when this method is called from other modules
        if proxy is None:
            proxy = self.proxy

        source = proxy.sourceModel()
        rows = [
            proxy.mapToSource(proxy.index(r, 0)).row()
            for r in range(proxy.rowCount())
        ]
        return source.df.iloc[rows]

    def on_project_units_changed(self) -> None:
        if self.new_fluid_dialog is not None:
            self.new_fluid_dialog.on_project_units_changed()

    def refresh_self_after_dataset_change(self) -> None:
        # Rebuild the tabular sidebar
        self.tabular_sidebar.build_analysis_data_tree()
        self.tabular_sidebar.connect_analysis_data_tree_signals()

        # Rebuild the primary and secondary series identifiers of the GUI sidebar
        self.graphical_sidebar.populate_identifier_combo(
            self.graphical_sidebar.primary_identifier_combo
            )
        self.graphical_sidebar.populate_identifier_combo(
            self.graphical_sidebar.secondary_identifier_combo
            )
        # Ensure that the plots are re-generated with no identifiers
        self.graphical_sidebar.define_scatters_for_plotting()

        # Update the view widget
        self._on_view_df_change()