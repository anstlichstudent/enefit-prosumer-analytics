"""Single-source-of-truth summary generator from processed Enefit Parquet tables."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.analytics import (  # noqa: E402
    DEFAULT_FILTERS,
    aggregate_contract_metrics,
    compute_duck_curve_summary,
    compute_forecast_error_vs_imbalance,
    compute_weather_factor_profile,
    compute_weather_kpis,
)
from src.domain import (  # noqa: E402
    CLEAN_END,
    CLEAN_START,
    DAYLIGHT_HOURS,
    SEASON_ORDER,
    UNKNOWN_COUNTY_ID,
)
from src.metrics import (  # noqa: E402
    compute_evening_ramp,
    compute_max_hourly_ramp,
    compute_weighted_solar_export_ratio,
)


def _round_float(value: Any, digits: int = 2) -> float | None:
    """Convert numeric scalar to rounded Python float, or None when missing."""
    if value is None or pd.isna(value):
        return None
    return round(float(value), digits)


def _safe_corr(series_a: pd.Series, series_b: pd.Series) -> float | None:
    """Compute Pearson correlation across non-null pairs, or None if insufficient."""
    pair = pd.concat([series_a, series_b], axis=1).dropna()
    if len(pair) < 2 or pair.iloc[:, 0].std() == 0 or pair.iloc[:, 1].std() == 0:
        return None
    return _round_float(pair.iloc[:, 0].corr(pair.iloc[:, 1]), 4)


def _collect_parquet_sizes(processed_dir: Path) -> dict[str, int]:
    """Return byte sizes of the processed Parquet files."""
    names = [
        "daily_unit_summary.parquet",
        "monthly_hourly_profile.parquet",
        "hourly_county_weather.parquet",
        "hourly_market_context.parquet",
        "hourly_contract_segment.parquet",
    ]
    return {name: (processed_dir / name).stat().st_size for name in names if (processed_dir / name).exists()}


def _build_data_quality(
    processed_dir: Path,
    market: pd.DataFrame,
    weather: pd.DataFrame,
    quality_stats: dict[str, Any] | None,
) -> dict[str, Any]:
    """Assemble data quality metrics from quality_stats (or existing JSON) and processed tables."""
    summary_path = processed_dir / "pipeline_summary.json"
    prior_quality: dict[str, Any] = {}
    if quality_stats is None and summary_path.exists():
        prior_quality = json.loads(summary_path.read_text(encoding="utf-8")).get("data_quality", {})

    merged_quality = dict(prior_quality)
    if quality_stats is not None:
        merged_quality.update(quality_stats)

    missing_prices = market[market["day_ahead_price_eur_mwh"].isna()]["datetime"]
    missing_price_timestamps = [pd.Timestamp(ts).strftime("%Y-%m-%d %H:%M:%S") for ts in sorted(missing_prices)]
    neg_mask = market["is_negative_price"].fillna(False)
    may_2023_neg_mask = neg_mask & (market["year_month"] == "2023-05")
    file_sizes = _collect_parquet_sizes(processed_dir)

    merged_quality.update(
        {
            "clean_window_start": CLEAN_START,
            "clean_window_end": CLEAN_END,
            "clean_days_count": int(market["date"].nunique()),
            "clean_hours_count": int(len(market)),
            "missing_price_hours_count": int(len(missing_price_timestamps)),
            "missing_price_timestamps": missing_price_timestamps,
            "mainland_counties_count": int(weather["county_id"].nunique()),
            "unknown_county_id": UNKNOWN_COUNTY_ID,
            "unknown_county_included_national": True,
            "unknown_county_excluded_from_weather": True,
            "day_ahead_price_min_eur_mwh": _round_float(market["day_ahead_price_eur_mwh"].min(), 2),
            "day_ahead_price_max_eur_mwh": _round_float(market["day_ahead_price_eur_mwh"].max(), 2),
            "negative_price_hours_count": int(neg_mask.sum()),
            "may_2023_negative_price_hours_count": int(may_2023_neg_mask.sum()),
            "imbalance_baseline": "t - 24h per prediction_unit_id",
            "parquet_files_bytes": file_sizes,
            "total_processed_mb": round(sum(file_sizes.values()) / 1_000_000, 2),
            "total_processed_mib": round(sum(file_sizes.values()) / (1024 * 1024), 2),
        }
    )
    return merged_quality


def _build_overview_kpis(
    daily: pd.DataFrame,
    market: pd.DataFrame,
    contract_seg: pd.DataFrame,
) -> dict[str, Any]:
    """Compute default Overview tab KPIs from national market, daily unit, and contract tables."""
    evening_ramp_df = compute_evening_ramp(market)
    total_prod = float(daily["production_mwh"].sum())
    total_cons = float(daily["consumption_mwh"].sum())
    total_net = float(daily["net_load_mwh"].sum())
    total_cap_kwhours = float(daily["capacity_kw_hours"].sum())
    total_exposure = float(daily["base_exposure_eur"].sum())
    total_shortage_exp = float(daily["base_shortage_exposure_eur"].sum())
    total_surplus_exp = float(daily["base_surplus_exposure_eur"].sum())

    day_lo, day_hi = DAYLIGHT_HOURS
    neg_mask = market["is_negative_price"].fillna(False)
    neg_daylight_count = int((neg_mask & market["hour"].between(day_lo, day_hi)).sum())
    neg_total_exp = float(market.loc[neg_mask, "base_exposure_eur"].sum())
    neg_by_month = {
        str(ym): int(cnt)
        for ym, cnt in market.loc[neg_mask, "year_month"].value_counts().sort_index().items()
    }

    aug_market = market[market["year_month"] == "2022-08"]
    aug_median_price = float(aug_market["day_ahead_price_eur_mwh"].median()) if not aug_market.empty else None
    aug_total_exp = float(aug_market["base_exposure_eur"].sum())

    aug_cs = contract_seg[contract_seg["year_month"] == "2022-08"]
    aug_cs_total = float(aug_cs["base_exposure_eur"].sum())
    aug_spot_exp = float(aug_cs.loc[aug_cs["contract_type"] == "Spot", "base_exposure_eur"].sum())

    neg_cs = contract_seg[contract_seg["is_negative_price"].fillna(False)]
    neg_cs_total = float(neg_cs["base_exposure_eur"].sum())
    spot_neg_exp = float(neg_cs.loc[neg_cs["contract_type"] == "Spot", "base_exposure_eur"].sum())

    return {
        "avg_daily_evening_ramp_mwh": _round_float(evening_ramp_df["evening_ramp_mwh"].mean(), 2),
        "max_hourly_ramp_mwh": _round_float(compute_max_hourly_ramp(market), 2),
        "solar_export_ratio_pct": _round_float(
            compute_weighted_solar_export_ratio(total_prod, total_cap_kwhours),
            2,
        ),
        "total_production_mwh": _round_float(total_prod, 2),
        "total_consumption_mwh": _round_float(total_cons, 2),
        "total_net_load_mwh": _round_float(total_net, 2),
        "total_base_exposure_eur": _round_float(total_exposure, 2),
        "sensitivity_exposure_0_5x_eur": _round_float(total_exposure * 0.5, 2),
        "sensitivity_exposure_2_0x_eur": _round_float(total_exposure * 2.0, 2),
        "total_shortage_exposure_eur": _round_float(total_shortage_exp, 2),
        "total_surplus_exposure_eur": _round_float(total_surplus_exp, 2),
        "shortage_exposure_share_pct": _round_float((total_shortage_exp / total_exposure) * 100.0, 2)
        if total_exposure > 0
        else None,
        "surplus_exposure_share_pct": _round_float((total_surplus_exp / total_exposure) * 100.0, 2)
        if total_exposure > 0
        else None,
        "total_shortage_mwh": _round_float(daily["shortage_mwh"].sum(), 2),
        "total_surplus_mwh": _round_float(daily["surplus_mwh"].sum(), 2),
        "median_day_ahead_price_eur_mwh": _round_float(market["day_ahead_price_eur_mwh"].median(), 2),
        "mean_day_ahead_price_eur_mwh": _round_float(market["day_ahead_price_eur_mwh"].mean(), 2),
        "max_day_ahead_price_eur_mwh": _round_float(market["day_ahead_price_eur_mwh"].max(), 2),
        "min_day_ahead_price_eur_mwh": _round_float(market["day_ahead_price_eur_mwh"].min(), 2),
        "aug_2022_median_price_eur_mwh": _round_float(aug_median_price, 2),
        "aug_2022_total_exposure_eur": _round_float(aug_total_exp, 2),
        "aug_2022_exposure_share_pct": _round_float((aug_total_exp / total_exposure) * 100.0, 2)
        if total_exposure > 0
        else None,
        "aug_2022_spot_share_pct": _round_float((aug_spot_exp / aug_cs_total) * 100.0, 2)
        if aug_cs_total > 0
        else None,
        "negative_price_hours_count": int(neg_mask.sum()),
        "may_2023_negative_price_hours_count": int((neg_mask & (market["year_month"] == "2023-05")).sum()),
        "negative_price_hours_by_month": neg_by_month,
        "negative_price_daylight_hours_count": neg_daylight_count,
        "negative_price_total_exposure_eur": _round_float(neg_total_exp, 2),
        "spot_negative_price_share_pct": _round_float((spot_neg_exp / neg_cs_total) * 100.0, 2)
        if neg_cs_total > 0
        else None,
    }


def _build_duck_curve_findings(market: pd.DataFrame, contract_seg: pd.DataFrame) -> dict[str, Any]:
    """Compute Duck Curve metrics overall, by Estonian season, and by Customer Segment."""
    hourly_avg = market.groupby("hour", as_index=False)[["production_mwh", "consumption_mwh", "net_load_mwh"]].mean()
    overall_dc = compute_duck_curve_summary(hourly_avg)

    by_season: dict[str, dict[str, Any]] = {}
    for season in SEASON_ORDER:
        sub = market[market["season"] == season]
        ramp_df = compute_evening_ramp(sub)
        prod = float(sub["production_mwh"].sum())
        cap = float(sub["capacity_kw_hours"].sum())
        by_season[season] = {
            "avg_daily_evening_ramp_mwh": _round_float(ramp_df["evening_ramp_mwh"].mean(), 2),
            "max_hourly_ramp_mwh": _round_float(compute_max_hourly_ramp(sub), 2),
            "solar_export_ratio_pct": _round_float(compute_weighted_solar_export_ratio(prod, cap), 2),
            "total_production_mwh": _round_float(prod, 2),
            "total_consumption_mwh": _round_float(sub["consumption_mwh"].sum(), 2),
        }

    seg_hourly = (
        contract_seg.groupby(["datetime", "customer_segment"], as_index=False)[
            ["production_mwh", "consumption_mwh", "net_load_mwh", "capacity_kw_hours", "base_exposure_eur"]
        ]
        .sum(min_count=1)
    )
    total_seg_prod = float(seg_hourly["production_mwh"].sum())
    total_seg_cons = float(seg_hourly["consumption_mwh"].sum())
    total_seg_exp = float(seg_hourly["base_exposure_eur"].sum())

    by_segment: dict[str, dict[str, Any]] = {}
    for segment in ("Residential", "Business"):
        sub = seg_hourly[seg_hourly["customer_segment"] == segment]
        ramp_df = compute_evening_ramp(sub)
        prod = float(sub["production_mwh"].sum())
        cons = float(sub["consumption_mwh"].sum())
        cap = float(sub["capacity_kw_hours"].sum())
        exp = float(sub["base_exposure_eur"].sum())

        if sub.empty:
            neg_hours: list[int] = []
            min_net_mwh = None
            min_net_hour = None
            max_net_mwh = None
        else:
            sub_hourly = (
                sub.assign(hour=pd.to_datetime(sub["datetime"]).dt.hour)
                .groupby("hour", as_index=False)["net_load_mwh"]
                .mean()
                .sort_values("hour")
            )
            valid_net = sub_hourly.dropna(subset=["net_load_mwh"])
            neg_hours = [int(h) for h in valid_net.loc[valid_net["net_load_mwh"] < 0.0, "hour"].tolist()]
            min_net_mwh = _round_float(valid_net["net_load_mwh"].min(), 2) if not valid_net.empty else None
            min_net_hour = (
                int(valid_net.loc[valid_net["net_load_mwh"].idxmin(), "hour"])
                if not valid_net.empty
                else None
            )
            max_net_mwh = _round_float(valid_net["net_load_mwh"].max(), 2) if not valid_net.empty else None

        by_segment[segment] = {
            "avg_daily_evening_ramp_mwh": _round_float(ramp_df["evening_ramp_mwh"].mean(), 2),
            "max_hourly_ramp_mwh": _round_float(compute_max_hourly_ramp(sub), 2),
            "solar_export_ratio_pct": _round_float(compute_weighted_solar_export_ratio(prod, cap), 2),
            "total_production_mwh": _round_float(prod, 2),
            "total_consumption_mwh": _round_float(cons, 2),
            "total_net_load_mwh": _round_float(sub["net_load_mwh"].sum(), 2),
            "total_base_exposure_eur": _round_float(exp, 2),
            "production_share_pct": _round_float((prod / total_seg_prod) * 100.0, 2) if total_seg_prod > 0 else None,
            "consumption_share_pct": _round_float((cons / total_seg_cons) * 100.0, 2) if total_seg_cons > 0 else None,
            "exposure_share_pct": _round_float((exp / total_seg_exp) * 100.0, 2) if total_seg_exp > 0 else None,
            "negative_net_load_hours": neg_hours,
            "min_net_load_mwh": min_net_mwh,
            "min_net_load_hour": min_net_hour,
            "max_net_load_mwh": max_net_mwh,
        }

    return {
        "overall": {
            "peak_production_hour": overall_dc["peak_production_hour"],
            "peak_production_mwh": _round_float(overall_dc["peak_production_mwh"], 2),
            "trough_net_load_hour": overall_dc["trough_net_load_hour"],
            "trough_net_load_mwh": _round_float(overall_dc["trough_net_load_mwh"], 2),
            "peak_evening_net_load_hour": overall_dc["peak_evening_net_load_hour"],
            "peak_evening_net_load_mwh": _round_float(overall_dc["peak_evening_net_load_mwh"], 2),
        },
        "by_season": by_season,
        "by_customer_segment": by_segment,
    }


def _bin_lookup(df: pd.DataFrame, bin_label: str, col: str) -> float | None:
    """Safely look up a single binned scalar from an analytics profile DataFrame."""
    if df.empty:
        return None
    match = df.loc[df["bin_label"] == bin_label, col]
    if match.empty:
        return None
    return float(match.iloc[0])


def _build_weather_findings(weather: pd.DataFrame) -> dict[str, Any]:
    """Compute weather-to-solar relationships and daylight D-1 forecast error summary."""
    day_lo, day_hi = DAYLIGHT_HOURS
    known_weather = weather[weather["is_known_county"].astype(bool)] if "is_known_county" in weather.columns else weather
    daylight = known_weather[known_weather["hour"].between(day_lo, day_hi)]

    weather_kpis = compute_weather_kpis(weather, DEFAULT_FILTERS)
    solar_bins = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Solar Radiation")
    cloud_bins = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Cloud Cover")
    precip_bins = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Snowfall / Rain")
    temp_bins = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Temperature")
    err_bins = compute_forecast_error_vs_imbalance(weather, DEFAULT_FILTERS)

    low_err_raw = _bin_lookup(err_bins, "0–15 W/m²", "abs_imbalance_mwh")
    high_err_raw = _bin_lookup(err_bins, ">80 W/m²", "abs_imbalance_mwh")
    high_short_raw = _bin_lookup(err_bins, ">80 W/m²", "shortage_mwh")
    high_surp_raw = _bin_lookup(err_bins, ">80 W/m²", "surplus_mwh")
    jump_ratio_raw = (
        (high_err_raw / low_err_raw)
        if (low_err_raw is not None and low_err_raw > 0.0 and high_err_raw is not None)
        else None
    )

    return {
        "daylight_hours_window": f"{day_lo:02d}:00-{day_hi:02d}:00",
        "daylight_observations_count": int(weather_kpis["daylight_hours_count"]),
        "all_hours_correlations_with_solar_export_ratio": {
            "solar_radiation_wm2": _safe_corr(known_weather["solar_radiation_wm2"], known_weather["solar_export_ratio_pct"]),
            "cloudcover_pct": _safe_corr(known_weather["cloudcover_pct"], known_weather["solar_export_ratio_pct"]),
            "temperature": _safe_corr(known_weather["temperature"], known_weather["solar_export_ratio_pct"]),
            "rain": _safe_corr(known_weather["rain"], known_weather["solar_export_ratio_pct"]),
            "snowfall": _safe_corr(known_weather["snowfall"], known_weather["solar_export_ratio_pct"]),
        },
        "daylight_correlations_with_solar_export_ratio": {
            "solar_radiation_wm2": _safe_corr(daylight["solar_radiation_wm2"], daylight["solar_export_ratio_pct"]),
            "cloudcover_pct": _safe_corr(daylight["cloudcover_pct"], daylight["solar_export_ratio_pct"]),
            "temperature": _safe_corr(daylight["temperature"], daylight["solar_export_ratio_pct"]),
            "rain": _safe_corr(daylight["rain"], daylight["solar_export_ratio_pct"]),
            "snowfall": _safe_corr(daylight["snowfall"], daylight["solar_export_ratio_pct"]),
        },
        "solar_export_ratio_highlights": {
            "solar_0_10_pct": _round_float(_bin_lookup(solar_bins, "0–10 W/m²", "solar_export_ratio_pct"), 2),
            "solar_gt_500_pct": _round_float(_bin_lookup(solar_bins, ">500 W/m²", "solar_export_ratio_pct"), 2),
            "cloud_0_20_pct": _round_float(_bin_lookup(cloud_bins, "0–20%", "solar_export_ratio_pct"), 2),
            "cloud_80_100_pct": _round_float(_bin_lookup(cloud_bins, "80–100%", "solar_export_ratio_pct"), 2),
            "snow_pct": _round_float(_bin_lookup(precip_bins, "Salju / Campuran Salju", "solar_export_ratio_pct"), 2),
            "dry_pct": _round_float(_bin_lookup(precip_bins, "Kering (Tanpa Hujan/Salju)", "solar_export_ratio_pct"), 2),
            "temp_gt_20_pct": _round_float(_bin_lookup(temp_bins, ">20 °C", "solar_export_ratio_pct"), 2),
        },
        "forecast_error_daylight": {
            "mean_cloudcover_error_pp": _round_float(weather_kpis["mean_cloudcover_error_pp"], 2),
            "mae_cloudcover_error_pp": _round_float(weather_kpis["mae_cloudcover_error_pp"], 2),
            "mean_solar_radiation_error_wm2": _round_float(weather_kpis["mean_solar_radiation_error_wm2"], 2),
            "mae_solar_radiation_error_wm2": _round_float(weather_kpis["mae_solar_radiation_error_wm2"], 2),
            "corr_abs_solar_error_vs_abs_imbalance": _safe_corr(
                daylight["abs_solar_radiation_error_wm2"],
                daylight["abs_imbalance_mwh"],
            ),
            "corr_abs_cloud_error_vs_abs_imbalance": _safe_corr(
                daylight["abs_cloudcover_error_pp"],
                daylight["abs_imbalance_mwh"],
            ),
        },
        "forecast_error_jump": {
            "low_err_0_15_abs_mwh": _round_float(low_err_raw, 2),
            "high_err_gt_80_abs_mwh": _round_float(high_err_raw, 2),
            "high_err_shortage_mwh": _round_float(high_short_raw, 2),
            "high_err_surplus_mwh": _round_float(high_surp_raw, 2),
            "jump_ratio": _round_float(jump_ratio_raw, 2),
        },
    }


def _build_county_ranking(daily: pd.DataFrame) -> dict[str, Any]:
    """Compute mainland county exposure ranking and explicit UNKNOWN county share."""
    total_nat_exposure = float(daily["base_exposure_eur"].sum())
    total_nat_prod = float(daily["production_mwh"].sum())
    total_nat_cons = float(daily["consumption_mwh"].sum())

    known = daily[daily["is_known_county"]]
    total_mainland_exposure = float(known["base_exposure_eur"].sum())

    grouped = (
        known.groupby(["county_id", "county"], as_index=False)
        .agg(
            total_base_exposure_eur=("base_exposure_eur", "sum"),
            shortage_exposure_eur=("base_shortage_exposure_eur", "sum"),
            surplus_exposure_eur=("base_surplus_exposure_eur", "sum"),
            total_production_mwh=("production_mwh", "sum"),
            total_consumption_mwh=("consumption_mwh", "sum"),
            capacity_kw_hours=("capacity_kw_hours", "sum"),
        )
        .sort_values("total_base_exposure_eur", ascending=False)
    )

    mainland_counties: list[dict[str, Any]] = []
    for row in grouped.itertuples(index=False):
        mainland_counties.append(
            {
                "county_id": int(row.county_id),
                "county": str(row.county),
                "total_base_exposure_eur": _round_float(row.total_base_exposure_eur, 2),
                "shortage_exposure_eur": _round_float(row.shortage_exposure_eur, 2),
                "surplus_exposure_eur": _round_float(row.surplus_exposure_eur, 2),
                "share_of_national_exposure_pct": _round_float(
                    (row.total_base_exposure_eur / total_nat_exposure) * 100.0,
                    2,
                )
                if total_nat_exposure > 0
                else None,
                "share_of_mainland_exposure_pct": _round_float(
                    (row.total_base_exposure_eur / total_mainland_exposure) * 100.0,
                    2,
                )
                if total_mainland_exposure > 0
                else None,
                "total_production_mwh": _round_float(row.total_production_mwh, 2),
                "total_consumption_mwh": _round_float(row.total_consumption_mwh, 2),
                "solar_export_ratio_pct": _round_float(
                    compute_weighted_solar_export_ratio(row.total_production_mwh, row.capacity_kw_hours),
                    2,
                ),
            }
        )

    top2_exp = float(grouped.iloc[:2]["total_base_exposure_eur"].sum())
    top3_exp = float(grouped.iloc[:3]["total_base_exposure_eur"].sum())

    unknown = daily[~daily["is_known_county"]]
    unk_exp = float(unknown["base_exposure_eur"].sum())
    unk_prod = float(unknown["production_mwh"].sum())
    unk_cons = float(unknown["consumption_mwh"].sum())

    return {
        "mainland_counties": mainland_counties,
        "top_2_base_exposure_eur": _round_float(top2_exp, 2),
        "top_2_national_share_pct": _round_float((top2_exp / total_nat_exposure) * 100.0, 2)
        if total_nat_exposure > 0
        else None,
        "top_2_mainland_share_pct": _round_float((top2_exp / total_mainland_exposure) * 100.0, 2)
        if total_mainland_exposure > 0
        else None,
        "top_3_national_share_pct": _round_float((top3_exp / total_nat_exposure) * 100.0, 2)
        if total_nat_exposure > 0
        else None,
        "unknown_county": {
            "county_id": UNKNOWN_COUNTY_ID,
            "county": "UNKNOWN",
            "total_base_exposure_eur": _round_float(unk_exp, 2),
            "share_of_national_exposure_pct": _round_float((unk_exp / total_nat_exposure) * 100.0, 2)
            if total_nat_exposure > 0
            else None,
            "total_production_mwh": _round_float(unk_prod, 2),
            "share_of_national_production_pct": _round_float((unk_prod / total_nat_prod) * 100.0, 2)
            if total_nat_prod > 0
            else None,
            "total_consumption_mwh": _round_float(unk_cons, 2),
            "share_of_national_consumption_pct": _round_float((unk_cons / total_nat_cons) * 100.0, 2)
            if total_nat_cons > 0
            else None,
        },
    }


def _build_contract_findings(contract_seg: pd.DataFrame) -> dict[str, Any]:
    """Compute exposure & extreme-price risk metrics across Contract Types and Segment combinations."""
    total_exp = float(contract_seg["base_exposure_eur"].sum())
    neg_mask = contract_seg["is_negative_price"].fillna(False)

    agg_contracts = aggregate_contract_metrics(contract_seg, multiplier=1.0, has_negative_price=True)
    by_contract_type: dict[str, dict[str, Any]] = {}
    for row in agg_contracts.itertuples(index=False):
        by_contract_type[row.contract_type] = {
            "total_base_exposure_eur": _round_float(row.total_exposure_eur, 2),
            "shortage_exposure_eur": _round_float(row.shortage_exposure_eur, 2),
            "surplus_exposure_eur": _round_float(row.surplus_exposure_eur, 2),
            "exposure_share_pct": _round_float(row.exposure_share_pct, 2) if total_exp > 0 else None,
            "total_production_mwh": _round_float(row.total_production_mwh, 2),
            "total_consumption_mwh": _round_float(row.total_consumption_mwh, 2),
            "solar_export_ratio_pct": _round_float(row.solar_export_ratio_pct, 2),
            "aug_2022_crisis_exposure_eur": _round_float(row.aug_2022_crisis_exposure_eur, 2),
            "negative_price_hours_exposure_eur": _round_float(row.negative_price_hours_exposure_eur, 2),
        }

    by_segment_contract: list[dict[str, Any]] = []
    combos = (
        contract_seg[["customer_segment", "contract_type"]]
        .drop_duplicates()
        .sort_values(["customer_segment", "contract_type"])
    )
    for row in combos.itertuples(index=False):
        sub = contract_seg[
            (contract_seg["customer_segment"] == row.customer_segment)
            & (contract_seg["contract_type"] == row.contract_type)
        ]
        ramp_df = compute_evening_ramp(sub)
        by_segment_contract.append(
            {
                "customer_segment": row.customer_segment,
                "contract_type": row.contract_type,
                "avg_daily_evening_ramp_mwh": _round_float(ramp_df["evening_ramp_mwh"].mean(), 2),
                "max_hourly_ramp_mwh": _round_float(compute_max_hourly_ramp(sub), 2),
                "total_base_exposure_eur": _round_float(sub["base_exposure_eur"].sum(), 2),
                "negative_price_hours_exposure_eur": _round_float(
                    sub.loc[neg_mask.loc[sub.index], "base_exposure_eur"].sum(),
                    2,
                ),
            }
        )

    biz_spot_exp = float(
        contract_seg.loc[
            (contract_seg["customer_segment"] == "Business") & (contract_seg["contract_type"] == "Spot"),
            "base_exposure_eur",
        ].sum()
    )
    res_spot_exp = float(
        contract_seg.loc[
            (contract_seg["customer_segment"] == "Residential") & (contract_seg["contract_type"] == "Spot"),
            "base_exposure_eur",
        ].sum()
    )

    return {
        "by_contract_type": by_contract_type,
        "by_segment_contract": by_segment_contract,
        "business_spot_national_share_pct": _round_float((biz_spot_exp / total_exp) * 100.0, 2)
        if total_exp > 0
        else None,
        "residential_spot_national_share_pct": _round_float((res_spot_exp / total_exp) * 100.0, 2)
        if total_exp > 0
        else None,
    }


def generate_pipeline_summary(
    processed_dir: Path | str,
    quality_stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Read the 5 processed Parquet tables and return the single-source-of-truth summary dict."""
    proc = Path(processed_dir)
    daily = pd.read_parquet(proc / "daily_unit_summary.parquet")
    weather = pd.read_parquet(proc / "hourly_county_weather.parquet")
    market = pd.read_parquet(proc / "hourly_market_context.parquet")
    contract_seg = pd.read_parquet(proc / "hourly_contract_segment.parquet")

    return {
        "data_quality": _build_data_quality(proc, market, weather, quality_stats),
        "overview_kpis": _build_overview_kpis(daily, market, contract_seg),
        "duck_curve_findings": _build_duck_curve_findings(market, contract_seg),
        "weather_findings": _build_weather_findings(weather),
        "county_ranking": _build_county_ranking(daily),
        "contract_findings": _build_contract_findings(contract_seg),
    }


def main(argv: list[str] | None = None) -> None:
    """CLI entry point to regenerate pipeline_summary.json from processed Parquet tables."""
    parser = argparse.ArgumentParser(description="Generate pipeline_summary.json from processed Parquet files.")
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args(argv)

    summary = generate_pipeline_summary(args.processed_dir)
    out_path = args.processed_dir / "pipeline_summary.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
