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
    "net_load": "#466CF3",
    "surplus": "#466CF3",
    "production": "#737200",
    "solar_export_ratio": "#E6E51E",
    "consumption": "#D9532F",
    "shortage": "#F34646",
    "crisis_peak": "#F34646",
    "day_ahead_price": "#000000",
    "evening_ramp_shade": "rgba(230, 229, 30, 0.24)",
    "gas_price": "#525252",
    "negative_price": "#466CF3",
    "forecast_error": "#000000",
}


def format_county_name(county_id: int, raw_name: str) -> str:
    """Format a raw Estonian county name to Title Case, keeping UNKNOWN uppercase."""
    if int(county_id) == UNKNOWN_COUNTY_ID:
        return UNKNOWN_COUNTY_NAME
    return str(raw_name).strip().title()
