"""Pure filter state, slicing helpers, KPI aggregations, and Duck Curve analytics."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import pandas as pd

from src.domain import (
    CONTRACT_TYPE_ORDER,
    DAYLIGHT_HOURS,
    EVENING_RAMP_HIGH_HOURS,
    EVENING_RAMP_LOW_HOURS,
    SEASON_ORDER,
)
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
            "peak_production_mwh": float("nan"),
            "trough_net_load_hour": None,
            "trough_net_load_mwh": float("nan"),
            "peak_evening_net_load_hour": None,
            "peak_evening_net_load_mwh": float("nan"),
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
    high_lo, high_hi = EVENING_RAMP_HIGH_HOURS
    evening_net = net_valid[net_valid["hour"].between(high_lo, high_hi)]
    evening_source = evening_net if not evening_net.empty else net_valid

    peak_prod_hour = int(prod_valid.loc[prod_valid["production_mwh"].idxmax(), "hour"]) if not prod_valid.empty else None
    peak_prod_mwh = float(prod_valid["production_mwh"].max()) if not prod_valid.empty else float("nan")
    trough_net_hour = int(net_valid.loc[net_valid["net_load_mwh"].idxmin(), "hour"]) if not net_valid.empty else None
    trough_net_mwh = float(net_valid["net_load_mwh"].min()) if not net_valid.empty else float("nan")
    peak_evening_net_hour = (
        int(evening_source.loc[evening_source["net_load_mwh"].idxmax(), "hour"])
        if not evening_source.empty
        else None
    )
    peak_evening_net_mwh = (
        float(evening_source["net_load_mwh"].max())
        if not evening_source.empty
        else float("nan")
    )

    return {
        "is_empty": False,
        "evening_ramp_mwh": evening_ramp,
        "max_hourly_ramp_mwh": max_hourly_ramp,
        "ramp_is_profile_approx": approx_flag,
        "peak_production_hour": peak_prod_hour,
        "peak_production_mwh": peak_prod_mwh,
        "trough_net_load_hour": trough_net_hour,
        "trough_net_load_mwh": trough_net_mwh,
        "peak_evening_net_load_hour": peak_evening_net_hour,
        "peak_evening_net_load_mwh": peak_evening_net_mwh,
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


def _filter_daylight_weather(weather_df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Filter county weather to known mainland counties during daylight hours (06:00-20:00)."""
    filt = filter_county_weather(weather_df, filters)
    if filt.empty:
        return filt
    day_lo, day_hi = DAYLIGHT_HOURS
    return filt[filt["hour"].between(day_lo, day_hi)].copy()


def compute_weather_kpis(weather_df: pd.DataFrame, filters: FilterState) -> dict[str, Any]:
    """Compute daylight (06:00-20:00) D-1 Weather Forecast Error KPIs across known mainland counties."""
    daylight = _filter_daylight_weather(weather_df, filters)
    if daylight.empty:
        return {
            "is_empty": True,
            "mae_cloudcover_error_pp": float("nan"),
            "mean_cloudcover_error_pp": float("nan"),
            "mae_solar_radiation_error_wm2": float("nan"),
            "mean_solar_radiation_error_wm2": float("nan"),
            "daylight_hours_count": 0,
        }

    return {
        "is_empty": False,
        "mae_cloudcover_error_pp": float(daylight["abs_cloudcover_error_pp"].mean()),
        "mean_cloudcover_error_pp": float(daylight["cloudcover_error_pp"].mean()),
        "mae_solar_radiation_error_wm2": float(daylight["abs_solar_radiation_error_wm2"].mean()),
        "mean_solar_radiation_error_wm2": float(daylight["solar_radiation_error_wm2"].mean()),
        "daylight_hours_count": int(len(daylight)),
    }


WEATHER_FACTORS: tuple[str, ...] = (
    "Solar Radiation",
    "Cloud Cover",
    "Temperature",
    "Snowfall / Rain",
)

