"""Contract tests verifying processed Parquet artifacts and pipeline_summary.json invariants."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.domain import CONTRACT_TYPE_ORDER, DAYLIGHT_HOURS, SEASON_ORDER, UNKNOWN_COUNTY_ID, UNKNOWN_COUNTY_NAME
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

    # Independent direct pandas checks against pipeline_summary.json (no src.metrics / report_summary calls)
    parquet_bytes = sum((PROCESSED_DIR / f).stat().st_size for f in dq["parquet_files_bytes"])
    assert dq["total_processed_mb"] == pytest.approx(round(parquet_bytes / 1_000_000, 2), abs=0.01)
    assert dq["total_processed_mib"] == pytest.approx(round(parquet_bytes / (1024 * 1024), 2), abs=0.01)

    ov = summary["overview_kpis"]
    low_day = market[market["hour"].between(10, 15)].groupby("date")["net_load_mwh"].min()
    high_ev = market[market["hour"].between(17, 22)].groupby("date")["net_load_mwh"].max()
    expected_ramp = float((high_ev - low_day).mean())

    m_sorted = market.sort_values("datetime").reset_index(drop=True)
    consec_1h = m_sorted["datetime"].diff().dt.total_seconds() == 3600
    expected_max_ramp = float(m_sorted["net_load_mwh"].diff().where(consec_1h).max())
    expected_ser = (float(daily["production_mwh"].sum()) * 1000.0 / float(daily["capacity_kw_hours"].sum())) * 100.0

    assert ov["avg_daily_evening_ramp_mwh"] == pytest.approx(expected_ramp, abs=0.01)
    assert ov["max_hourly_ramp_mwh"] == pytest.approx(expected_max_ramp, abs=0.01)
    assert ov["solar_export_ratio_pct"] == pytest.approx(expected_ser, abs=0.01)
    assert ov["sensitivity_exposure_0_5x_eur"] == pytest.approx(expected_total * 0.5, abs=0.05)
    assert ov["sensitivity_exposure_2_0x_eur"] == pytest.approx(expected_total * 2.0, abs=0.05)

    aug_market = market[market["year_month"] == "2022-08"]
    aug_cs = contract_seg[contract_seg["year_month"] == "2022-08"]
    aug_total_exp = float(aug_market["base_exposure_eur"].sum())
    aug_spot_exp = float(aug_cs.loc[aug_cs["contract_type"] == "Spot", "base_exposure_eur"].sum())
    assert ov["aug_2022_median_price_eur_mwh"] == pytest.approx(
        float(aug_market["day_ahead_price_eur_mwh"].median()), abs=0.01
    )
    assert ov["aug_2022_total_exposure_eur"] == pytest.approx(aug_total_exp, abs=0.05)
    assert ov["aug_2022_exposure_share_pct"] == pytest.approx((aug_total_exp / expected_total) * 100.0, abs=0.02)
    assert ov["aug_2022_spot_share_pct"] == pytest.approx((aug_spot_exp / aug_total_exp) * 100.0, abs=0.02)

    neg_market = market[market["is_negative_price"].fillna(False)]
    neg_cs = contract_seg[contract_seg["is_negative_price"].fillna(False)]
    neg_exp = float(neg_market["base_exposure_eur"].sum())
    spot_neg_exp = float(neg_cs.loc[neg_cs["contract_type"] == "Spot", "base_exposure_eur"].sum())
    assert ov["negative_price_daylight_hours_count"] == int(neg_market["hour"].between(6, 20).sum())
    assert ov["negative_price_total_exposure_eur"] == pytest.approx(neg_exp, abs=0.02)
    assert ov["spot_negative_price_share_pct"] == pytest.approx((spot_neg_exp / neg_exp) * 100.0, abs=0.02)

    # Independent Duck Curve overall & segment checks
    dc = summary["duck_curve_findings"]
    hourly_means = market.groupby("hour")[["production_mwh", "net_load_mwh"]].mean()
    ev_means = hourly_means.loc[17:22, "net_load_mwh"]
    assert dc["overall"]["peak_production_hour"] == int(hourly_means["production_mwh"].idxmax())
    assert dc["overall"]["peak_production_mwh"] == pytest.approx(float(hourly_means["production_mwh"].max()), abs=0.01)
    assert dc["overall"]["trough_net_load_hour"] == int(hourly_means["net_load_mwh"].idxmin())
    assert dc["overall"]["trough_net_load_mwh"] == pytest.approx(float(hourly_means["net_load_mwh"].min()), abs=0.01)
    assert dc["overall"]["peak_evening_net_load_hour"] == int(ev_means.idxmax())
    assert dc["overall"]["peak_evening_net_load_mwh"] == pytest.approx(float(ev_means.max()), abs=0.01)

    seg_hourly = (
        contract_seg.groupby(["datetime", "customer_segment"], as_index=False)[
            ["production_mwh", "consumption_mwh", "net_load_mwh", "base_exposure_eur"]
        ]
        .sum(min_count=1)
        .assign(hour=lambda d: pd.to_datetime(d["datetime"]).dt.hour)
    )
    res_profile = seg_hourly[seg_hourly["customer_segment"] == "Residential"].groupby("hour")["net_load_mwh"].mean()
    res_dc = dc["by_customer_segment"]["Residential"]
    assert res_dc["negative_net_load_hours"] == sorted(res_profile[res_profile < 0].index.astype(int).tolist())
    assert res_dc["min_net_load_mwh"] == pytest.approx(float(res_profile.min()), abs=0.01)
    assert res_dc["min_net_load_hour"] == int(res_profile.idxmin())
    assert res_dc["max_net_load_mwh"] == pytest.approx(float(res_profile.max()), abs=0.01)

    # Independent Weather, County top-k, and Business/Residential Spot checks
    wf = summary["weather_findings"]
    daylight_weather = weather[weather["hour"].between(6, 20)]
    assert wf["daylight_observations_count"] == len(daylight_weather)
    low_err = float(
        daylight_weather.loc[daylight_weather["abs_solar_radiation_error_wm2"] <= 15.0, "abs_imbalance_mwh"].mean()
    )
    high_err = float(
        daylight_weather.loc[daylight_weather["abs_solar_radiation_error_wm2"] > 80.0, "abs_imbalance_mwh"].mean()
    )
    assert wf["forecast_error_jump"]["low_err_0_15_abs_mwh"] == pytest.approx(low_err, abs=0.01)
    assert wf["forecast_error_jump"]["high_err_gt_80_abs_mwh"] == pytest.approx(high_err, abs=0.01)
    assert wf["forecast_error_jump"]["jump_ratio"] == pytest.approx(high_err / low_err, abs=0.01)

    county_totals = (
        daily[daily["is_known_county"]].groupby("county")["base_exposure_eur"].sum().sort_values(ascending=False)
    )
    cr = summary["county_ranking"]
    assert cr["top_2_base_exposure_eur"] == pytest.approx(float(county_totals.iloc[:2].sum()), abs=0.05)
    assert cr["top_2_national_share_pct"] == pytest.approx(
        float(county_totals.iloc[:2].sum()) / expected_total * 100.0, abs=0.02
    )
    assert cr["top_3_national_share_pct"] == pytest.approx(
        float(county_totals.iloc[:3].sum()) / expected_total * 100.0, abs=0.02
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
    assert summary["contract_findings"]["business_spot_national_share_pct"] == pytest.approx(
        biz_spot_exp / expected_total * 100.0, abs=0.02
    )
    assert summary["contract_findings"]["residential_spot_national_share_pct"] == pytest.approx(
        res_spot_exp / expected_total * 100.0, abs=0.02
    )


def test_generate_pipeline_summary_on_synthetic_parquet_fixtures(tmp_path):
    # Two-day synthetic fixture with a morning spike at 08:00 higher than evening 20:00
    ts_aug = pd.to_datetime(
        [
            "2022-08-01 08:00:00",
            "2022-08-01 12:00:00",
            "2022-08-01 18:00:00",
            "2022-08-01 19:00:00",
            "2022-08-01 20:00:00",
        ]
    )
    ts_may = pd.to_datetime(
        [
            "2023-05-01 08:00:00",
            "2023-05-01 12:00:00",
            "2023-05-01 18:00:00",
            "2023-05-01 19:00:00",
            "2023-05-01 20:00:00",
        ]
    )

    biz_spot_aug = pd.DataFrame(
        {
            "datetime": ts_aug,
            "year_month": "2022-08",
            "season": "Summer",
            "customer_segment": "Business",
            "contract_type": "Spot",
            "production_mwh": [0.0, 4.0, 0.0, 0.0, 0.0],
            "consumption_mwh": [40.0, 10.0, 10.0, 20.0, 25.0],
            "net_load_mwh": [40.0, 6.0, 10.0, 20.0, 25.0],
            "capacity_kw_hours": [40_000.0] * 5,
            "base_exposure_eur": [100.0] * 5,
            "base_shortage_exposure_eur": [80.0] * 5,
            "base_surplus_exposure_eur": [20.0] * 5,
            "is_negative_price": [False] * 5,
        }
    )
    res_fixed_aug = pd.DataFrame(
        {
            "datetime": ts_aug,
            "year_month": "2022-08",
            "season": "Summer",
            "customer_segment": "Residential",
            "contract_type": "Fixed",
            "production_mwh": [2.0, 16.0, 2.0, 0.0, 0.0],
            "consumption_mwh": [12.0, 0.0, 2.0, 2.0, 5.0],
            "net_load_mwh": [10.0, -16.0, 0.0, 2.0, 5.0],
            "capacity_kw_hours": [10_000.0] * 5,
            "base_exposure_eur": [50.0] * 5,
            "base_shortage_exposure_eur": [0.0] * 5,
            "base_surplus_exposure_eur": [50.0] * 5,
            "is_negative_price": [False] * 5,
        }
    )
    biz_spot_may = pd.DataFrame(
        {
            "datetime": ts_may,
            "year_month": "2023-05",
            "season": "Spring",
            "customer_segment": "Business",
            "contract_type": "Spot",
            "production_mwh": [0.0, 4.0, 0.0, 0.0, 0.0],
            "consumption_mwh": [30.0, 14.0, 8.0, 12.0, 18.0],
            "net_load_mwh": [30.0, 10.0, 8.0, 12.0, 18.0],
            "capacity_kw_hours": [40_000.0] * 5,
            "base_exposure_eur": [25.0, 30.0, 25.0, 25.0, 25.0],
            "base_shortage_exposure_eur": [20.0, 30.0, 20.0, 20.0, 20.0],
            "base_surplus_exposure_eur": [5.0, 0.0, 5.0, 5.0, 5.0],
            "is_negative_price": [False, True, False, False, False],
        }
    )
    res_fixed_may = pd.DataFrame(
        {
            "datetime": ts_may,
            "year_month": "2023-05",
            "season": "Spring",
            "customer_segment": "Residential",
            "contract_type": "Fixed",
            "production_mwh": [4.0, 12.0, 0.0, 0.0, 0.0],
            "consumption_mwh": [14.0, 2.0, 2.0, 2.0, 2.0],
            "net_load_mwh": [10.0, -10.0, 2.0, 2.0, 2.0],
            "capacity_kw_hours": [10_000.0] * 5,
            "base_exposure_eur": [25.0, 20.0, 25.0, 25.0, 25.0],
            "base_shortage_exposure_eur": [25.0, 0.0, 25.0, 25.0, 25.0],
            "base_surplus_exposure_eur": [0.0, 20.0, 0.0, 0.0, 0.0],
            "is_negative_price": [False, True, False, False, False],
        }
    )
    contract_seg = pd.concat([biz_spot_aug, res_fixed_aug, biz_spot_may, res_fixed_may], ignore_index=True)

    market = pd.DataFrame(
        {
            "datetime": list(ts_aug) + list(ts_may),
            "date": [pd.Timestamp("2022-08-01")] * 5 + [pd.Timestamp("2023-05-01")] * 5,
            "year_month": ["2022-08"] * 5 + ["2023-05"] * 5,
            "season": ["Summer"] * 5 + ["Spring"] * 5,
            "hour": [8, 12, 18, 19, 20, 8, 12, 18, 19, 20],
            "production_mwh": [2.0, 20.0, 2.0, 0.0, 0.0, 4.0, 16.0, 0.0, 0.0, 0.0],
            "consumption_mwh": [52.0, 10.0, 12.0, 22.0, 30.0, 44.0, 16.0, 10.0, 14.0, 20.0],
            "net_load_mwh": [50.0, -10.0, 10.0, 22.0, 30.0, 40.0, 0.0, 10.0, 14.0, 20.0],
            "capacity_kw_hours": [50_000.0] * 10,
            "day_ahead_price_eur_mwh": [100.0, 100.0, 200.0, 200.0, 400.0, 50.0, -10.0, 50.0, 50.0, 100.0],
            "is_negative_price": [False] * 6 + [True] + [False] * 3,
            "base_exposure_eur": [150.0] * 5 + [50.0] * 5,
        }
    )

    daily = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2022-08-01", "2022-08-01", "2022-08-01", "2023-05-01", "2023-05-01", "2023-05-01"]
            ),
            "year_month": ["2022-08", "2022-08", "2022-08", "2023-05", "2023-05", "2023-05"],
            "season": ["Summer", "Summer", "Summer", "Spring", "Spring", "Spring"],
            "county_id": [0, 11, 12, 0, 11, 12],
            "county": ["Harjumaa", "Tartumaa", "UNKNOWN", "Harjumaa", "Tartumaa", "UNKNOWN"],
            "is_known_county": [True, True, False, True, True, False],
            "customer_segment": ["Business", "Residential", "Business", "Business", "Residential", "Business"],
            "contract_type": ["Spot", "Fixed", "Spot", "Spot", "Fixed", "Spot"],
            "production_mwh": [4.0, 20.0, 0.0, 4.0, 16.0, 0.0],
            "consumption_mwh": [80.0, 21.0, 25.0, 82.0, 22.0, 0.0],
            "net_load_mwh": [76.0, 1.0, 25.0, 78.0, 6.0, 0.0],
            "capacity_kw_hours": [100_000.0, 50_000.0, 100_000.0, 200_000.0, 50_000.0, 0.0],
            "shortage_mwh": [10.0, 2.0, 3.0, 4.0, 1.0, 0.0],
            "surplus_mwh": [1.0, 8.0, 2.0, 1.0, 5.0, 0.0],
            "base_exposure_eur": [300.0, 250.0, 200.0, 130.0, 120.0, 0.0],
            "base_shortage_exposure_eur": [240.0, 0.0, 160.0, 110.0, 100.0, 0.0],
            "base_surplus_exposure_eur": [60.0, 250.0, 40.0, 20.0, 20.0, 0.0],
        }
    )

    weather = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2022-08-01 08:00:00", "2022-08-01 12:00:00", "2022-08-01 02:00:00"]),
            "year_month": ["2022-08", "2022-08", "2022-08"],
            "season": ["Summer", "Summer", "Summer"],
            "hour": [8, 12, 2],
            "county_id": [0, 11, 0],
            "county": ["Harjumaa", "Tartumaa", "Harjumaa"],
            "is_known_county": [True, True, True],
            "production_mwh": [1.0, 4.0, 50.0],
            "capacity_kw_hours": [10_000.0, 10_000.0, 10_000.0],
            "solar_export_ratio_pct": [10.0, 40.0, 0.0],
            "temperature": [5.0, 25.0, 10.0],
            "cloudcover_pct": [90.0, 10.0, 50.0],
            "rain": [0.0, 0.0, 1.0],
            "snowfall": [1.0, 0.0, 0.0],
            "solar_radiation_wm2": [5.0, 600.0, 0.0],
            "cloudcover_error_pp": [10.0, -2.0, float("nan")],
            "abs_cloudcover_error_pp": [10.0, 2.0, float("nan")],
            "solar_radiation_error_wm2": [10.0, -100.0, float("nan")],
            "abs_solar_radiation_error_wm2": [10.0, 100.0, float("nan")],
            "simulated_imbalance_mwh": [0.5, 0.5, 9.0],
            "shortage_mwh": [0.5, 1.0, 9.0],
            "surplus_mwh": [0.0, 0.5, 0.0],
            "abs_imbalance_mwh": [0.5, 1.5, 9.0],
        }
    )

    daily.to_parquet(tmp_path / "daily_unit_summary.parquet", index=False)
    market.to_parquet(tmp_path / "hourly_market_context.parquet", index=False)
    contract_seg.to_parquet(tmp_path / "hourly_contract_segment.parquet", index=False)
    weather.to_parquet(tmp_path / "hourly_county_weather.parquet", index=False)
    pd.DataFrame({"hour": [12]}).to_parquet(tmp_path / "monthly_hourly_profile.parquet", index=False)

    summary = generate_pipeline_summary(tmp_path)

    dq = summary["data_quality"]
    assert dq["clean_days_count"] == 2
    assert dq["clean_hours_count"] == 10
    assert dq["mainland_counties_count"] == 2
    assert dq["negative_price_hours_count"] == 1
    assert dq["may_2023_negative_price_hours_count"] == 1

    ov = summary["overview_kpis"]
    assert ov["avg_daily_evening_ramp_mwh"] == 30.0
    assert ov["max_hourly_ramp_mwh"] == 12.0
    assert ov["solar_export_ratio_pct"] == 8.8
    assert ov["total_base_exposure_eur"] == 1000.0
    assert ov["sensitivity_exposure_0_5x_eur"] == 500.0
    assert ov["sensitivity_exposure_2_0x_eur"] == 2000.0
    assert ov["shortage_exposure_share_pct"] == 61.0
    assert ov["surplus_exposure_share_pct"] == 39.0
    assert ov["median_day_ahead_price_eur_mwh"] == 100.0
    assert ov["aug_2022_median_price_eur_mwh"] == 200.0
    assert ov["aug_2022_total_exposure_eur"] == 750.0
    assert ov["aug_2022_exposure_share_pct"] == 75.0
    assert ov["aug_2022_spot_share_pct"] == 66.67
    assert ov["negative_price_daylight_hours_count"] == 1
    assert ov["negative_price_total_exposure_eur"] == 50.0
    assert ov["spot_negative_price_share_pct"] == 60.0

    dc = summary["duck_curve_findings"]
    assert dc["overall"]["peak_production_hour"] == 12
    assert dc["overall"]["peak_production_mwh"] == 18.0
    assert dc["overall"]["trough_net_load_hour"] == 12
    assert dc["overall"]["trough_net_load_mwh"] == -5.0
    # 08:00 morning spike (45.0) must NOT win over 20:00 evening peak (25.0)
    assert dc["overall"]["peak_evening_net_load_hour"] == 20
    assert dc["overall"]["peak_evening_net_load_mwh"] == 25.0
    assert dc["by_customer_segment"]["Residential"]["negative_net_load_hours"] == [12]
    assert dc["by_customer_segment"]["Residential"]["min_net_load_mwh"] == -13.0
    assert dc["by_customer_segment"]["Residential"]["min_net_load_hour"] == 12
    assert dc["by_customer_segment"]["Residential"]["max_net_load_mwh"] == 10.0

    wf = summary["weather_findings"]
    assert wf["daylight_observations_count"] == 2
    assert wf["solar_export_ratio_highlights"]["solar_0_10_pct"] == 10.0
    assert wf["solar_export_ratio_highlights"]["solar_gt_500_pct"] == 40.0
    assert wf["solar_export_ratio_highlights"]["snow_pct"] == 10.0
    assert wf["solar_export_ratio_highlights"]["dry_pct"] == 40.0
    assert wf["forecast_error_jump"]["low_err_0_15_abs_mwh"] == 0.5
    assert wf["forecast_error_jump"]["high_err_gt_80_abs_mwh"] == 1.5
    assert wf["forecast_error_jump"]["jump_ratio"] == 3.0

    cr = summary["county_ranking"]
    assert cr["top_2_base_exposure_eur"] == 800.0
    assert cr["top_2_national_share_pct"] == 80.0
    assert cr["top_2_mainland_share_pct"] == 100.0
    assert cr["unknown_county"]["total_base_exposure_eur"] == 200.0

    cf = summary["contract_findings"]
    assert cf["business_spot_national_share_pct"] == 63.0
    assert cf["residential_spot_national_share_pct"] == 0.0
    assert cf["by_contract_type"]["Spot"]["total_base_exposure_eur"] == 630.0
    assert cf["by_contract_type"]["Fixed"]["total_base_exposure_eur"] == 370.0
