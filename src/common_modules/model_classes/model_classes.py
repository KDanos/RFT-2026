from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import pandas as pd

@dataclass(frozen=True)
class ColumnSpec:
    """Metadata for a single column of an imported DataFrame

    Stored alongside the DataFrame (not inside it). The DataFrame holds only alpha-numeric or empty values.
    ColumnSpec records what those values mean (Quantity) and in which units they were imported
    """
    name: str
    quantity_key: str
    unit: str | None = None

@dataclass
class DataSet:
    """Contains the dataframe, column specs and metadata of after data load for
        persistence and usage in the project"""
    name: str
    dataframe: pd.DataFrame
    column_specs: list[ColumnSpec]
    info_log: list[DataSetLogEntry] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: str = "Undefined"
    user_comments: list[tuple[datetime, str]] = field(default_factory=list)


@dataclass
class DataSetLogEntry:
    message: str
    level: str = "Warning"
    timestamp: datetime = field(default_factory=lambda: datetime.now())
    row: int | None = None
    column: str | None = None
    column_idx: int | None = None
    old_value: Any = None
    new_value: Any = None
    quantity_key: str | None = None
    reason: str | None = None