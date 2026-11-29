"""Domain constants, vocabulary mappings, color palette, and formatting helpers."""

from __future__ import annotations

CLEAN_START = "2021-09-01 00:00:00"
CLEAN_END = "2023-05-29 23:00:00"

UNKNOWN_COUNTY_ID = 12
UNKNOWN_COUNTY_NAME = "UNKNOWN"

CUSTOMER_SEGMENT_MAP: dict[int, str] = {
    0: "Residential",
    1: "Business",
}

CONTRACT_TYPE_MAP: dict[int, str] = {
    0: "Combined",
    1: "Fixed",
    2: "General service",
    3: "Spot",
}

SEASON_MAP: dict[int, str] = {
    12: "Winter",
    1: "Winter",
    2: "Winter",
    3: "Spring",
    4: "Spring",
    5: "Spring",
    6: "Summer",
    7: "Summer",
    8: "Summer",
    9: "Autumn",
    10: "Autumn",
    11: "Autumn",
}

SEASON_ORDER: list[str] = ["Winter", "Spring", "Summer", "Autumn"]
CONTRACT_TYPE_ORDER: list[str] = ["Spot", "Fixed", "Combined", "General service"]

EVENING_RAMP_LOW_HOURS: tuple[int, int] = (10, 15)
EVENING_RAMP_HIGH_HOURS: tuple[int, int] = (17, 22)
DAYLIGHT_HOURS: tuple[int, int] = (6, 20)

PALETTE: dict[str, str] = {
    "net_load": "#2563EB",
    "surplus": "#2563EB",
    "production": "#16A34A",
    "solar_export_ratio": "#16A34A",
    "consumption": "#EA580C",
    "shortage": "#EA580C",
    "crisis_peak": "#DC2626",
    "day_ahead_price": "#D97706",
    "evening_ramp_shade": "rgba(217, 119, 6, 0.14)",
    "gas_price": "#64748B",
    "negative_price": "#0D9488",
    "forecast_error": "#7C3AED",
}


def format_county_name(county_id: int, raw_name: str) -> str:
    """Format a raw Estonian county name to Title Case, keeping UNKNOWN uppercase."""
    if int(county_id) == UNKNOWN_COUNTY_ID:
        return UNKNOWN_COUNTY_NAME
    return str(raw_name).strip().title()