_WEATHER_CUT_SPECS: dict[str, tuple[str, list[float], list[str]]] = {
    "Solar Radiation": (
        "solar_radiation_wm2",
        [float("-inf"), 10.0, 100.0, 300.0, 500.0, float("inf")],
        ["0–10 W/m²", "10–100 W/m²", "100–300 W/m²", "300–500 W/m²", ">500 W/m²"],
    ),
    "Cloud Cover": (
        "cloudcover_pct",
        [float("-inf"), 20.0, 50.0, 80.0, float("inf")],
        ["0–20%", "20–50%", "50–80%", "80–100%"],
    ),
    "Temperature": (
        "temperature",
        [float("-inf"), 0.0, 10.0, 20.0, float("inf")],
        ["≤0 °C", "0–10 °C", "10–20 °C", ">20 °C"],
    ),
}

_PRECIP_LABELS: list[str] = [
    "Kering (Tanpa Hujan/Salju)",
    "Hujan Saja",
    "Salju / Campuran Salju",
]


def _assign_weather_factor_bins(daylight_df: pd.DataFrame, factor_key: str) -> tuple[pd.DataFrame, list[str]]:
    """Attach canonical categorical bin_label column for one of the 4 core weather factors."""
    if factor_key == "Snowfall / Rain":
        valid = daylight_df.dropna(subset=["rain", "snowfall", "production_mwh", "capacity_kw_hours"]).copy()
        if valid.empty:
            return valid, _PRECIP_LABELS
        snow = valid["snowfall"] > 0.0
        rain = valid["rain"] > 0.0
        labels = pd.Series(_PRECIP_LABELS[0], index=valid.index, dtype="object")
        labels = labels.where(~(rain & ~snow), _PRECIP_LABELS[1])
        labels = labels.where(~snow, _PRECIP_LABELS[2])
        valid["bin_label"] = pd.Categorical(labels, categories=_PRECIP_LABELS, ordered=True)
        return valid, _PRECIP_LABELS

    spec = _WEATHER_CUT_SPECS.get(factor_key)
    if spec is None:
        raise ValueError(f"Unsupported weather factor '{factor_key}'. Expected one of {WEATHER_FACTORS}.")

    col_name, edges, labels = spec
    valid = daylight_df.dropna(subset=[col_name, "production_mwh", "capacity_kw_hours"]).copy()
    if valid.empty:
        return valid, labels
    valid["bin_label"] = pd.cut(valid[col_name], bins=edges, labels=labels, ordered=True)
    return valid, labels


def _finalize_binned_profile(
    grouped: pd.DataFrame,
    ordered_labels: list[str],
    cols: list[str],
) -> pd.DataFrame:
    """Filter non-empty bins, restore canonical bin ordering, and project output columns."""
    non_empty = grouped[grouped["hours_count"] > 0].copy()
    if non_empty.empty:
        return pd.DataFrame(columns=cols)
    non_empty["bin_label"] = pd.Categorical(
        non_empty["bin_label"].astype(str),
        categories=ordered_labels,
        ordered=True,
    )
    non_empty = non_empty.sort_values("bin_label").reset_index(drop=True)
    non_empty["bin_label"] = non_empty["bin_label"].astype(str)
    return non_empty[cols]


def compute_weather_factor_profile(
    weather_df: pd.DataFrame,
    filters: FilterState,
    factor_key: str,
) -> pd.DataFrame:
    """Compute daylight capacity-weighted Solar Export Ratio (%) across bins of a core weather factor."""
    if factor_key not in WEATHER_FACTORS:
        raise ValueError(f"Unsupported weather factor '{factor_key}'. Expected one of {WEATHER_FACTORS}.")

    cols = ["bin_label", "solar_export_ratio_pct", "avg_production_mwh", "hours_count"]
    daylight = _filter_daylight_weather(weather_df, filters)
    if daylight.empty:
        return pd.DataFrame(columns=cols)

    binned, ordered_labels = _assign_weather_factor_bins(daylight, factor_key)
    if binned.empty:
        return pd.DataFrame(columns=cols)

    grouped = binned.groupby("bin_label", observed=True, as_index=False).agg(
        production_sum=("production_mwh", "sum"),
        capacity_sum=("capacity_kw_hours", "sum"),
        avg_production_mwh=("production_mwh", "mean"),
        hours_count=("production_mwh", "count"),
    )
    grouped["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        grouped["production_sum"],
        grouped["capacity_sum"],
    )
    return _finalize_binned_profile(grouped, ordered_labels, cols)


