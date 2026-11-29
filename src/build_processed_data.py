"""Modular Pandas data pipeline turning raw Enefit CSVs into 5 processed Parquet tables."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.domain import (  # noqa: E402
    CLEAN_END,
    CLEAN_START,
    CONTRACT_TYPE_MAP,
    CUSTOMER_SEGMENT_MAP,
    SEASON_MAP,
    UNKNOWN_COUNTY_ID,
    format_county_name,
)
from src.metrics import (  # noqa: E402
    compute_estimated_imbalance_exposure,
    compute_net_load,
    compute_simulated_imbalance,
    compute_weather_forecast_error,
    compute_weighted_solar_export_ratio,
)
from src.report_summary import generate_pipeline_summary  # noqa: E402

WEATHER_CHUNK_SIZE = 200_000

_TABLE_SORT_KEYS: dict[str, list[str]] = {
    "daily_unit_summary": ["prediction_unit_id", "date"],
    "monthly_hourly_profile": ["county_id", "customer_segment", "contract_type", "year_month", "hour"],
    "hourly_county_weather": ["county_id", "datetime"],
    "hourly_market_context": ["datetime"],
    "hourly_contract_segment": ["customer_segment", "contract_type", "datetime"],
}

_MWH_AND_RATIO_COLS = (
    "production_mwh",
    "consumption_mwh",
    "net_load_mwh",
    "simulated_imbalance_mwh",
    "shortage_mwh",
    "surplus_mwh",
    "abs_imbalance_mwh",
    "solar_export_ratio_pct",
)


def load_county_map(raw_dir: Path) -> dict[int, str]:
    """Load county_id -> formatted County name dictionary from raw JSON."""
    mapping_path = raw_dir / "county_id_to_name_map.json"
    raw_map = json.loads(mapping_path.read_text(encoding="utf-8"))
    return {int(cid): format_county_name(int(cid), name) for cid, name in raw_map.items()}


def load_station_mapping(
    raw_dir: Path,
    county_map: dict[int, str],
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Load rounded weather station -> mainland County mapping (49 mainland stations)."""
    stations = pd.read_csv(raw_dir / "weather_station_to_county_mapping.csv")
    total_points = int(len(stations))
    mainland = stations[stations["county"].notna()].copy()
    mainland["county_id"] = mainland["county"].astype("int16")
    mainland["county"] = mainland["county_id"].astype(int).map(county_map)
    mainland["lat_r"] = mainland["latitude"].round(1)
    mainland["lon_r"] = mainland["longitude"].round(1)
    mainland = mainland[["lat_r", "lon_r", "county_id", "county"]].drop_duplicates()

    stats = {
        "weather_stations_total": total_points,
        "weather_stations_mainland": int(len(mainland)),
        "weather_stations_sea_dropped": total_points - int(len(mainland)),
    }
    return mainland, stats


