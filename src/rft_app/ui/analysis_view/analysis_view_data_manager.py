from dataclasses import dataclass

import pandas as pd
import re
from simpleeval import SimpleEval

from model.canonical_names import (CANONICAL_EXCESS_PRESSURE, CANONICAL_FORMATION_PRESSURE,
    CANONICAL_VERTICAL_DEPTH,)
from model.fluid_model import Fluid
from model_classes import ColumnSpec, DataSet
from project import AnalysisObject, AnalysisView, ProjectDataManager
from units import get_project_default_units
from utilities import unique_name


SERIES_COLORS = [
    "blue", "red", "green", "purple", "cyan",
    "magenta", "brown", "olive", "teal", "navy", "maroon", "orange",
]
SERIES_SYMBOLS = [
    "o", "s", "t", "d", "+", "x", "p", "h", "star", "t1", "t2", "t3",
]


@dataclass
class ScatterSeriesDefinition:
    name: str
    mask: pd.Series
    color: str
    symbol: str
    primary_key: str | None = None
    primary_value: str | None = None
    secondary_key: str | None = None
    secondary_value: str | None = None


#--------Public API--------

def add_user_column(
    view: AnalysisView,
    name: str,
    quantity_key: str | None,
    unit: str | None = None,
    series: pd.Series| None = None
    ) -> str:
    """Adds the new column to the user dataset and returns the final column name."""
    if view.analysis_object is None or view.analysis_object.analysis_dataset is None:
        raise ValueError("AnalysisView has not analysis dataset")
    analysis_df = view.analysis_object.analysis_dataset.dataframe

    if view.user_dataset is None:
        view.user_dataset = DataSet(
            name=f"{view.name}_user_dataset",
            dataframe=pd.DataFrame(index=analysis_df.index),
            column_specs=[],
            )
    user_df = view.user_dataset.dataframe

    taken_names = list(user_df.columns)
    if view.df is not None:
        taken_names += list(view.df.columns)
    name = unique_name(name, taken_names)

    # Gate to ensure a series is added as empty, even if not defined
    if series is None: 
        data_type = object if quantity_key == "text" else "Float64"
        series = pd.Series(pd.NA, index=analysis_df.index, dtype=data_type)
    else: 
        series = series.reindex(analysis_df.index)
    
    # Add the new series to the user_df
    user_df[name] = series
    view.user_dataset.column_specs.append(ColumnSpec(name, quantity_key, unit))
    return name


def build_scatter_series(
    df: pd.DataFrame,
    primary_identifier: str | None,
    secondary_identifier: str | None,
    ) -> list[ScatterSeriesDefinition]:
    """Return scatter series definitions for the given identifier columns."""
    if df is None or df.empty:
        return []

    primary = (
        primary_identifier
        if primary_identifier and primary_identifier != "None"
        else None
        )
    secondary = (
        secondary_identifier
        if secondary_identifier and secondary_identifier != "None"
        else None
        )
    if primary is not None and primary not in df.columns:
        primary = None
    if secondary is not None and secondary not in df.columns:
        secondary = None

    if primary is None and secondary is None:
        return [
            ScatterSeriesDefinition(
                "All Data",
                pd.Series(True, index=df.index),
                SERIES_COLORS[0],
                SERIES_SYMBOLS[0],
                )
            ]

    primary_values = list(df[primary].unique()) if primary else [None]
    secondary_values = list(df[secondary].unique()) if secondary else [None]
    color_count = min(len(SERIES_COLORS), len(primary_values)) if primary else 1
    symbol_count = min(len(SERIES_SYMBOLS), len(secondary_values)) if secondary else 1

    series_definition: list[ScatterSeriesDefinition] = []
    for s in range(symbol_count):
        for c in range(color_count):
            primary_value = primary_values[c] if primary else None
            secondary_value = secondary_values[s] if secondary else None
            primary_mask = (
                df[primary] == primary_value
                if primary
                else pd.Series(True, index=df.index)
                )
            secondary_mask = (
                df[secondary] == secondary_value
                if secondary
                else pd.Series(True, index=df.index)
                )
            mask = primary_mask & secondary_mask
            if not mask.any():
                continue
            if primary and secondary:
                name = f"{primary_value}, {secondary_value}"
            elif primary:
                name = str(primary_value)
            else:
                name = str(secondary_value)

            series_definition.append(
                ScatterSeriesDefinition(
                    name,
                    mask,
                    SERIES_COLORS[c],
                    SERIES_SYMBOLS[s],
                    primary_key=primary,
                    primary_value=primary_value,
                    secondary_key=secondary,
                    secondary_value=secondary_value,
                    )
                )
    return series_definition


def build_view_df_and_col_specs_from_column_selection(
    analysis_df: pd.DataFrame,
    analysis_specs: list[ColumnSpec],
    analysis_names: list[str],
    user_df: pd.DataFrame | None,
    user_specs: list[ColumnSpec] | None,
    user_names: list[str],
    project: ProjectDataManager,
    ) -> tuple[pd.DataFrame, list[ColumnSpec]]:
    spec_by_name_analysis = {s.name: s for s in analysis_specs}
    df = analysis_df[analysis_names].copy()
    col_specs = [spec_by_name_analysis[name] for name in analysis_names]

    df, col_specs = insert_excess_pressure_column(df, col_specs, project)

    if user_df is not None and user_names:
        user_spec_by_name = {s.name: s for s in user_specs or []}
        for name in user_names:
            df[name] = user_df[name]
            col_specs.append(user_spec_by_name[name])

    return df, col_specs


