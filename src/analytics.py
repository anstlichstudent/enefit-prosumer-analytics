"""Pure filter state, slicing helpers, KPI aggregations, and Duck Curve analytics."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import pandas as pd

from src.domain import EVENING_RAMP_HIGH_HOURS, EVENING_RAMP_LOW_HOURS, SEASON_ORDER
from src.metrics import (
    compute_evening_ramp,
    compute_max_hourly_ramp,
    compute_weighted_solar_export_ratio,
)

SEASON_ALL = "Semua Musim"
COUNTY_ALL = "Semua (Nasional)"
SEGMENT_ALL = "Semua"
CONTRACT_ALL = "Semua"


@dataclass(frozen=True)
class FilterState:
    """Global sidebar filter state shared across all dashboard tabs."""

    season: str = SEASON_ALL
    month_start: str = "2021-09"
    month_end: str = "2023-05"
    county: str = COUNTY_ALL
    customer_segment: str = SEGMENT_ALL
    contract_type: str = CONTRACT_ALL
    multiplier: float = 1.0


DEFAULT_FILTERS = FilterState()


def _normalized_month_bounds(filters: FilterState) -> tuple[str, str]:
    """Return ordered (month_start, month_end) bounds even if passed reversed."""
    lo, hi = str(filters.month_start), str(filters.month_end)
    return (lo, hi) if lo <= hi else (hi, lo)


def _apply_filters(
    df: pd.DataFrame,
    filters: FilterState,
    *,
    filter_county: bool = False,
    require_known_county: bool = False,
    filter_segment: bool = False,
    filter_contract: bool = False,
) -> pd.DataFrame:
    """Apply shared season/month bounds and optional dimension filters without mutating input."""
    if df.empty:
        return df.copy()

    month_lo, month_hi = _normalized_month_bounds(filters)
    mask = df["year_month"].between(month_lo, month_hi)

    if filters.season != SEASON_ALL:
        mask = mask & (df["season"] == filters.season)
    if require_known_county:
        mask = mask & df["is_known_county"].astype(bool)
    if filter_county and filters.county != COUNTY_ALL:
        mask = mask & (df["county"] == filters.county)
    if filter_segment and filters.customer_segment != SEGMENT_ALL:
        mask = mask & (df["customer_segment"] == filters.customer_segment)
    if filter_contract and filters.contract_type != CONTRACT_ALL:
        mask = mask & (df["contract_type"] == filters.contract_type)

    return df.loc[mask].copy()


def filter_daily_summary(df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Filter daily_unit_summary on season, months, county, customer_segment, and contract_type."""
    return _apply_filters(
        df,
        filters,
        filter_county=True,
        filter_segment=True,
        filter_contract=True,
    )


