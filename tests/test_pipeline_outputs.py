"""Contract tests verifying processed Parquet artifacts and pipeline_summary.json invariants."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.domain import CONTRACT_TYPE_ORDER, DAYLIGHT_HOURS, SEASON_ORDER, UNKNOWN_COUNTY_ID, UNKNOWN_COUNTY_NAME
from src.metrics import compute_evening_ramp, compute_max_hourly_ramp, compute_weighted_solar_export_ratio
from src.report_summary import generate_pipeline_summary

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


def test_processed_artifacts_exist_and_stay_within_size_budget():
    expected_files = [
        "daily_unit_summary.parquet",
        "monthly_hourly_profile.parquet",
        "hourly_county_weather.parquet",
        "hourly_market_context.parquet",
        "hourly_contract_segment.parquet",
        "pipeline_summary.json",
    ]
    for name in expected_files:
        assert (PROCESSED_DIR / name).exists(), f"Missing processed artifact: {name}"

    total_bytes = sum((PROCESSED_DIR / name).stat().st_size for name in expected_files)
    assert total_bytes <= 20 * 1024 * 1024
    assert total_bytes <= 20_000_000


def test_market_context_enforces_clean_window_dst_nulls_and_price_extremes():
    market = pd.read_parquet(PROCESSED_DIR / "hourly_market_context.parquet")

    assert len(market) == 15264
    assert market["date"].nunique() == 636
    assert market["datetime"].min() == pd.Timestamp("2021-09-01 00:00:00")
    assert market["datetime"].max() == pd.Timestamp("2023-05-29 23:00:00")

    # 4 DST transition 03:00 timestamps must remain NaN without imputation
    dst_energy_hours = pd.to_datetime(
        [
            "2021-10-31 03:00:00",
            "2022-03-27 03:00:00",
            "2022-10-30 03:00:00",
            "2023-03-26 03:00:00",
        ]
    )
    dst_rows = market[market["datetime"].isin(dst_energy_hours)]
    assert len(dst_rows) == 4
    assert dst_rows["production_mwh"].isna().all()
    assert dst_rows["consumption_mwh"].isna().all()
    assert dst_rows["net_load_mwh"].isna().all()
    assert dst_rows["simulated_imbalance_mwh"].isna().all()

    # 2 spring DST missing electricity price hours stay NaN
    missing_price_rows = market[market["day_ahead_price_eur_mwh"].isna()]
    assert len(missing_price_rows) == 2
    assert list(missing_price_rows["datetime"]) == list(
        pd.to_datetime(["2022-03-27 02:00:00", "2023-03-26 02:00:00"])
    )

    # Extreme prices preserved unclipped: 4000 EUR/MWh peak and 28 negative hours (24 in clean May 2023)
    assert market["day_ahead_price_eur_mwh"].max() == pytest.approx(4000.0)
    assert market["day_ahead_price_eur_mwh"].min() == pytest.approx(-10.06)
    neg = market[market["day_ahead_price_eur_mwh"] < 0]
    assert len(neg) == 28
    assert int(market["is_negative_price"].sum()) == 28
    assert len(neg[neg["year_month"] == "2023-05"]) == 24
    assert market["gas_price_mid_eur_mwh"].notna().all()


def test_unknown_county_and_domain_labels_across_tables():
    daily = pd.read_parquet(PROCESSED_DIR / "daily_unit_summary.parquet")
    monthly = pd.read_parquet(PROCESSED_DIR / "monthly_hourly_profile.parquet")
    weather = pd.read_parquet(PROCESSED_DIR / "hourly_county_weather.parquet")
    contract_seg = pd.read_parquet(PROCESSED_DIR / "hourly_contract_segment.parquet")

    # UNKNOWN county is present in national/unit tables with is_known_county=False, excluded from weather
    daily_unknown = daily[daily["county_id"] == UNKNOWN_COUNTY_ID]
    assert len(daily_unknown) == 636
    assert (daily_unknown["county"] == UNKNOWN_COUNTY_NAME).all()
    assert (~daily_unknown["is_known_county"]).all()
    assert (monthly[monthly["county_id"] == UNKNOWN_COUNTY_ID]["is_known_county"] == False).all()  # noqa: E712

    assert weather["county_id"].nunique() == 15
    assert UNKNOWN_COUNTY_ID not in set(weather["county_id"].unique())
    assert UNKNOWN_COUNTY_NAME not in set(weather["county"].unique())
    assert weather["is_known_county"].all()
    assert len(weather) == 15 * 15264

    # Domain vocabulary checks
    for df in (daily, monthly, contract_seg):
        assert set(df["customer_segment"].unique()) == {"Residential", "Business"}
        assert set(df["contract_type"].unique()) == set(CONTRACT_TYPE_ORDER)
        assert set(df["season"].unique()) == set(SEASON_ORDER)

    assert contract_seg[["customer_segment", "contract_type"]].drop_duplicates().shape[0] == 7

    # Weather forecast errors masked outside daylight 06:00-20:00
    day_lo, day_hi = DAYLIGHT_HOURS
    night_weather = weather[~weather["hour"].between(day_lo, day_hi)]
    assert night_weather["cloudcover_error_pp"].isna().all()
    assert night_weather["solar_radiation_error_wm2"].isna().all()


def test_additive_exposure_and_summary_single_source_of_truth():
    daily = pd.read_parquet(PROCESSED_DIR / "daily_unit_summary.parquet")
    monthly = pd.read_parquet(PROCESSED_DIR / "monthly_hourly_profile.parquet")
    market = pd.read_parquet(PROCESSED_DIR / "hourly_market_context.parquet")
    contract_seg = pd.read_parquet(PROCESSED_DIR / "hourly_contract_segment.parquet")
    weather = pd.read_parquet(PROCESSED_DIR / "hourly_county_weather.parquet")
    summary = json.loads((PROCESSED_DIR / "pipeline_summary.json").read_text(encoding="utf-8"))

    # Quality counts match spec
    dq = summary["data_quality"]
    assert dq["clean_days_count"] == 636
    assert dq["clean_hours_count"] == 15264
    assert dq["missing_target_rows"] == 528
    assert dq["missing_price_hours_count"] == 2
    assert dq["weather_stations_mainland"] == 49
    assert dq["mainland_counties_count"] == 15
    assert dq["negative_price_hours_count"] == 28
    assert dq["may_2023_negative_price_hours_count"] == 24
    assert dq["day_ahead_price_max_eur_mwh"] == pytest.approx(4000.0)

    # Exposure sums match identically across all 4 national tables and pipeline_summary.json
    national_tables = [daily, monthly, market, contract_seg]
    expected_total = float(daily["base_exposure_eur"].sum())
    for df in national_tables:
        total = float(df["base_exposure_eur"].sum())
        shortage = float(df["base_shortage_exposure_eur"].sum())
        surplus = float(df["base_surplus_exposure_eur"].sum())
        assert total == pytest.approx(expected_total, abs=0.05)
        assert shortage + surplus == pytest.approx(total, abs=0.05)

    assert summary["overview_kpis"]["total_base_exposure_eur"] == pytest.approx(expected_total, abs=0.05)

    # Mainland weather table matches is_known_county subset of daily_unit_summary
    known_daily_exp = float(daily.loc[daily["is_known_county"], "base_exposure_eur"].sum())
    weather_exp = float(weather["base_exposure_eur"].astype("float64").sum())
    assert weather_exp == pytest.approx(known_daily_exp, abs=0.05)
    assert (
        float(weather["base_shortage_exposure_eur"].astype("float64").sum())
        + float(weather["base_surplus_exposure_eur"].astype("float64").sum())
    ) == pytest.approx(weather_exp, abs=0.05)

    # Overview KPIs match independent recomputation from Parquet tables
    expected_ramp = float(compute_evening_ramp(market)["evening_ramp_mwh"].mean())
    expected_max_ramp = compute_max_hourly_ramp(market)
    expected_ser = float(
        compute_weighted_solar_export_ratio(
            float(daily["production_mwh"].sum()),
            float(daily["capacity_kw_hours"].sum()),
        )
    )
    assert summary["overview_kpis"]["avg_daily_evening_ramp_mwh"] == pytest.approx(expected_ramp, abs=0.02)
    assert summary["overview_kpis"]["max_hourly_ramp_mwh"] == pytest.approx(expected_max_ramp, abs=0.02)
    assert summary["overview_kpis"]["solar_export_ratio_pct"] == pytest.approx(expected_ser, abs=0.02)

    # Calling generate_pipeline_summary directly reproduces pipeline_summary.json
    regenerated = generate_pipeline_summary(PROCESSED_DIR)
    assert regenerated == summary