def calculate_excess_pressure_column(
    df: pd.DataFrame,
    reference_fluid: Fluid | None,
    ) -> None:
    """
    y = mx + c, where   y = pressure of fluid at depth x
                        m = slope in pressure/length
                        c = pressure at depth = 0

        to compute c, use fluid.zero_pressure_depth(d_0):
        0 = m * d_0 + c
        c = -m.d_0

        y = m(x - d_0)
    """
    if CANONICAL_EXCESS_PRESSURE not in df.columns:
        raise KeyError(
            f"{CANONICAL_EXCESS_PRESSURE!r} missing from dataframe; "
            "insert_excess_pressure_column must run first"
            )

    if reference_fluid is None:
        df[CANONICAL_EXCESS_PRESSURE] = pd.NA
        return

    p = df[CANONICAL_FORMATION_PRESSURE]
    z = df[CANONICAL_VERTICAL_DEPTH]
    p_ref = reference_fluid.gradient_si * (
        z - reference_fluid.zero_pressure_depth_si
        )
    df[CANONICAL_EXCESS_PRESSURE] = (p - p_ref).where(p.notna() & z.notna())


def equation_to_series(
    equation:str, 
    df:pd.DataFrame, 
    column_names: list [str]|None = None
    )-> pd.Series:
    """Evaluate a string to a pandas series"""
    
    # Define a default empty series
    empty = pd.Series(pd.NA, index = df.index, dtype = object)

    # Gate if the equation is completely empty
    if not equation.strip():
        return empty
    
    # Gate in case no list of existing column names is provided
    if column_names is None: 
        column_names = list(df.columns)
    # Longest first, so that combined (e.g. Pres_Init over Pres) multi-word (e.g. Vertical Depth over Vertical) wins
    columns_by_length = sorted(column_names, key=len, reverse = True)

    expr = equation
    names:dict[str, pd.Series] = {}
    for i, col in enumerate(columns_by_length):
        if col not in df.columns: 
            continue
        # Format the search: escape regex metacharacters in the header so they
        
        # match literally (e.g. "P.max" → r"P\.max", not "P" + any char + "max").
        pattern = re.escape(col)
        if not re.search(pattern, expr): # look for the column name in the expression
            continue
        alias = f"_c{i}"
        expr = re.sub(pattern, alias, expr)
        names[alias] = df [col]

    try: 
        # Safe expression evaluator; names maps aliases like _c0 → real Series.
        engine = SimpleEval(names = names)
        result =engine.eval(expr.strip())
    except Exception:
        return empty

    # Column math yields a Series; align to df.index in case of gaps.
    if isinstance(result,pd.Series):
        series = result.reindex(df.index)
    else: 
        # Scalar (e.g. formula was just "5"): broadcast one value to every row.
        series =  pd.Series(result, index = df.index)

    return series.replace([float("inf"),float("-inf")], pd.NA)



def insert_excess_pressure_column(
    df: pd.DataFrame,
    col_specs: list[ColumnSpec],
    project: ProjectDataManager,
    ) -> tuple[pd.DataFrame, list[ColumnSpec]]:
    if CANONICAL_EXCESS_PRESSURE in df.columns:
        if len(df.columns) > 2 and df.columns[2] == CANONICAL_EXCESS_PRESSURE:
            return df, col_specs

        cols = list(df.columns)
        cols.remove(CANONICAL_EXCESS_PRESSURE)
        cols.insert(2, CANONICAL_EXCESS_PRESSURE)
        df = df[cols]

        spec = next(s for s in col_specs if s.name == CANONICAL_EXCESS_PRESSURE)
        remaining = [s for s in col_specs if s.name != CANONICAL_EXCESS_PRESSURE]
        col_specs[:] = remaining[:2] + [spec] + remaining[2:]
        return df, col_specs

    df.insert(2, CANONICAL_EXCESS_PRESSURE, pd.NA)
    unit = get_project_default_units(project, "pressure")
    new_spec = ColumnSpec(CANONICAL_EXCESS_PRESSURE, "pressure", unit)
    col_specs.insert(2, new_spec)
    return df, col_specs


def on_column_unit_change(
    view: AnalysisView,
    col: int,
    header: str,
    unit: str,
    ) -> None:
    updated = []
    for spec in view.column_specs:
        if spec.name == header:
            updated.append(ColumnSpec(header, spec.quantity_key, unit))
        else:
            updated.append(spec)
    view.column_specs = updated


def refresh_view_object_from_column_tree_selection(
    view: AnalysisView,
    analysis: AnalysisObject,
    project: ProjectDataManager,
    analysis_columns: list[str],
    user_columns: list[str],
    ) -> None:
    units_by_name = {s.name: s.unit for s in view.column_specs}

    if view.user_dataset is None:
        user_df = None
        user_specs: list[ColumnSpec] = []
    else:
        user_df = view.user_dataset.dataframe
        user_specs = view.user_dataset.column_specs

    new_df, new_col_specs = build_view_df_and_col_specs_from_column_selection(
        analysis_df=analysis.analysis_dataset.dataframe,
        analysis_specs=analysis.analysis_dataset.column_specs,
        analysis_names=analysis_columns,
        user_df=user_df,
        user_specs=user_specs,
        user_names=user_columns,
        project=project,
        )
    view.df = new_df
    view.column_specs = [
        ColumnSpec(s.name, s.quantity_key, units_by_name.get(s.name, s.unit))
        for s in new_col_specs
        ]