def load_and_clean_energy(
    raw_dir: Path,
    county_map: dict[int, str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Load and clean train.csv, client.csv, electricity_prices.csv, and gas_prices.csv."""
    clean_start_ts = pd.Timestamp(CLEAN_START)
    clean_end_ts = pd.Timestamp(CLEAN_END)

    train_raw = pd.read_csv(
        raw_dir / "train.csv",
        usecols=[
            "county",
            "is_business",
            "product_type",
            "target",
            "is_consumption",
            "datetime",
            "prediction_unit_id",
        ],
        parse_dates=["datetime"],
    )
    raw_train_rows = int(len(train_raw))
    train_clean = train_raw[
        (train_raw["datetime"] >= clean_start_ts) & (train_raw["datetime"] <= clean_end_ts)
    ].copy()
    clean_train_rows = int(len(train_clean))
    missing_target_rows = int(train_clean["target"].isna().sum())

    unit_pairs = train_clean[["prediction_unit_id", "county", "is_business", "product_type"]].drop_duplicates()
    if unit_pairs["prediction_unit_id"].duplicated().any():
        raise ValueError("prediction_unit_id is not 1-to-1 with (county, is_business, product_type).")

    pivoted = (
        train_clean.pivot(
            index=["datetime", "prediction_unit_id", "county", "is_business", "product_type"],
            columns="is_consumption",
            values="target",
        )
        .rename(columns={0: "production_kwh", 1: "consumption_kwh"})
        .reset_index()
    )
    pivoted.columns.name = None
    pivoted["production_mwh"] = pivoted["production_kwh"] / 1000.0
    pivoted["consumption_mwh"] = pivoted["consumption_kwh"] / 1000.0
    pivoted["net_load_mwh"] = compute_net_load(pivoted["consumption_mwh"], pivoted["production_mwh"])
    pivoted["date"] = pivoted["datetime"].dt.normalize()

    client_raw = pd.read_csv(
        raw_dir / "client.csv",
        usecols=["product_type", "county", "eic_count", "installed_capacity", "is_business", "date"],
        parse_dates=["date"],
    )
    client_clean = client_raw[
        (client_raw["date"] >= clean_start_ts.normalize()) & (client_raw["date"] <= clean_end_ts.normalize())
    ].copy()

    energy = pivoted.merge(
        client_clean,
        on=["date", "county", "is_business", "product_type"],
        how="left",
    )
    if energy["eic_count"].isna().any() or energy["installed_capacity"].isna().any():
        raise ValueError("Found energy rows without matching client.csv capacity/EIC records.")
    if (energy["installed_capacity"] <= 0).any():
        raise ValueError("Unexpected non-positive installed_capacity in clean client window.")

    energy["installed_capacity_kw"] = energy["installed_capacity"].astype("float64")
    energy["capacity_kw_hours"] = energy["installed_capacity_kw"].where(energy["production_mwh"].notna())

    energy["county_id"] = energy["county"].astype("int16")
    energy["county"] = energy["county_id"].astype(int).map(county_map)
    energy["is_known_county"] = energy["county_id"] != UNKNOWN_COUNTY_ID
    energy["customer_segment"] = energy["is_business"].map(CUSTOMER_SEGMENT_MAP)
    energy["contract_type"] = energy["product_type"].map(CONTRACT_TYPE_MAP)
    energy["hour"] = energy["datetime"].dt.hour.astype("int8")
    energy["year_month"] = energy["datetime"].dt.strftime("%Y-%m")
    energy["season"] = energy["datetime"].dt.month.map(SEASON_MAP)

    prices_raw = pd.read_csv(
        raw_dir / "electricity_prices.csv",
        usecols=["forecast_date", "euros_per_mwh"],
        parse_dates=["forecast_date"],
    ).rename(columns={"forecast_date": "datetime", "euros_per_mwh": "day_ahead_price_eur_mwh"})
    raw_price_rows = int(len(prices_raw))
    raw_neg_price_hours = int((prices_raw["day_ahead_price_eur_mwh"] < 0).sum())
    prices_clean = prices_raw[
        (prices_raw["datetime"] >= clean_start_ts) & (prices_raw["datetime"] <= clean_end_ts)
    ].copy()
    if prices_clean["datetime"].duplicated().any():
        raise ValueError("Duplicate timestamps found in electricity_prices.csv.")

    energy = energy.merge(prices_clean, on="datetime", how="left")
    energy = compute_simulated_imbalance(
        energy,
        unit_col="prediction_unit_id",
        datetime_col="datetime",
        net_load_col="net_load_mwh",
    )
    energy["base_exposure_eur"] = compute_estimated_imbalance_exposure(
        energy["simulated_imbalance_mwh"],
        energy["day_ahead_price_eur_mwh"],
        multiplier=1.0,
    )
    energy["base_shortage_exposure_eur"] = (
        energy["base_exposure_eur"]
        .where(energy["simulated_imbalance_mwh"] > 0, 0.0)
        .where(energy["base_exposure_eur"].notna())
    )
    energy["base_surplus_exposure_eur"] = (
        energy["base_exposure_eur"]
        .where(energy["simulated_imbalance_mwh"] < 0, 0.0)
        .where(energy["base_exposure_eur"].notna())
    )

    gas_raw = pd.read_csv(
        raw_dir / "gas_prices.csv",
        usecols=["forecast_date", "lowest_price_per_mwh", "highest_price_per_mwh"],
        parse_dates=["forecast_date"],
    ).rename(
        columns={
            "forecast_date": "date",
            "lowest_price_per_mwh": "gas_price_low_eur_mwh",
            "highest_price_per_mwh": "gas_price_high_eur_mwh",
        }
    )
    gas_clean = gas_raw[
        (gas_raw["date"] >= clean_start_ts.normalize()) & (gas_raw["date"] <= clean_end_ts.normalize())
    ].copy()
    gas_clean["gas_price_mid_eur_mwh"] = (
        gas_clean["gas_price_low_eur_mwh"] + gas_clean["gas_price_high_eur_mwh"]
    ) / 2.0

    stats = {
        "raw_train_rows": raw_train_rows,
        "clean_train_rows": clean_train_rows,
        "clean_unit_hour_rows": int(len(energy)),
        "missing_target_rows": missing_target_rows,
        "missing_target_unit_hours": int(pivoted["production_mwh"].isna().sum()),
        "client_clean_rows": int(len(client_clean)),
        "client_match_rate_pct": 100.0,
        "raw_price_rows": raw_price_rows,
        "clean_price_rows": int(len(prices_clean)),
        "raw_negative_price_hours_count": raw_neg_price_hours,
        "gas_clean_rows": int(len(gas_clean)),
        "unique_prediction_units": int(unit_pairs["prediction_unit_id"].nunique()),
    }
    return energy, prices_clean, gas_clean, stats


def load_and_clean_weather(
    raw_dir: Path,
    station_map: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load historical and D-1 forecast weather in chunks, align to 15 mainland counties, and compute errors."""
    clean_start_ts = pd.Timestamp(CLEAN_START)
    clean_end_ts = pd.Timestamp(CLEAN_END)
    station_coords = station_map[["lat_r", "lon_r", "county_id", "county"]]

    hw_usecols = [
        "datetime",
        "latitude",
        "longitude",
        "temperature",
        "rain",
        "snowfall",
        "cloudcover_total",
        "shortwave_radiation",
    ]
    hw_raw_rows = 0
    hw_chunks: list[pd.DataFrame] = []
    for chunk in pd.read_csv(
        raw_dir / "historical_weather.csv",
        usecols=hw_usecols,
        parse_dates=["datetime"],
        chunksize=WEATHER_CHUNK_SIZE,
    ):
        hw_raw_rows += len(chunk)
        chunk = chunk[(chunk["datetime"] >= clean_start_ts) & (chunk["datetime"] <= clean_end_ts)].copy()
        if chunk.empty:
            continue
        chunk["lat_r"] = chunk["latitude"].round(1)
        chunk["lon_r"] = chunk["longitude"].round(1)
        merged = chunk.merge(station_coords, on=["lat_r", "lon_r"], how="inner")
        if not merged.empty:
            hw_chunks.append(merged)

    hw_all = pd.concat(hw_chunks, ignore_index=True)
    hw_station_clean = hw_all.groupby(["datetime", "county_id", "county", "lat_r", "lon_r"], as_index=False)[
        ["temperature", "rain", "snowfall", "cloudcover_total", "shortwave_radiation"]
    ].mean()
    hw_county = (
        hw_station_clean.groupby(["datetime", "county_id", "county"], as_index=False)[
            ["temperature", "rain", "snowfall", "cloudcover_total", "shortwave_radiation"]
        ]
        .mean()
        .rename(
            columns={
                "cloudcover_total": "cloudcover_pct",
                "shortwave_radiation": "solar_radiation_wm2",
            }
        )
    )

    fw_usecols = [
        "origin_datetime",
        "forecast_datetime",
        "latitude",
        "longitude",
        "cloudcover_total",
        "surface_solar_radiation_downwards",
    ]
    fw_raw_rows = 0
    fw_chunks: list[pd.DataFrame] = []
    for chunk in pd.read_csv(
        raw_dir / "forecast_weather.csv",
        usecols=fw_usecols,
        parse_dates=["origin_datetime", "forecast_datetime"],
        chunksize=WEATHER_CHUNK_SIZE,
    ):
        fw_raw_rows += len(chunk)
        chunk = chunk[
            (chunk["forecast_datetime"] >= clean_start_ts) & (chunk["forecast_datetime"] <= clean_end_ts)
        ].copy()
        if chunk.empty:
            continue
        day_diff = chunk["forecast_datetime"].dt.normalize() - chunk["origin_datetime"].dt.normalize()
        chunk = chunk[day_diff == pd.Timedelta(1, "D")].copy()
        if chunk.empty:
            continue
        chunk["lat_r"] = chunk["latitude"].round(1)
        chunk["lon_r"] = chunk["longitude"].round(1)
        merged = chunk.merge(station_coords, on=["lat_r", "lon_r"], how="inner")
        if not merged.empty:
            merged["forecast_cloudcover_pct"] = (merged["cloudcover_total"] * 100.0).clip(0.0, 100.0)
            merged["forecast_solar_radiation_wm2"] = merged["surface_solar_radiation_downwards"].clip(lower=0.0)
            fw_chunks.append(merged)

    fw_all = pd.concat(fw_chunks, ignore_index=True)
    fw_duplicates_collapsed = int(fw_all.duplicated(["forecast_datetime", "county_id", "lat_r", "lon_r"]).sum())
    fw_station_clean = fw_all.groupby(["forecast_datetime", "county_id", "lat_r", "lon_r"], as_index=False)[
        ["forecast_cloudcover_pct", "forecast_solar_radiation_wm2"]
    ].mean()
    fw_county = (
        fw_station_clean.groupby(["forecast_datetime", "county_id"], as_index=False)[
            ["forecast_cloudcover_pct", "forecast_solar_radiation_wm2"]
        ]
        .mean()
        .rename(columns={"forecast_datetime": "datetime"})
    )

    weather = hw_county.merge(fw_county, on=["datetime", "county_id"], how="left")
    err_df = compute_weather_forecast_error(
        forecast_cloud_pct=weather["forecast_cloudcover_pct"],
        actual_cloud_pct=weather["cloudcover_pct"],
        forecast_solar_wm2=weather["forecast_solar_radiation_wm2"],
        actual_solar_wm2=weather["solar_radiation_wm2"],
        hour=weather["datetime"].dt.hour,
    )
    weather = pd.concat([weather, err_df], axis=1)

    for col in (
        "temperature",
        "cloudcover_pct",
        "solar_radiation_wm2",
        "forecast_cloudcover_pct",
        "forecast_solar_radiation_wm2",
        "cloudcover_error_pp",
        "abs_cloudcover_error_pp",
        "solar_radiation_error_wm2",
        "abs_solar_radiation_error_wm2",
    ):
        weather[col] = weather[col].round(1).astype("float32")
    for col in ("rain", "snowfall"):
        weather[col] = weather[col].round(2).astype("float32")

    stats = {
        "historical_weather_raw_rows": hw_raw_rows,
        "historical_weather_county_hours": int(len(hw_county)),
        "forecast_weather_raw_rows": fw_raw_rows,
        "forecast_weather_d1_county_hours": int(len(fw_county)),
        "forecast_weather_dst_duplicates_averaged": fw_duplicates_collapsed,
    }
    return weather, stats


def build_aggregated_tables(
    energy_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    prices_df: pd.DataFrame,
    gas_df: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Aggregate clean unit-hourly data into the 5 Parquet tables for Streamlit."""
    work = energy_df.copy()
    work["_valid_energy"] = work["net_load_mwh"].notna().astype("int8")
    work["_valid_imb"] = work["simulated_imbalance_mwh"].notna().astype("int8")
    work["_shortage_hr"] = (work["simulated_imbalance_mwh"] > 0).astype("int8")
    work["_surplus_hr"] = (work["simulated_imbalance_mwh"] < 0).astype("int8")

    sum_cols = [
        "capacity_kw_hours",
        "production_mwh",
        "consumption_mwh",
        "net_load_mwh",
        "simulated_imbalance_mwh",
        "shortage_mwh",
        "surplus_mwh",
        "abs_imbalance_mwh",
        "base_exposure_eur",
        "base_shortage_exposure_eur",
        "base_surplus_exposure_eur",
    ]

    # 1. daily_unit_summary.parquet
    daily_keys = [
        "date",
        "county_id",
        "county",
        "is_known_county",
        "customer_segment",
        "contract_type",
        "prediction_unit_id",
        "year_month",
        "season",
    ]
    daily_grp = work.groupby(daily_keys, as_index=False)
    daily_sums = daily_grp[sum_cols].sum(min_count=1)
    daily_counts = daily_grp.agg(
        eic_count=("eic_count", "first"),
        installed_capacity_kw=("installed_capacity_kw", "first"),
        valid_energy_hours=("_valid_energy", "sum"),
        valid_imbalance_hours=("_valid_imb", "sum"),
        shortage_hours=("_shortage_hr", "sum"),
        surplus_hours=("_surplus_hr", "sum"),
    )
    daily_unit_summary = daily_counts.merge(daily_sums, on=daily_keys, how="inner")
    daily_unit_summary["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        daily_unit_summary["production_mwh"],
        daily_unit_summary["capacity_kw_hours"],
    )

    # 2. monthly_hourly_profile.parquet
    monthly_keys = [
        "year_month",
        "season",
        "county_id",
        "county",
        "is_known_county",
        "customer_segment",
        "contract_type",
        "hour",
    ]
    monthly_grp = work.groupby(monthly_keys, as_index=False)
    monthly_sums = monthly_grp[sum_cols].sum(min_count=1)
    monthly_counts = monthly_grp.agg(
        days_observed=("date", "nunique"),
        valid_energy_hours=("_valid_energy", "sum"),
        valid_imbalance_hours=("_valid_imb", "sum"),
        mean_eic_count=("eic_count", "mean"),
        mean_installed_capacity_kw=("installed_capacity_kw", "mean"),
    )
    monthly_hourly_profile = monthly_counts.merge(monthly_sums, on=monthly_keys, how="inner")
    monthly_hourly_profile["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        monthly_hourly_profile["production_mwh"],
        monthly_hourly_profile["capacity_kw_hours"],
    )

    # 3. hourly_county_weather.parquet (15 mainland counties only)
    known_energy = work[work["is_known_county"]]
    county_keys = ["datetime", "date", "year_month", "season", "hour", "county_id", "county", "is_known_county"]
    county_grp = known_energy.groupby(county_keys, as_index=False)
    county_sums = county_grp[sum_cols].sum(min_count=1)
    county_meta = county_grp.agg(
        active_units=("prediction_unit_id", "nunique"),
        eic_count=("eic_count", "sum"),
        installed_capacity_kw=("installed_capacity_kw", "sum"),
        day_ahead_price_eur_mwh=("day_ahead_price_eur_mwh", "first"),
    )
    county_hourly = county_meta.merge(county_sums, on=county_keys, how="inner")
    county_hourly["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        county_hourly["production_mwh"],
        county_hourly["capacity_kw_hours"],
    )
    hourly_county_weather = weather_df.merge(
        county_hourly,
        on=["datetime", "county_id", "county"],
        how="inner",
    )
    hourly_county_weather = hourly_county_weather[
        [
            "datetime",
            "date",
            "year_month",
            "season",
            "hour",
            "county_id",
            "county",
            "is_known_county",
            "active_units",
            "eic_count",
            "installed_capacity_kw",
            "capacity_kw_hours",
            "production_mwh",
            "consumption_mwh",
            "net_load_mwh",
            "solar_export_ratio_pct",
            "day_ahead_price_eur_mwh",
            "simulated_imbalance_mwh",
            "shortage_mwh",
            "surplus_mwh",
            "abs_imbalance_mwh",
            "base_exposure_eur",
            "base_shortage_exposure_eur",
            "base_surplus_exposure_eur",
            "temperature",
            "rain",
            "snowfall",
            "cloudcover_pct",
            "solar_radiation_wm2",
            "forecast_cloudcover_pct",
            "forecast_solar_radiation_wm2",
            "cloudcover_error_pp",
            "abs_cloudcover_error_pp",
            "solar_radiation_error_wm2",
            "abs_solar_radiation_error_wm2",
        ]
    ]

    # 4. hourly_market_context.parquet (national including UNKNOWN)
    market_keys = ["datetime", "date", "year_month", "season", "hour"]
    market_grp = work.groupby(market_keys, as_index=False)
    market_sums = market_grp[sum_cols].sum(min_count=1)
    market_meta = market_grp.agg(
        active_units=("prediction_unit_id", "nunique"),
        eic_count=("eic_count", "sum"),
        installed_capacity_kw=("installed_capacity_kw", "sum"),
    )
    hourly_market_context = (
        market_meta.merge(market_sums, on=market_keys, how="inner")
        .merge(prices_df, on="datetime", how="left")
        .merge(gas_df, on="date", how="left")
    )
    hourly_market_context["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        hourly_market_context["production_mwh"],
        hourly_market_context["capacity_kw_hours"],
    )
    hourly_market_context["is_negative_price"] = (
        hourly_market_context["day_ahead_price_eur_mwh"] < 0
    ).fillna(False)
    hourly_market_context["is_crisis_peak"] = (
        hourly_market_context["day_ahead_price_eur_mwh"] >= 4000.0
    ).fillna(False)

    # 5. hourly_contract_segment.parquet (7 combinations including UNKNOWN)
    seg_keys = ["datetime", "date", "year_month", "season", "hour", "customer_segment", "contract_type"]
    seg_grp = work.groupby(seg_keys, as_index=False)
    seg_sums = seg_grp[sum_cols].sum(min_count=1)
    seg_meta = seg_grp.agg(
        active_units=("prediction_unit_id", "nunique"),
        eic_count=("eic_count", "sum"),
        installed_capacity_kw=("installed_capacity_kw", "sum"),
    )
    hourly_contract_segment = seg_meta.merge(seg_sums, on=seg_keys, how="inner").merge(
        prices_df,
        on="datetime",
        how="left",
    )
    hourly_contract_segment["solar_export_ratio_pct"] = compute_weighted_solar_export_ratio(
        hourly_contract_segment["production_mwh"],
        hourly_contract_segment["capacity_kw_hours"],
    )
    hourly_contract_segment["is_negative_price"] = (
        hourly_contract_segment["day_ahead_price_eur_mwh"] < 0
    ).fillna(False)

    return {
        "daily_unit_summary": daily_unit_summary,
        "monthly_hourly_profile": monthly_hourly_profile,
        "hourly_county_weather": hourly_county_weather,
        "hourly_market_context": hourly_market_context,
        "hourly_contract_segment": hourly_contract_segment,
    }


def _write_optimized_parquet(name: str, df: pd.DataFrame, out_path: Path) -> None:
    """Sort, downcast high-volume floats, and write zstd + byte-stream-split Parquet."""
    out = df.sort_values(_TABLE_SORT_KEYS[name]).reset_index(drop=True)
    if name == "hourly_county_weather":
        for col in out.select_dtypes("float64").columns:
            out[col] = out[col].round(4).astype("float32") if col in _MWH_AND_RATIO_COLS else out[col].astype("float32")
    else:
        for col in out.select_dtypes("float64").columns:
            if not col.startswith("base_"):
                out[col] = out[col].astype("float32")

    table = pa.Table.from_pandas(out, preserve_index=False)
    float_cols = [col for col, dtype in zip(table.schema.names, table.schema.types) if pa.types.is_floating(dtype)]
    pq.write_table(
        table,
        out_path,
        compression="zstd",
        compression_level=19,
        use_dictionary=[col for col in table.schema.names if col not in float_cols],
        use_byte_stream_split=float_cols,
    )


def save_quality_report(processed_dir: Path, quality_stats: dict[str, Any]) -> dict[str, Any]:
    """Generate and persist pipeline_summary.json from the saved Parquet tables."""
    summary = generate_pipeline_summary(processed_dir, quality_stats=quality_stats)
    summary_path = processed_dir / "pipeline_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> None:
    """CLI entry point for building processed Enefit Parquet datasets and summary JSON."""
    parser = argparse.ArgumentParser(description="Build processed Parquet tables from raw Enefit CSV files.")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args(argv)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    county_map = load_county_map(args.raw_dir)
    station_map, station_stats = load_station_mapping(args.raw_dir, county_map)
    energy_df, prices_df, gas_df, energy_stats = load_and_clean_energy(args.raw_dir, county_map)
    weather_df, weather_stats = load_and_clean_weather(args.raw_dir, station_map)

    tables = build_aggregated_tables(energy_df, weather_df, prices_df, gas_df)
    for name, df in tables.items():
        _write_optimized_parquet(name, df, args.out_dir / f"{name}.parquet")

    quality_stats = {**station_stats, **energy_stats, **weather_stats}
    summary = save_quality_report(args.out_dir, quality_stats)
    print(
        f"Saved {len(tables)} Parquet tables ({summary['data_quality']['total_processed_mb']} MB total) "
        f"to {args.out_dir}"
    )


if __name__ == "__main__":
    main()
