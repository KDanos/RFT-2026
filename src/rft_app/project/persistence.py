from pathlib import Path
import pickle

from project.manager import ProjectDataManager


def save_project(project: ProjectDataManager, path: str | Path) -> None:
    path = Path(path)
    with path.open("wb") as f:
        pickle.dump(project, f)

def load_project(path: str | Path) -> ProjectDataManager:
    path = Path(path)
    with path.open("rb") as f:
        project = pickle.load(f)

    if not isinstance(project, ProjectDataManager):
        raise TypeError("The selected file does not contain a valid RFT project")
    _ensure_fluid_contacts(project)
    _migrate_column_filters_to_names(project)
    return project

def _ensure_fluid_contacts(project: ProjectDataManager) -> None:
    from model.fluid_model import FluidContact
    for analysis in project.analyses:
        for fluid in analysis.fluids:
            if fluid.bottom_contact is None:
                fluid.bottom_contact = FluidContact(top_fluid=fluid)

def _migrate_column_filters_to_names(project)->None: 
    for analysis in project.analyses:
        for view in analysis.analysis_views:
            filters = view.column_filters
            if not filters:
                continue
            if all(isinstance(k, str) for k in filters):
                continue
            columns = list(view.df.columns) if view.df is not None else []
            migrated: dict[str, dict] = {}
            for key, spec in filters.items():
                if isinstance(key, str):
                    migrated[key] = spec
                elif isinstance(key, int) and 0 <= key < len(columns):
                    migrated[str(columns[key])] = spec
            view.column_filters = migrated