_SOLAR_ERROR_COL = "abs_solar_radiation_error_wm2"
_SOLAR_ERROR_EDGES: list[float] = [float("-inf"), 15.0, 40.0, 80.0, float("inf")]
_SOLAR_ERROR_LABELS: list[str] = ["0–15 W/m²", "15–40 W/m²", "40–80 W/m²", ">80 W/m²"]


def compute_forecast_error_vs_imbalance(
    weather_df: pd.DataFrame,
    filters: FilterState,
) -> pd.DataFrame:
    """Compute daylight mean hourly Shortage, Surplus, and |Simulated Imbalance| across D-1 solar error tiers."""
    cols = ["bin_label", "shortage_mwh", "surplus_mwh", "abs_imbalance_mwh", "hours_count"]
    daylight = _filter_daylight_weather(weather_df, filters)
    if daylight.empty:
        return pd.DataFrame(columns=cols)

    valid = daylight.dropna(
        subset=[_SOLAR_ERROR_COL, "simulated_imbalance_mwh", "shortage_mwh", "surplus_mwh", "abs_imbalance_mwh"]
    ).copy()
    if valid.empty:
        return pd.DataFrame(columns=cols)

    valid["bin_label"] = pd.cut(valid[_SOLAR_ERROR_COL], bins=_SOLAR_ERROR_EDGES, labels=_SOLAR_ERROR_LABELS, ordered=True)
    grouped = valid.groupby("bin_label", observed=True, as_index=False).agg(
        shortage_mwh=("shortage_mwh", "mean"),
        surplus_mwh=("surplus_mwh", "mean"),
        abs_imbalance_mwh=("abs_imbalance_mwh", "mean"),
        hours_count=("abs_imbalance_mwh", "count"),
    )
    return _finalize_binned_profile(grouped, _SOLAR_ERROR_LABELS, cols)


def compute_county_exposure_ranking(daily_df: pd.DataFrame, filters: FilterState) -> pd.DataFrame:
    """Rank mainland counties (excluding UNKNOWN) by Shortage, Surplus, and total Estimated Imbalance Exposure."""
    cols = [
        "county",
        "total_exposure_eur",
        "shortage_exposure_eur",
        "surplus_exposure_eur",
        "share_of_mainland_pct",
        "solar_export_ratio_pct",
    ]
    filt = _apply_filters(
        daily_df,
        filters,
        filter_county=True,
        require_known_county=True,
        filter_segment=True,
        filter_contract=True,
    )
    if filt.empty:
        return pd.DataFrame(columns=cols)

    grouped = filt.groupby("county", as_index=False).agg(
        base_total=("base_exposure_eur", "sum"),
        base_shortage=("base_shortage_exposure_eur", "sum"),
        base_surplus=("base_surplus_exposure_eur", "sum"),
        production_mwh=("production_mwh", "sum"),
        capacity_kw_hours=("capacity_kw_hours", "sum"),
    )
    mult = float(filters.multiplier)
    grouped["total_exposure_eur"] = grouped["base_total"] * mult
    grouped["shortage_exposure_eur"] = grouped["base_shortage"] * mult
    grouped["surplus_exposure_eur"] = grouped["base_surplus"] * mult

    mainland_total = float(grouped["base_total"].sum())
    grouped["share_of_mainland_pct"] = (
        (grouped["base_total"] / mainland_total) * 100.0 if mainland_total > 0.0 else 0.0
    )
    grouped["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        grouped["production_mwh"],
        grouped["capacity_kw_hours"],
    )
    grouped = grouped.sort_values(["total_exposure_eur", "county"], ascending=[False, True]).reset_index(drop=True)
    return grouped[cols]


def compute_cost_direction_summary(daily_df: pd.DataFrame, filters: FilterState) -> dict[str, Any]:
    """Summarize total, Shortage, and Surplus Estimated Imbalance Exposure (including UNKNOWN at national scope)."""
    filt = filter_daily_summary(daily_df, filters)
    if filt.empty:
        return {
            "is_empty": True,
            "total_exposure_eur": float("nan"),
            "shortage_exposure_eur": float("nan"),
            "surplus_exposure_eur": float("nan"),
            "shortage_share_pct": float("nan"),
            "surplus_share_pct": float("nan"),
        }

    mult = float(filters.multiplier)
    total_exp = float(filt["base_exposure_eur"].sum()) * mult
    shortage_exp = float(filt["base_shortage_exposure_eur"].sum()) * mult
    surplus_exp = float(filt["base_surplus_exposure_eur"].sum()) * mult
    shortage_share = (shortage_exp / total_exp) * 100.0 if total_exp > 0.0 else float("nan")
    surplus_share = (surplus_exp / total_exp) * 100.0 if total_exp > 0.0 else float("nan")

    return {
        "is_empty": False,
        "total_exposure_eur": total_exp,
        "shortage_exposure_eur": shortage_exp,
        "surplus_exposure_eur": surplus_exp,
        "shortage_share_pct": shortage_share,
        "surplus_share_pct": surplus_share,
    }


