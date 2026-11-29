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

from src.domain import (  # noqa: E402
    CLEAN_END,
    CLEAN_START,
    CONTRACT_TYPE_ORDER,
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
            "total_processed_mb": round(sum(file_sizes.values()) / (1024 * 1024), 2),
        }
    )
    return merged_quality


def _build_overview_kpis(daily: pd.DataFrame, market: pd.DataFrame) -> dict[str, Any]:
    """Compute default Overview tab KPIs from national market and daily unit tables."""
    evening_ramp_df = compute_evening_ramp(market)
    total_prod = float(daily["production_mwh"].sum())
    total_cons = float(daily["consumption_mwh"].sum())
    total_net = float(daily["net_load_mwh"].sum())
    total_cap_kwhours = float(daily["capacity_kw_hours"].sum())
    total_exposure = float(daily["base_exposure_eur"].sum())
    total_shortage_exp = float(daily["base_shortage_exposure_eur"].sum())
    total_surplus_exp = float(daily["base_surplus_exposure_eur"].sum())
    neg_mask = market["is_negative_price"].fillna(False)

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
        "negative_price_hours_count": int(neg_mask.sum()),
        "may_2023_negative_price_hours_count": int((neg_mask & (market["year_month"] == "2023-05")).sum()),
    }


def _build_duck_curve_findings(market: pd.DataFrame, contract_seg: pd.DataFrame) -> dict[str, Any]:
    """Compute Duck Curve metrics overall, by Estonian season, and by Customer Segment."""
    hourly_avg = market.groupby("hour", as_index=False)[["production_mwh", "consumption_mwh", "net_load_mwh"]].mean()
    peak_prod_hour = int(hourly_avg.loc[hourly_avg["production_mwh"].idxmax(), "hour"])
    trough_net_hour = int(hourly_avg.loc[hourly_avg["net_load_mwh"].idxmin(), "hour"])
    peak_evening_net_hour = int(hourly_avg.loc[hourly_avg["net_load_mwh"].idxmax(), "hour"])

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
    by_segment: dict[str, dict[str, Any]] = {}
    for segment in ("Residential", "Business"):
        sub = seg_hourly[seg_hourly["customer_segment"] == segment]
        ramp_df = compute_evening_ramp(sub)
        prod = float(sub["production_mwh"].sum())
        cap = float(sub["capacity_kw_hours"].sum())
        by_segment[segment] = {
            "avg_daily_evening_ramp_mwh": _round_float(ramp_df["evening_ramp_mwh"].mean(), 2),
            "max_hourly_ramp_mwh": _round_float(compute_max_hourly_ramp(sub), 2),
            "solar_export_ratio_pct": _round_float(compute_weighted_solar_export_ratio(prod, cap), 2),
            "total_production_mwh": _round_float(prod, 2),
            "total_consumption_mwh": _round_float(sub["consumption_mwh"].sum(), 2),
            "total_net_load_mwh": _round_float(sub["net_load_mwh"].sum(), 2),
            "total_base_exposure_eur": _round_float(sub["base_exposure_eur"].sum(), 2),
        }

    return {
        "overall": {
            "peak_production_hour": peak_prod_hour,
            "trough_net_load_hour": trough_net_hour,
            "peak_evening_net_load_hour": peak_evening_net_hour,
        },
        "by_season": by_season,
        "by_customer_segment": by_segment,
    }