def filter_monthly_hourly(df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Filter monthly_hourly_profile on season, months, county, customer_segment, and contract_type."""
    return _apply_filters(
        df,
        filters,
        filter_county=True,
        filter_segment=True,
        filter_contract=True,
    )


def filter_market_context(df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Filter hourly_market_context on season and month range."""
    return _apply_filters(df, filters)


def filter_contract_segment(df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Filter hourly_contract_segment on season, months, customer_segment, and contract_type."""
    return _apply_filters(
        df,
        filters,
        filter_segment=True,
        filter_contract=True,
    )


def filter_county_weather(df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Filter hourly_county_weather on known mainland counties, season, months, and county."""
    return _apply_filters(
        df,
        filters,
        filter_county=True,
        require_known_county=True,
    )


def _compute_exact_ramps(hourly_df: pd.DataFrame) -> tuple[float, float]:
    """Compute (avg_daily_evening_ramp_mwh, max_hourly_ramp_mwh) from an hourly series."""
    if hourly_df.empty:
        return float("nan"), float("nan")
    ramp_df = compute_evening_ramp(hourly_df)
    avg_ramp = float(ramp_df["evening_ramp_mwh"].mean()) if not ramp_df.empty else float("nan")
    max_ramp = compute_max_hourly_ramp(hourly_df)
    return avg_ramp, max_ramp


def compute_duck_curve_profile(monthly_df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Aggregate filtered monthly_hourly_profile into a 0..23 hourly per-calendar-day profile."""
    cols = ["hour", "consumption_mwh", "production_mwh", "net_load_mwh", "calendar_days"]
    filt_monthly = filter_monthly_hourly(monthly_df, filters)
    if filt_monthly.empty:
        return pd.DataFrame(columns=cols)

    month_hour = filt_monthly.groupby(["year_month", "hour"], as_index=False).agg(
        consumption_mwh=("consumption_mwh", lambda s: s.sum(min_count=1)),
        production_mwh=("production_mwh", lambda s: s.sum(min_count=1)),
        net_load_mwh=("net_load_mwh", lambda s: s.sum(min_count=1)),
        calendar_days=("valid_energy_hours", "max"),
    )
    hourly = (
        month_hour.groupby("hour", as_index=False)
        .agg(
            consumption_mwh=("consumption_mwh", lambda s: s.sum(min_count=1)),
            production_mwh=("production_mwh", lambda s: s.sum(min_count=1)),
            net_load_mwh=("net_load_mwh", lambda s: s.sum(min_count=1)),
            calendar_days=("calendar_days", "sum"),
        )
        .sort_values("hour")
        .reset_index(drop=True)
    )
    valid_days = hourly["calendar_days"].where(hourly["calendar_days"] > 0)
    for col in ("consumption_mwh", "production_mwh", "net_load_mwh"):
        hourly[col] = hourly[col] / valid_days
    return hourly[cols]


def compute_duck_curve_summary(
    profile_df: pd.DataFrame,
    *,
    exact_evening_ramp: float | None = None,
    exact_max_hourly_ramp: float | None = None,
    ramp_is_profile_approx: bool | None = None,
) -> dict[str, Any]:
    """Summarize Duck Curve peak/trough hours and ramp metrics, preferring exact ramps when given."""
    if profile_df.empty:
        return {
            "is_empty": True,
            "evening_ramp_mwh": float("nan"),
            "max_hourly_ramp_mwh": float("nan"),
            "ramp_is_profile_approx": True,
            "peak_production_hour": None,
            "trough_net_load_hour": None,
            "peak_evening_net_load_hour": None,
        }

    prof_evening, prof_max_hr = _compute_profile_ramps(profile_df)
    use_exact = (
        exact_evening_ramp is not None
        and not pd.isna(exact_evening_ramp)
        and exact_max_hourly_ramp is not None
        and not pd.isna(exact_max_hourly_ramp)
    )
    evening_ramp = float(exact_evening_ramp) if use_exact else prof_evening
    max_hourly_ramp = float(exact_max_hourly_ramp) if use_exact else prof_max_hr
    approx_flag = (not use_exact) if ramp_is_profile_approx is None else bool(ramp_is_profile_approx)

    prod_valid = profile_df.dropna(subset=["production_mwh"])
    net_valid = profile_df.dropna(subset=["net_load_mwh"])
    peak_prod_hour = int(prod_valid.loc[prod_valid["production_mwh"].idxmax(), "hour"]) if not prod_valid.empty else None
    trough_net_hour = int(net_valid.loc[net_valid["net_load_mwh"].idxmin(), "hour"]) if not net_valid.empty else None
    peak_net_hour = int(net_valid.loc[net_valid["net_load_mwh"].idxmax(), "hour"]) if not net_valid.empty else None

    return {
        "is_empty": False,
        "evening_ramp_mwh": evening_ramp,
        "max_hourly_ramp_mwh": max_hourly_ramp,
        "ramp_is_profile_approx": approx_flag,
        "peak_production_hour": peak_prod_hour,
        "trough_net_load_hour": trough_net_hour,
        "peak_evening_net_load_hour": peak_net_hour,
    }


_COMPARISON_GROUPS: dict[str, tuple[str, list[str]]] = {
    "customer_segment": ("customer_segment", ["Residential", "Business"]),
    "season": ("season", list(SEASON_ORDER)),
}


def compute_duck_curve_comparison(
    monthly_df: pd.DataFrame,
    filters: FilterState,
    compare_by: str = "customer_segment",
) -> pd.DataFrame:
    """Compute side-by-side 24-hour Duck Curve profiles across Customer Segments or Estonian Seasons."""
    cols = ["hour", "group", "consumption_mwh", "production_mwh", "net_load_mwh", "calendar_days"]
    spec = _COMPARISON_GROUPS.get(compare_by)
    if spec is None:
        raise ValueError(f"Unsupported compare_by '{compare_by}'. Expected one of {tuple(_COMPARISON_GROUPS)}.")

    field_name, groups = spec
    frames: list[pd.DataFrame] = []
    for group_value in groups:
        group_filters = replace(filters, **{field_name: group_value})
        prof = compute_duck_curve_profile(monthly_df, group_filters)
        if prof.empty:
            continue
        prof = prof.copy()
        prof["group"] = group_value
        frames.append(prof[cols])

    if not frames:
        return pd.DataFrame(columns=cols)
    return pd.concat(frames, ignore_index=True)


def _compute_profile_ramps(profile_df: pd.DataFrame) -> tuple[float, float]:
    """Compute profile-level Evening Ramp and consecutive 1-hour max ramp from a 24h profile."""
    if profile_df.empty:
        return float("nan"), float("nan")
    ordered = profile_df.sort_values("hour").reset_index(drop=True)
    low_lo, low_hi = EVENING_RAMP_LOW_HOURS
    high_lo, high_hi = EVENING_RAMP_HIGH_HOURS

    low_vals = ordered.loc[ordered["hour"].between(low_lo, low_hi), "net_load_mwh"].dropna()
    high_vals = ordered.loc[ordered["hour"].between(high_lo, high_hi), "net_load_mwh"].dropna()
    evening_ramp = float(high_vals.max() - low_vals.min()) if (not low_vals.empty and not high_vals.empty) else float("nan")

    consec = ordered["hour"].diff() == 1
    hourly_diffs = ordered["net_load_mwh"].diff().where(consec).dropna()
    max_hourly_ramp = float(hourly_diffs.max()) if not hourly_diffs.empty else float("nan")
    return evening_ramp, max_hourly_ramp


def compute_overview_kpis(
    daily_df: pd.DataFrame,
    market_df: pd.DataFrame,
    contract_seg_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    filters: FilterState,
) -> dict[str, Any]:
    """Compute filtered Overview KPIs matching pipeline_summary definitions."""
    filt_daily = filter_daily_summary(daily_df, filters)
    filt_market = filter_market_context(market_df, filters)

    if filt_market.empty:
        median_price = float("nan")
        max_price = float("nan")
        neg_hours = 0
        may_2023_neg_hours = 0
    else:
        median_price = float(filt_market["day_ahead_price_eur_mwh"].median())
        max_price = float(filt_market["day_ahead_price_eur_mwh"].max())
        neg_mask = filt_market["is_negative_price"].fillna(False)
        neg_hours = int(neg_mask.sum())
        may_2023_neg_hours = int((neg_mask & (filt_market["year_month"] == "2023-05")).sum())

    if filt_daily.empty:
        return {
            "is_empty": True,
            "ramp_is_profile_approx": False,
            "avg_daily_evening_ramp_mwh": float("nan"),
            "max_hourly_ramp_mwh": float("nan"),
            "solar_export_ratio_pct": float("nan"),
            "estimated_exposure_eur": float("nan"),
            "median_day_ahead_price_eur_mwh": median_price,
            "max_day_ahead_price_eur_mwh": max_price,
            "negative_price_hours_count": neg_hours,
            "may_2023_negative_price_hours_count": may_2023_neg_hours,
            "days_count": 0,
        }

    has_county = filters.county != COUNTY_ALL
    has_seg_or_contract = (filters.customer_segment != SEGMENT_ALL) or (filters.contract_type != CONTRACT_ALL)

    ramp_is_profile_approx = False
    if not has_county and not has_seg_or_contract:
        avg_ramp, max_ramp = _compute_exact_ramps(filt_market)
    elif not has_county and has_seg_or_contract:
        filt_cs = filter_contract_segment(contract_seg_df, filters)
        if filt_cs.empty:
            avg_ramp, max_ramp = float("nan"), float("nan")
        else:
            agg_cs = (
                filt_cs.groupby("datetime", as_index=False)["net_load_mwh"]
                .sum(min_count=1)
            )
            avg_ramp, max_ramp = _compute_exact_ramps(agg_cs)
    elif has_county and not has_seg_or_contract:
        filt_weather = filter_county_weather(weather_df, filters)
        avg_ramp, max_ramp = _compute_exact_ramps(filt_weather)
    else:
        profile_df = compute_duck_curve_profile(monthly_df, filters)
        avg_ramp, max_ramp = _compute_profile_ramps(profile_df)
        ramp_is_profile_approx = True

    total_prod = float(filt_daily["production_mwh"].sum())
    total_cap = float(filt_daily["capacity_kw_hours"].sum())
    solar_export_ratio = float(compute_weighted_solar_export_ratio(total_prod, total_cap))
    estimated_exposure = float(filt_daily["base_exposure_eur"].sum()) * float(filters.multiplier)

    return {
        "is_empty": False,
        "ramp_is_profile_approx": ramp_is_profile_approx,
        "avg_daily_evening_ramp_mwh": avg_ramp,
        "max_hourly_ramp_mwh": max_ramp,
        "solar_export_ratio_pct": solar_export_ratio,
        "estimated_exposure_eur": estimated_exposure,
        "median_day_ahead_price_eur_mwh": median_price,
        "max_day_ahead_price_eur_mwh": max_price,
        "negative_price_hours_count": neg_hours,
        "may_2023_negative_price_hours_count": may_2023_neg_hours,
        "days_count": int(filt_daily["date"].nunique()),
    }