CONTRACT_RISK_COLUMNS: list[str] = [
    "contract_type",
    "total_exposure_eur",
    "shortage_exposure_eur",
    "surplus_exposure_eur",
    "exposure_share_pct",
    "aug_2022_crisis_exposure_eur",
    "negative_price_hours_exposure_eur",
    "solar_export_ratio_pct",
    "negative_price_available",
]


def aggregate_contract_metrics(
    source_df: pd.DataFrame,
    *,
    multiplier: float = 1.0,
    has_negative_price: bool | None = None,
) -> pd.DataFrame:
    """Aggregate exposure, extreme-price risk, volume, and Solar Export Ratio per Contract Type."""
    cols = [*CONTRACT_RISK_COLUMNS, "total_production_mwh", "total_consumption_mwh"]
    if source_df.empty:
        return pd.DataFrame(columns=cols)

    mult = float(multiplier)
    grand_base_total = float(source_df["base_exposure_eur"].sum())
    neg_available = (
        ("is_negative_price" in source_df.columns)
        if has_negative_price is None
        else bool(has_negative_price and "is_negative_price" in source_df.columns)
    )
    neg_series = (
        source_df["is_negative_price"].fillna(False)
        if neg_available
        else pd.Series(False, index=source_df.index)
    )
    aug_series = source_df["year_month"] == "2022-08"

    rows: list[dict[str, Any]] = []
    present_contracts = set(source_df["contract_type"].dropna().unique())
    for contract in CONTRACT_TYPE_ORDER:
        if contract not in present_contracts:
            continue
        sub = source_df.loc[source_df["contract_type"] == contract]
        base_total = float(sub["base_exposure_eur"].sum())
        prod = float(sub["production_mwh"].sum())
        cap = float(sub["capacity_kw_hours"].sum())
        cons = float(sub["consumption_mwh"].sum()) if "consumption_mwh" in sub.columns else float("nan")
        rows.append(
            {
                "contract_type": contract,
                "total_exposure_eur": base_total * mult,
                "shortage_exposure_eur": float(sub["base_shortage_exposure_eur"].sum()) * mult,
                "surplus_exposure_eur": float(sub["base_surplus_exposure_eur"].sum()) * mult,
                "exposure_share_pct": (base_total / grand_base_total) * 100.0 if grand_base_total > 0.0 else 0.0,
                "aug_2022_crisis_exposure_eur": float(sub.loc[aug_series.loc[sub.index], "base_exposure_eur"].sum())
                * mult,
                "negative_price_hours_exposure_eur": (
                    float(sub.loc[neg_series.loc[sub.index], "base_exposure_eur"].sum()) * mult
                    if neg_available
                    else float("nan")
                ),
                "solar_export_ratio_pct": float(compute_weighted_solar_export_ratio(prod, cap)),
                "negative_price_available": neg_available,
                "total_production_mwh": prod,
                "total_consumption_mwh": cons,
            }
        )

    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows, columns=cols)


def compute_contract_risk_comparison(
    contract_seg_df: pd.DataFrame,
    filters: FilterState,
    daily_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Compare Estimated Imbalance Exposure, crisis risk, and Solar Export Ratio across Contract Types."""
    use_county_daily = filters.county != COUNTY_ALL and daily_df is not None
    source_df = (
        filter_daily_summary(daily_df, filters)
        if use_county_daily
        else filter_contract_segment(contract_seg_df, filters)
    )
    agg = aggregate_contract_metrics(
        source_df,
        multiplier=filters.multiplier,
        has_negative_price=not use_county_daily,
    )
    return agg[CONTRACT_RISK_COLUMNS].copy()