def _build_weather_findings(weather: pd.DataFrame) -> dict[str, Any]:
    """Compute weather-to-solar relationships and daylight D-1 forecast error summary."""
    day_lo, day_hi = DAYLIGHT_HOURS
    daylight = weather[weather["hour"].between(day_lo, day_hi)]

    return {
        "daylight_hours_window": f"{day_lo:02d}:00-{day_hi:02d}:00",
        "all_hours_correlations_with_solar_export_ratio": {
            "solar_radiation_wm2": _safe_corr(weather["solar_radiation_wm2"], weather["solar_export_ratio_pct"]),
            "cloudcover_pct": _safe_corr(weather["cloudcover_pct"], weather["solar_export_ratio_pct"]),
            "temperature": _safe_corr(weather["temperature"], weather["solar_export_ratio_pct"]),
            "rain": _safe_corr(weather["rain"], weather["solar_export_ratio_pct"]),
            "snowfall": _safe_corr(weather["snowfall"], weather["solar_export_ratio_pct"]),
        },
        "daylight_correlations_with_solar_export_ratio": {
            "solar_radiation_wm2": _safe_corr(daylight["solar_radiation_wm2"], daylight["solar_export_ratio_pct"]),
            "cloudcover_pct": _safe_corr(daylight["cloudcover_pct"], daylight["solar_export_ratio_pct"]),
            "temperature": _safe_corr(daylight["temperature"], daylight["solar_export_ratio_pct"]),
            "rain": _safe_corr(daylight["rain"], daylight["solar_export_ratio_pct"]),
            "snowfall": _safe_corr(daylight["snowfall"], daylight["solar_export_ratio_pct"]),
        },
        "forecast_error_daylight": {
            "mean_cloudcover_error_pp": _round_float(daylight["cloudcover_error_pp"].mean(), 2),
            "mae_cloudcover_error_pp": _round_float(daylight["abs_cloudcover_error_pp"].mean(), 2),
            "mean_solar_radiation_error_wm2": _round_float(daylight["solar_radiation_error_wm2"].mean(), 2),
            "mae_solar_radiation_error_wm2": _round_float(daylight["abs_solar_radiation_error_wm2"].mean(), 2),
            "corr_abs_solar_error_vs_abs_imbalance": _safe_corr(
                daylight["abs_solar_radiation_error_wm2"],
                daylight["abs_imbalance_mwh"],
            ),
            "corr_abs_cloud_error_vs_abs_imbalance": _safe_corr(
                daylight["abs_cloudcover_error_pp"],
                daylight["abs_imbalance_mwh"],
            ),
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
                ),
                "share_of_mainland_exposure_pct": _round_float(
                    (row.total_base_exposure_eur / total_mainland_exposure) * 100.0,
                    2,
                ),
                "total_production_mwh": _round_float(row.total_production_mwh, 2),
                "total_consumption_mwh": _round_float(row.total_consumption_mwh, 2),
                "solar_export_ratio_pct": _round_float(
                    compute_weighted_solar_export_ratio(row.total_production_mwh, row.capacity_kw_hours),
                    2,
                ),
            }
        )

    unknown = daily[~daily["is_known_county"]]
    unk_exp = float(unknown["base_exposure_eur"].sum())
    unk_prod = float(unknown["production_mwh"].sum())
    unk_cons = float(unknown["consumption_mwh"].sum())

    return {
        "mainland_counties": mainland_counties,
        "unknown_county": {
            "county_id": UNKNOWN_COUNTY_ID,
            "county": "UNKNOWN",
            "total_base_exposure_eur": _round_float(unk_exp, 2),
            "share_of_national_exposure_pct": _round_float((unk_exp / total_nat_exposure) * 100.0, 2),
            "total_production_mwh": _round_float(unk_prod, 2),
            "share_of_national_production_pct": _round_float((unk_prod / total_nat_prod) * 100.0, 2),
            "total_consumption_mwh": _round_float(unk_cons, 2),
            "share_of_national_consumption_pct": _round_float((unk_cons / total_nat_cons) * 100.0, 2),
        },
    }


def _build_contract_findings(contract_seg: pd.DataFrame) -> dict[str, Any]:
    """Compute exposure & extreme-price risk metrics across Contract Types and Segment combinations."""
    total_exp = float(contract_seg["base_exposure_eur"].sum())
    neg_mask = contract_seg["is_negative_price"].fillna(False)
    aug_2022_mask = contract_seg["year_month"] == "2022-08"

    by_contract_type: dict[str, dict[str, Any]] = {}
    for contract in CONTRACT_TYPE_ORDER:
        sub = contract_seg[contract_seg["contract_type"] == contract]
        exp = float(sub["base_exposure_eur"].sum())
        prod = float(sub["production_mwh"].sum())
        cap = float(sub["capacity_kw_hours"].sum())
        by_contract_type[contract] = {
            "total_base_exposure_eur": _round_float(exp, 2),
            "shortage_exposure_eur": _round_float(sub["base_shortage_exposure_eur"].sum(), 2),
            "surplus_exposure_eur": _round_float(sub["base_surplus_exposure_eur"].sum(), 2),
            "exposure_share_pct": _round_float((exp / total_exp) * 100.0, 2) if total_exp > 0 else None,
            "total_production_mwh": _round_float(prod, 2),
            "total_consumption_mwh": _round_float(sub["consumption_mwh"].sum(), 2),
            "solar_export_ratio_pct": _round_float(compute_weighted_solar_export_ratio(prod, cap), 2),
            "aug_2022_crisis_exposure_eur": _round_float(
                sub.loc[aug_2022_mask.loc[sub.index], "base_exposure_eur"].sum(),
                2,
            ),
            "negative_price_hours_exposure_eur": _round_float(
                sub.loc[neg_mask.loc[sub.index], "base_exposure_eur"].sum(),
                2,
            ),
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

    return {
        "by_contract_type": by_contract_type,
        "by_segment_contract": by_segment_contract,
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
        "overview_kpis": _build_overview_kpis(daily, market),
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
