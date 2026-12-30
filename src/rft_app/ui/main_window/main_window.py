from datetime import datetime
from pathlib import Path
  
from PyQt6.QtCore import QSize, Qt, QSignalBlocker
from PyQt6.QtGui import QAction, QCloseEvent
from PyQt6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QSizePolicy, QSplitter, QTabWidget, QToolBar, QVBoxLayout, QWidget,)

from model import RESERVED_CANONICAL_NAMES, USER_IMPORT_SUFFIX
from project import AnalysisObject, AnalysisView, ProjectDataManager, load_project, save_project
from ui import app_icon, application_window_icon, load_qss, open_project_dialog, save_project_as
from ui.analysis_view import AnalysisViewWidget, insert_excess_pressure_column
from ui.main_window.analysis_workspace import AnalysisWorkspace
from ui.main_window.project_signals import ProjectSignals
from ui.main_window.sidebar import ProjectSidebar
from project_data_loader import ProjectDataLoader
from ui.widgets import DataLoaderDialogAnalysis, NewViewDialog
from units.custom_units_dialog import CustomUnitsDialog
from units.unit_conversion_dialog import UnitConversionDialog


class MainWindowKD(QMainWindow):
    # Inherited variables
    # None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Set project variables
        self.project: ProjectDataManager = ProjectDataManager()
        self.project_path: Path | None = None

        # Set module variables
        self.signals: ProjectSignals = ProjectSignals(self)

        # Initialisation methods
        self._build_ui()
        self._connect_signals()
        self._check_if_project_has_path()
        self._load_default_project_on_startup(
            "261027 Tested Data Load Merge and New Analysis KD"
            )

    #--------Private UI--------

    def _apply_loaded_project(self, project: ProjectDataManager, path: Path) -> None:
        self.project = project
        self.project_path = path
        self.setWindowTitle(f"CyPRES RFT Plotter - {path.name}")

        self.reset_units_combo()

        self.project_sidebar.set_project(self.project)
        self.project_sidebar.refresh()

        self.analysis_workspace.set_project(self.project)
        self.analysis_workspace.refresh_tabs_from_project()

        self.project.mark_clean()
        self._check_if_project_has_path()

    def _build_central_widget(self) -> None:
        central_widget = QWidget(self)
        hbox = QHBoxLayout(central_widget)
        self.mainSplitter = QSplitter()
        #Toolbar
        self._build_toolbar()

        #Create the Analysis WorkSpace
        self.analysis_workspace = AnalysisWorkspace(
            self,
            self.project,
            signals = self.signals,
            )

        # Create the Sidebar
        self.project_sidebar = ProjectSidebar(self.project, self.signals)
        #Status Bar

        #Manage the main splitter
        self.mainSplitter.addWidget(self.project_sidebar)
        self.mainSplitter.addWidget(self.analysis_workspace)
        hbox.addWidget(self.mainSplitter)
        self.mainSplitter.setSizes([1000, 5000])
        self.setCentralWidget(central_widget)

    def _build_menu_actions(self) -> None:
        #Open Project
        self.actionOpenProject = QAction("Open Project", self)
        self.actionOpenProject.setIcon(app_icon("fa5.folder-open"))
        #Save Action
        self.actionSaveProject = QAction("Save", self)
        self.actionSaveProject.setIcon(app_icon("fa5.save"))
        #Save As Action
        self.actionSaveAs = QAction("Save As", self)
        self.actionSaveAs.setIcon(app_icon("msc.save-as"))
        #Close Project Action
        self.actionCloseProject = QAction("Close Project", self)
        self.actionCloseProject.setIcon(app_icon("mdi6.close-outline"))
        #Exit Application Action
        self.actionExitApplication = QAction("Exit the Application", self)
        self.actionExitApplication.setIcon(app_icon("mdi.exit-to-app"))

        # Data actions
        self.actionLoadPressureData = QAction("Load Pressure Data", self)
        self.actionLoadPressureData.setIcon(app_icon("ph.upload-simple-fill"))
        self.actionLoadSampleData = QAction("Load Sample Data", self)
        self.actionLoadSampleData.setIcon(app_icon("mdi.flask-empty-plus-outline"))

        #Analysis actions
        self.actionNewAnalysis = QAction("Start a new analysis", self)
        self.actionNewAnalysis.setIcon(app_icon("mdi6.chart-scatter-plot"))

        # Settings actions (kept original spelling for API compatibility)
        self.actionChangeProjectUnits = QAction("Change Project Units", self)

        # Help actions
        self.actionAbout = QAction("About", self)
        self.actionContact_Us = QAction("Contact Us", self)

        # Unit converter
        self.actionLoadUnitConversionDialog = QAction("Unit Convertor", self)
        self.actionLoadUnitConversionDialog.setIcon(app_icon("mdi.swap-horizontal"))

    def _build_menubar(self) -> None:
        menubar = self.menuBar()

        # File
        self.menu_file = menubar.addMenu("File")
        self.menu_file.addAction(self.actionOpenProject)
        self.menu_file.addAction(self.actionSaveProject)
        self.menu_file.addAction(self.actionSaveAs)
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.actionCloseProject)
        self.menu_file.addAction(self.actionExitApplication)

        # Data
        self.menu_data = menubar.addMenu("Data")

        # Edit (placeholder, no actions yet)
        self.menu_edit = menubar.addMenu("Edit")

        # Analysis (placeholder, no actions yet)
        self.menu_analysis = menubar.addMenu("Analysis")

        # Settings
        self.menu_settings = menubar.addMenu("Settings")

        # Help
        self.menu_help = menubar.addMenu("Help")

    def _build_statusbar(self) -> None:
        pass

    def _build_toolbar(self) -> None:
        self.toolBar = QToolBar(self)
        self.toolBar.setIconSize(QSize(32, 32))
        self.toolBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.toolBar.setWindowTitle("ToolBar")
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolBar)

        #Add the stylesheet
        self.toolBar.setStyleSheet(load_qss("toolbar.qss"))

        #Add actions (and hence buttons) to the toolbar
        for action in (
            self.actionOpenProject,
            self.actionSaveProject,
            self.actionSaveAs,
            self.actionLoadPressureData,
            self.actionLoadSampleData,
            self.actionNewAnalysis,
            self.actionChangeProjectUnits,
            self.actionAbout,
            self.actionContact_Us,
            ):
            self.toolBar.addAction(action)

        #Create the units combo
        units_frame = QFrame()
        units_layout = QVBoxLayout()
        units_frame.setLayout(units_layout)
        units_label = QLabel("Project Units")
        self.units_combo = QComboBox(self)
        self.reset_units_combo()
        units_layout.addWidget(units_label)
        units_layout.addWidget(self.units_combo)

        #Create empty space between the buttons and the units drop down
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.toolBar.addWidget(spacer)
        self.toolBar.addAction(self.actionLoadUnitConversionDialog)
        self.toolBar.addWidget(units_frame)

    def _build_ui(self) -> None:
        self.setWindowIcon(application_window_icon())
        self.setWindowTitle("CyPRES RFT Plotter")

        self._build_menu_actions()
        self._build_central_widget()
        self._build_menubar()

        self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)

    def _check_if_project_has_path(self) -> None:
        has_path = self.project_path is not None
        self.actionSaveProject.setEnabled(has_path)

    def _close_project(self) -> None:
        if not self._confirm_discard_or_save_if_modified():
            return
        #New empty in-memory project
        self.project = ProjectDataManager()
        self.project_path = None
        self.setWindowTitle("CyPRES RFT Plotter")

        # Clear the sidebar
        self.project_sidebar.set_project(self.project)
        self.project_sidebar.refresh()

        # Clear the workspace
        self.analysis_workspace.set_project(self.project)
        self.analysis_workspace.clear()

        #Reset the units combo to match the new project (set default)
        self.reset_units_combo()

        # Enable the save button if appropriate
        self._check_if_project_has_path()

    def _confirm_discard_or_save_if_modified(self) -> bool:
        if not self.project.is_modified:
            return True

        reply = QMessageBox.question(
            self,
            "Unsaved Changes",
            "Save changes before continuing?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )

        if reply == QMessageBox.StandardButton.Cancel:
            return False
        if reply == QMessageBox.StandardButton.Save:
            self._save_project()
            if self.project._is_modified:  # save failed or cancelled
                return False

        return True

    def _connect_signals(self) -> None:
        #Actions
        self.actionOpenProject.triggered.connect(self._open_project)
        self.actionSaveProject.triggered.connect(self._save_project)
        self.actionSaveAs.triggered.connect(self._save_project_as)
        self.actionLoadPressureData.triggered.connect(self._import_pressure_data)
        self.actionLoadSampleData.triggered.connect(self._import_sample_data)
       
        self.actionCloseProject.triggered.connect(self._close_project)
        self.actionExitApplication.triggered.connect(self._exit_application)
        self.actionNewAnalysis.triggered.connect(self._start_new_analysis)
        self.actionLoadUnitConversionDialog.triggered.connect(self._load_unit_converter)

        #Widgets
        self.units_combo.currentIndexChanged.connect(self._on_project_units_changed_main_window)

        # Analyses tree
        self.project_sidebar.all_analyses_tree.analysis_renamed.connect(
            self.analysis_workspace.refresh_tabs_from_project
            )
        self.project_sidebar.all_analyses_tree.analysis_deleted.connect(
            self.analysis_workspace.refresh_tabs_from_project
            )
        self.project_sidebar.all_analyses_tree.analysis_visibility_changed.connect(
            self.analysis_workspace.refresh_tabs_from_project
            )
        self.project_sidebar.all_analyses_tree.analysis_visibility_changed.connect(
            self.project_sidebar.all_analyses_tree.refresh_self
            )
        self.project_sidebar.all_analyses_tree.new_view_requested.connect(
            lambda analysis: self._create_new_analysis_view(analysis)
            )
        
        # Project Signals
        self.signals.fluids_changed.connect(self.on_fluids_changed)
        self.signals.project_units_changed.connect(self._on_project_units_changed_main_window)
        self.signals.analysis_dataset_changed.connect(self._on_analysis_dataset_changed)
    
    def _create_default_analysis_view(
        self,
        analysis: AnalysisObject,
            ) -> None:
        
        if analysis.analysis_dataset is None: 
            return
        
        #Create a new analysis view
        dataset = analysis.analysis_dataset
        df = dataset.dataframe.copy() 
        column_specs = list(dataset.column_specs)
        
        df, column_specs = insert_excess_pressure_column(df, column_specs, self.project)

        new_analysis_view_obj = AnalysisView(
            name="New View",
            analysis_object=analysis,
            df=df,
            column_specs=column_specs,
            )

        analysis.analysis_views.append(new_analysis_view_obj)

        #Update the project actions
        self.project.mark_modified()
        self.project_sidebar.all_analyses_tree.refresh_self()
        self.analysis_workspace.refresh_tabs_from_project(analysis, new_analysis_view_obj)

    def _create_new_analysis_view(self, analysis: AnalysisObject) -> None:
        # Launch the dialog for creating a new AnalysisView
        dlg = NewViewDialog(self, analysis, self.project)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        # Update the project actions
        self.project.mark_modified()
        self.project_sidebar.all_analyses_tree.refresh_self()
        self.analysis_workspace.refresh_tabs_from_project(analysis, dlg.result_view)

    def _exit_application(self) -> None:
        if not self._confirm_discard_or_save_if_modified():
            return
        self.close()

    def _import_pressure_data(self) -> None:
        dlg = ProjectDataLoader(
            parent=self, 
            project_unit_system= self.project.current_unit_system,
            application_canonical_names= RESERVED_CANONICAL_NAMES,
            application_user_import_suffix=USER_IMPORT_SUFFIX,
            )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.imported_df is not None:
            df = dlg.imported_df
            column_specs = dlg.imported_column_specs

            self.project.add_loaded_dataset(
                df,
                column_specs,
                dlg.imported_name,
                info_log=dlg.info_log,
                user_comment=(datetime.now(), dlg.user_comment)
                )   

            #Raise a "need to save flag" prior to exiting the project
            self.project.mark_modified()
            self.project_sidebar.refresh_all_loaded_datasets_tree()

    def _import_sample_data(self) -> None:
        pass
        # dlg = SampleDataLoader(self)

    def _load_default_project_on_startup(self, project_name: str) -> None:
        default_path = Path(__file__).resolve().parent.parent.parent / f"{project_name}.rftproj"
        if not default_path.exists():
            return
        try:
            project = load_project(default_path)
        except Exception as e:
            QMessageBox.warning(self, "Startup Project", f"Could not load default project:\n{e}")
            return
        self._apply_loaded_project(project, default_path)

    def _load_unit_converter(self) -> None:
        converter = UnitConversionDialog(self)
        converter.show()

    def _on_analysis_dataset_changed(self, analysis:AnalysisObject)->None:
        # Update the project sidebar
        self.project_sidebar.all_analyses_tree.refresh_self()

        # Update all AnalysisView instances for this analysis
        for view in analysis.analysis_views:
            view.df = analysis.analysis_dataset.dataframe.copy()
            view.column_specs = list(analysis.analysis_dataset.column_specs)
            view.df, view.column_specs = insert_excess_pressure_column(
                view.df, 
                view.column_specs,
                self.project
                    )
            # Clear any filters
            view.column_filters.clear()
            
            # Reset the persisted series identifiers to None
            view.sidebar.primary_series_identifier = "None"
            view.sidebar.secondary_series_identifier = "None"

        # Identify the AnalysisViewWidget instances and update
        outer = self.analysis_workspace.analyses_tabs
        for i in range(outer.count()):
            page = outer.widget(i)
            if page is None: 
                continue
            if page.property("analysis_object") is not analysis: 
                continue

            inner_tabs = page.findChild(QTabWidget)
            if inner_tabs is None:
                continue
            for j in range(inner_tabs.count()):
                view_widget = inner_tabs.widget(j)
                if isinstance(view_widget, AnalysisViewWidget):
                    view_widget.refresh_self_after_dataset_change()

    def _on_project_units_changed_main_window(self, index: int) -> None:
        if index == 0:
            self._open_custom_unit_manager()
        else:
            selected_system = self.units_combo.currentData()
            if selected_system is not None:
                self.project.current_unit_system = selected_system

                # Update the all_analyses_tree
                self.on_project_units_changed()

                # Raise a "need to save flag" prior to exiting the project
                self.project.mark_modified()

    def _open_custom_unit_manager(self) -> None:
        CustomUnitsDialog(self)

    def _open_project(self) -> None:
        result = open_project_dialog(self, self.project_path)
        if result is None:
            return

        project, path = result
        self._apply_loaded_project(project, path)

    def _save_project(self) -> None:
        if self.project_path is None:
            self._save_project_as()
            return
        try:
            save_project(self.project, self.project_path)
            #Mark the project as clean and no save required
            self.project.mark_clean()
        except OSError as e:
            QMessageBox.critical(self, "Save Project", f"Could not save project \n{e}")

    def _save_project_as(self) -> None:
        path = save_project_as(self, self.project, self.project_path)

        #Update the path of the current project
        if path is None:
            return  # cancelled or save failed
        self.project_path = path
        self.setWindowTitle(f"CyPRES RFT Plotter - {path.name}")
        self._check_if_project_has_path()

    def _start_new_analysis(self) -> None:
        #Exit the function if not data is available in the project
        if not self.project.loaded_datasets or len(self.project.loaded_datasets) == 0:
            QMessageBox.critical(
                self,
                "New Analysis",
                """
            No pressure data has been loaded in the project. 
            Please import data first before proceeding with an analysis""",
            )
            return

        #Open the analysis dialog to create a new analysis object
        analysis_dlg = DataLoaderDialogAnalysis(self, self.project)
        if analysis_dlg.exec() != QDialog.DialogCode.Accepted:
            return

        #Add the new analysis object to the project
        new_analysis_object = analysis_dlg.result_analysis
        if new_analysis_object is None:
            return
        self.project.analyses.append(new_analysis_object)

        #Create a new analysis view
        self._create_default_analysis_view(new_analysis_object)

    #--------Public API--------

    def closeEvent(self, a0: QCloseEvent| None) -> None:

        # Override default Qt behaviour when closing with a save prompt if required
        if not self._confirm_discard_or_save_if_modified():
            a0.ignore()  # keep the window open
            return
        a0.accept()

    def on_fluids_changed(self, source_chart = None) -> None:
        self.project_sidebar.all_analyses_tree.refresh_self()

        for i in range(self.analysis_workspace.analyses_tabs.count()):
            page = self.analysis_workspace.analyses_tabs.widget(i)
            if page is None:
                continue
            inner_tabs = page.findChild(QTabWidget)
            for j in range(inner_tabs.count()):
                widget = inner_tabs.widget(j)
                if isinstance(widget, AnalysisViewWidget):
                    widget.graphical_sidebar.refresh_self()
                    if source_chart is not widget.graphical_frame.pressure_chart:
                        widget.graphical_frame.pressure_chart.refresh_self()
                        widget.graphical_frame.xs_pressure_chart.refresh_self()

    def on_project_units_changed(self) -> None:
        self.project_sidebar.all_analyses_tree.refresh_self()
        self.analysis_workspace.on_project_units_changed()

    def reset_units_combo(self) -> None:
        with QSignalBlocker(self.units_combo):
            self.units_combo.clear()

            # Fill the combo box
            self.units_combo.addItem("Manage custom units sets...")
            for system in self.project.available_unit_systems:
                self.units_combo.addItem(system.label, system)

            idx = self.units_combo.findText(self.project.current_unit_system.label)
            if idx >= 0:
                self.units_combo.setCurrentIndex(idx)

