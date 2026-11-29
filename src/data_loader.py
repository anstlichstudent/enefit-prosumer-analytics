"""Cached Streamlit data loaders anchored to data/processed/."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


@dataclass(frozen=True)
class DashboardData:
    """Bundled processed Parquet tables and single-source-of-truth summary."""

    daily: pd.DataFrame
    monthly: pd.DataFrame
    weather: pd.DataFrame
    market: pd.DataFrame
    contract_seg: pd.DataFrame
    summary: dict[str, Any]


def _read_parquet(filename: str) -> pd.DataFrame:
    """Read a processed Parquet artifact relative to the repository root."""
    return pd.read_parquet(PROCESSED_DIR / filename)


@st.cache_data(show_spinner=False)
def load_daily_unit_summary() -> pd.DataFrame:
    """Load daily prediction-unit summary table (includes UNKNOWN county)."""
    return _read_parquet("daily_unit_summary.parquet")


@st.cache_data(show_spinner=False)
def load_monthly_hourly_profile() -> pd.DataFrame:
    """Load monthly x hourly Duck Curve profile table."""
    return _read_parquet("monthly_hourly_profile.parquet")


@st.cache_data(show_spinner=False)
def load_hourly_county_weather() -> pd.DataFrame:
    """Load hourly weather + energy table for the 15 mainland counties."""
    return _read_parquet("hourly_county_weather.parquet")


@st.cache_data(show_spinner=False)
def load_hourly_market_context() -> pd.DataFrame:
    """Load national hourly market context (electricity price, gas price, totals)."""
    return _read_parquet("hourly_market_context.parquet")


@st.cache_data(show_spinner=False)
def load_hourly_contract_segment() -> pd.DataFrame:
    """Load hourly Customer Segment x Contract Type aggregation table."""
    return _read_parquet("hourly_contract_segment.parquet")


@st.cache_data(show_spinner=False)
def load_pipeline_summary() -> dict[str, Any]:
    """Load single-source-of-truth pipeline summary JSON."""
    return json.loads((PROCESSED_DIR / "pipeline_summary.json").read_text(encoding="utf-8"))


def load_dashboard_data() -> DashboardData:
    """Load all cached processed tables and single-source-of-truth summary."""
    return DashboardData(
        daily=load_daily_unit_summary(),
        monthly=load_monthly_hourly_profile(),
        weather=load_hourly_county_weather(),
        market=load_hourly_market_context(),
        contract_seg=load_hourly_contract_segment(),
        summary=load_pipeline_summary(),
    )
