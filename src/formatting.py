"""Indonesian-locale number, unit, currency, and month label formatters."""

from __future__ import annotations

import math

import pandas as pd

_INDONESIAN_MONTHS: dict[int, str] = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "Mei",
    6: "Jun",
    7: "Jul",
    8: "Agu",
    9: "Sep",
    10: "Okt",
    11: "Nov",
    12: "Des",
}


def _is_missing(value: float | int | None) -> bool:
    """Return True when scalar value is None or NaN/inf."""
    if value is None or pd.isna(value):
        return True
    try:
        return not math.isfinite(float(value))
    except (TypeError, ValueError):
        return True


def _format_id_number(value: float, decimals: int) -> str:
    """Format a non-negative float with '.' thousands and ',' decimal separators."""
    raw = f"{value:,.{decimals}f}"
    return raw.replace(",", "_").replace(".", ",").replace("_", ".")


def _split_sign(value: float | int | None) -> tuple[str, float]:
    """Return ('-' or '', abs(float(value))) handling signed zero cleanly."""
    num = float(value)
    if num == 0.0:
        return "", 0.0
    return ("-" if num < 0 else ""), abs(num)


def format_eur(value: float | int | None, compact: bool = False, decimals: int | None = None) -> str:
    """Format EUR currency values in Indonesian notation (e.g. '€19,00 jt' or '€18.995.812')."""
    if _is_missing(value):
        return "—"
    sign, abs_val = _split_sign(value)

    if compact:
        if abs_val >= 1_000_000:
            dec = 2 if decimals is None else decimals
            return f"{sign}€{_format_id_number(abs_val / 1_000_000, dec)} jt"
        if abs_val >= 1_000:
            dec = 1 if decimals is None else decimals
            return f"{sign}€{_format_id_number(abs_val / 1_000, dec)} rb"
        dec = 2 if decimals is None else decimals
        return f"{sign}€{_format_id_number(abs_val, dec)}"

    dec = (0 if abs_val >= 1_000 else 2) if decimals is None else decimals
    return f"{sign}€{_format_id_number(abs_val, dec)}"


def format_decimal(value: float | int | None, decimals: int = 2, unit: str = "") -> str:
    """Format a scalar quantity in Indonesian decimal notation with an optional unit suffix."""
    if _is_missing(value):
        return "—"
    sign, abs_val = _split_sign(value)
    formatted = f"{sign}{_format_id_number(abs_val, decimals)}"
    unit_clean = unit.strip()
    return f"{formatted} {unit_clean}" if unit_clean else formatted


def format_mwh(value: float | int | None, decimals: int = 2, unit: str = "MWh") -> str:
    """Format energy or ramp quantities with consistent unit suffix."""
    return format_decimal(value, decimals=decimals, unit=unit)


def format_pct(value: float | int | None, decimals: int = 2) -> str:
    """Format percentage values in Indonesian decimal notation."""
    if _is_missing(value):
        return "—"
    sign, abs_val = _split_sign(value)
    return f"{sign}{_format_id_number(abs_val, decimals)}%"


def format_price(value: float | int | None, decimals: int = 2) -> str:
    """Format electricity price values in EUR/MWh."""
    return format_decimal(value, decimals=decimals, unit="EUR/MWh")


def format_int(value: float | int | None) -> str:
    """Format integer counts with '.' thousands separator."""
    if _is_missing(value):
        return "—"
    sign, abs_val = _split_sign(value)
    return f"{sign}{_format_id_number(round(abs_val), 0)}"


def format_month_label(year_month: str) -> str:
    """Convert 'YYYY-MM' string into short Indonesian month label (e.g. 'Mei 2023')."""
    text = str(year_month).strip()
    parts = text.split("-")
    if len(parts) != 2:
        return text
    year_str, month_str = parts
    try:
        month_num = int(month_str)
    except ValueError:
        return text
    month_abbr = _INDONESIAN_MONTHS.get(month_num)
    if month_abbr is None:
        return text
    return f"{month_abbr} {year_str}"
