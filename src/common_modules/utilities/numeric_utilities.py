from dataclasses import dataclass
from typing import Any
import pandas as pd

@dataclass(frozen=True)
class LimitedDecimal:
    text: str
    value: float
    decimals: int

def force_numeric(value:Any)->float| None:
    try:
         return(float(value))
    except(TypeError, ValueError):
        return None

def is_numeric(value)-> bool: 
    if value is None:
        return False
    if isinstance(value,float) and pd.isna(value):
        return False
    if isinstance(value,(int,float)):
        return True
    if not isinstance(value,str):
        return False
    try:
        float(value.strip())
        return True
    except ValueError:
        return False

def limit_decimals_float(
    value: Any,
    significant_figures_limit: int = 3,
    decimal_figures_limit: int = 3,
        ) -> LimitedDecimal | None:
    """Round to ``limit`` significant figures.

    Returns text (no scientific notation), numeric value, and decimal places,
    or ``None`` if ``value`` is not numeric.
    """
    from math import floor, log10

    number = force_numeric(value)
    if number is None:
        return None
    if number == 0:
        return LimitedDecimal(text="0", value=0.0, decimals=0)

    order = floor(log10(abs(number)))
    decimals = min(decimal_figures_limit,max(0, significant_figures_limit - 1 - order))
    
    rounded = round(number, decimals)
    if decimals == 0:
        text = f"{int(rounded)}"
    else:
        text = f"{rounded:.{decimals}f}"
    return LimitedDecimal(text=text, value=rounded, decimals=decimals)

def limit_decimals_str(
    value: Any,
    significant_figures_limit: int = 3,
    decimal_figures_limit: int = 3,
    ) -> str:
    """Format ``value`` to ``limit`` significant figures without scientific notation."""
    result = limit_decimals_float(
        value,
        significant_figures_limit,
        decimal_figures_limit=decimal_figures_limit,
        )
    return "" if result is None else result.text

def round_value_to_decimal_points_or_integer(
                                value:Any, #str | int | float
                                checked: bool,
                                decimal_points: int,
                                )->str:

    if not checked:
        return str(value) if value is not None else ""

    if value =="" or not is_numeric(value):
        return str(value) if value !="" else ""

    if decimal_points == 0:
        value = int(round(float(value),decimal_points))
    else:
        value = round(float(value),decimal_points)
    return(str(value))
