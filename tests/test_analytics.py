"""Vertical-slice tests at the public src.analytics seam."""

from __future__ import annotations

from dataclasses import replace
import math

import pandas as pd
import pytest

from src.analytics import (
    DEFAULT_FILTERS,
    FilterState,
    compute_contract_risk_comparison,
    compute_cost_direction_summary,
    compute_county_exposure_ranking,
    compute_duck_curve_comparison,
    compute_duck_curve_profile,
    compute_duck_curve_summary,
    compute_forecast_error_vs_imbalance,
    compute_overview_kpis,
    compute_weather_factor_profile,
    compute_weather_kpis,
    filter_contract_segment,
    filter_county_weather,
    filter_daily_summary,
    filter_market_context,
    filter_monthly_hourly,
)
from src.data_loader import (
    load_daily_unit_summary,
    load_hourly_contract_segment,
    load_hourly_county_weather,
    load_hourly_market_context,
    load_monthly_hourly_profile,
    load_pipeline_summary,
)


def test_filter_functions_apply_dimensions_month_bounds_and_known_county():
    assert DEFAULT_FILTERS == FilterState(
        season="Semua Musim",
        month_start="2021-09",
        month_end="2023-05",
        county="Semua (Nasional)",
        customer_segment="Semua",
        contract_type="Semua",
        multiplier=1.0,
    )

    daily = pd.DataFrame(
        {
            "year_month": ["2022-05", "2022-08", "2022-08", "2022-08"],
            "season": ["Spring", "Summer", "Summer", "Summer"],
            "county": ["Harjumaa", "Harjumaa", "Tartumaa", "UNKNOWN"],
            "is_known_county": [True, True, True, False],
            "customer_segment": ["Business", "Residential", "Business", "Business"],
            "contract_type": ["Spot", "Spot", "Combined", "Spot"],
            "base_exposure_eur": [100.0, 200.0, 300.0, 400.0],
        }
    )
    monthly = daily.assign(hour=[12, 12, 12, 12])
    market = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2022-05-01 12:00", "2022-08-01 12:00"]),
            "year_month": ["2022-05", "2022-08"],
            "season": ["Spring", "Summer"],
        }
    )
    contract_seg = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2022-08-01 12:00", "2022-08-01 12:00"]),
            "year_month": ["2022-08", "2022-08"],
            "season": ["Summer", "Summer"],
            "customer_segment": ["Residential", "Business"],
            "contract_type": ["Spot", "Combined"],
        }
    )
    weather = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2022-08-01 12:00", "2022-08-01 12:00", "2022-08-01 12:00"]),
            "year_month": ["2022-08", "2022-08", "2022-08"],
            "season": ["Summer", "Summer", "Summer"],
            "county": ["Harjumaa", "Tartumaa", "UNKNOWN"],
            "is_known_county": [True, True, False],
        }
    )

    # Reversed month bounds should normalize cleanly and include 2022-06..2022-09 Summer Harjumaa Residential Spot
    flt = FilterState(
        season="Summer",
        month_start="2022-09",
        month_end="2022-06",
        county="Harjumaa",
        customer_segment="Residential",
        contract_type="Spot",
    )
    assert list(filter_daily_summary(daily, flt)["base_exposure_eur"]) == [200.0]
    assert list(filter_monthly_hourly(monthly, flt)["base_exposure_eur"]) == [200.0]
    assert list(filter_market_context(market, flt)["year_month"]) == ["2022-08"]
    assert list(filter_contract_segment(contract_seg, flt)["customer_segment"]) == ["Residential"]
    assert list(filter_county_weather(weather, flt)["county"]) == ["Harjumaa"]

    # Default filter excludes UNKNOWN in weather while retaining UNKNOWN in daily/monthly
    assert len(filter_daily_summary(daily, DEFAULT_FILTERS)) == 4
    assert len(filter_monthly_hourly(monthly, DEFAULT_FILTERS)) == 4
    assert list(filter_county_weather(weather, DEFAULT_FILTERS)["county"]) == ["Harjumaa", "Tartumaa"]

    # Non-existent combination yields empty DataFrames without error
    empty_flt = FilterState(customer_segment="Residential", contract_type="Combined")
    assert filter_daily_summary(daily, empty_flt).empty
    assert filter_contract_segment(contract_seg, empty_flt).empty


def test_compute_overview_kpis_matches_pipeline_summary_multiplier_and_empty_state():
    daily = load_daily_unit_summary()
    market = load_hourly_market_context()
    contract_seg = load_hourly_contract_segment()
    weather = load_hourly_county_weather()
    monthly = load_monthly_hourly_profile()
    summary = load_pipeline_summary()["overview_kpis"]

    kpis = compute_overview_kpis(daily, market, contract_seg, weather, monthly, DEFAULT_FILTERS)
    assert kpis["is_empty"] is False
    assert kpis["ramp_is_profile_approx"] is False
    assert kpis["avg_daily_evening_ramp_mwh"] == pytest.approx(summary["avg_daily_evening_ramp_mwh"], abs=0.01)
    assert kpis["max_hourly_ramp_mwh"] == pytest.approx(summary["max_hourly_ramp_mwh"], abs=0.01)
    assert kpis["solar_export_ratio_pct"] == pytest.approx(summary["solar_export_ratio_pct"], abs=0.01)
    assert kpis["estimated_exposure_eur"] == pytest.approx(summary["total_base_exposure_eur"], abs=0.05)
    assert kpis["median_day_ahead_price_eur_mwh"] == pytest.approx(summary["median_day_ahead_price_eur_mwh"], abs=0.01)
    assert kpis["negative_price_hours_count"] == 28
    assert kpis["may_2023_negative_price_hours_count"] == 24

    half = compute_overview_kpis(daily, market, contract_seg, weather, monthly, replace(DEFAULT_FILTERS, multiplier=0.5))
    double = compute_overview_kpis(daily, market, contract_seg, weather, monthly, replace(DEFAULT_FILTERS, multiplier=2.0))
    assert half["estimated_exposure_eur"] == pytest.approx(summary["total_base_exposure_eur"] * 0.5, abs=0.05)
    assert double["estimated_exposure_eur"] == pytest.approx(summary["total_base_exposure_eur"] * 2.0, abs=0.05)

    empty_combo = compute_overview_kpis(
        daily,
        market,
        contract_seg,
        weather,
        monthly,
        FilterState(customer_segment="Residential", contract_type="Combined"),
    )
    assert empty_combo["is_empty"] is True
    assert math.isnan(empty_combo["estimated_exposure_eur"])
    assert math.isnan(empty_combo["solar_export_ratio_pct"])

    empty_season = compute_overview_kpis(
        daily,
        market,
        contract_seg,
        weather,
        monthly,
        FilterState(season="Summer", month_start="2021-09", month_end="2021-12"),
    )
    assert empty_season["is_empty"] is True
    assert math.isnan(empty_season["median_day_ahead_price_eur_mwh"])
    assert empty_season["negative_price_hours_count"] == 0


def test_compute_overview_kpis_routes_segment_county_and_combined_ramps():
    daily = load_daily_unit_summary()
    market = load_hourly_market_context()
    contract_seg = load_hourly_contract_segment()
    weather = load_hourly_county_weather()
    monthly = load_monthly_hourly_profile()
    summary = load_pipeline_summary()

    # Branch 2: Segment-filtered national -> hourly_contract_segment aggregation
    res_expected = summary["duck_curve_findings"]["by_customer_segment"]["Residential"]
    res_kpis = compute_overview_kpis(
        daily,
        market,
        contract_seg,
        weather,
        monthly,
        FilterState(customer_segment="Residential"),
    )
    assert res_kpis["ramp_is_profile_approx"] is False
    assert res_kpis["avg_daily_evening_ramp_mwh"] == pytest.approx(res_expected["avg_daily_evening_ramp_mwh"], abs=0.01)
    assert res_kpis["max_hourly_ramp_mwh"] == pytest.approx(res_expected["max_hourly_ramp_mwh"], abs=0.01)
    assert res_kpis["solar_export_ratio_pct"] == pytest.approx(res_expected["solar_export_ratio_pct"], abs=0.01)
    assert res_kpis["estimated_exposure_eur"] == pytest.approx(res_expected["total_base_exposure_eur"], abs=0.05)

    # Branch 2b: Contract-filtered national -> sums Residential + Business for Spot
    spot_expected = summary["contract_findings"]["by_contract_type"]["Spot"]
    spot_kpis = compute_overview_kpis(
        daily,
        market,
        contract_seg,
        weather,
        monthly,
        FilterState(contract_type="Spot"),
    )
    assert spot_kpis["ramp_is_profile_approx"] is False
    assert spot_kpis["estimated_exposure_eur"] == pytest.approx(spot_expected["total_base_exposure_eur"], abs=0.05)

    # Branch 3: County-only filter -> synthetic worked example + Harjumaa totals
    harju_expected = next(c for c in summary["county_ranking"]["mainland_counties"] if c["county"] == "Harjumaa")
    harju_kpis = compute_overview_kpis(
        daily,
        market,
        contract_seg,
        weather,
        monthly,
        FilterState(county="Harjumaa"),
    )
    assert harju_kpis["ramp_is_profile_approx"] is False
    assert harju_kpis["estimated_exposure_eur"] == pytest.approx(harju_expected["total_base_exposure_eur"], abs=0.05)
    assert harju_kpis["solar_export_ratio_pct"] == pytest.approx(harju_expected["solar_export_ratio_pct"], abs=0.01)
    assert harju_kpis["avg_daily_evening_ramp_mwh"] != pytest.approx(summary["overview_kpis"]["avg_daily_evening_ramp_mwh"])

    # Branch 4: County + Segment filter -> profile-based ramp approximation flagged transparently
    synth_daily = pd.DataFrame(
        {
            "date": pd.to_datetime(["2022-07-01"]),
            "year_month": ["2022-07"],
            "season": ["Summer"],
            "county": ["Harjumaa"],
            "is_known_county": [True],
            "customer_segment": ["Residential"],
            "contract_type": ["Spot"],
            "production_mwh": [2.0],
            "capacity_kw_hours": [20_000.0],
            "base_exposure_eur": [500.0],
        }
    )
    synth_market = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2022-07-01 12:00", "2022-07-01 19:00"]),
            "year_month": ["2022-07", "2022-07"],
            "season": ["Summer", "Summer"],
            "day_ahead_price_eur_mwh": [100.0, 200.0],
            "is_negative_price": [False, False],
        }
    )
    synth_monthly = pd.DataFrame(
        {
            "year_month": ["2022-07", "2022-07", "2022-07", "2022-07"],
            "season": ["Summer", "Summer", "Summer", "Summer"],
            "county": ["Harjumaa", "Harjumaa", "Harjumaa", "Harjumaa"],
            "is_known_county": [True, True, True, True],
            "customer_segment": ["Residential", "Residential", "Residential", "Residential"],
            "contract_type": ["Spot", "Spot", "Spot", "Spot"],
            "hour": [12, 18, 19, 20],
            "valid_energy_hours": [10, 10, 10, 10],
            "consumption_mwh": [20.0, 50.0, 120.0, 80.0],
            "production_mwh": [50.0, 10.0, 0.0, 0.0],
            "net_load_mwh": [-30.0, 40.0, 120.0, 80.0],  # averages: -3.0, 4.0, 12.0, 8.0
        }
    )
    combo_kpis = compute_overview_kpis(
        synth_daily,
        synth_market,
        contract_seg.iloc[0:0],
        weather.iloc[0:0],
        synth_monthly,
        FilterState(county="Harjumaa", customer_segment="Residential"),
    )
    assert combo_kpis["ramp_is_profile_approx"] is True
    assert combo_kpis["avg_daily_evening_ramp_mwh"] == pytest.approx(15.0)  # 12.0 - (-3.0)
    assert combo_kpis["max_hourly_ramp_mwh"] == pytest.approx(8.0)  # 12.0 - 4.0 (hour 18->19)


def test_compute_duck_curve_profile_and_summary():
    # Synthetic worked example: 2 months with unequal calendar_days and multiple segments
    synth_monthly = pd.DataFrame(
        {
            "year_month": ["2022-06", "2022-06", "2022-07"],
            "season": ["Summer", "Summer", "Summer"],
            "county": ["Harjumaa", "Harjumaa", "Harjumaa"],
            "is_known_county": [True, True, True],
            "customer_segment": ["Residential", "Business", "Residential"],
            "contract_type": ["Spot", "Spot", "Spot"],
            "hour": [12, 12, 12],
            "valid_energy_hours": [20, 18, 10],  # month 2022-06 has calendar_days=max(20,18)=20; 2022-07 has 10
            "consumption_mwh": [100.0, 200.0, 150.0],  # total = 450 / 30 days = 15.0
            "production_mwh": [240.0, 60.0, 120.0],  # total = 420 / 30 days = 14.0
            "net_load_mwh": [-140.0, 140.0, 30.0],  # total = 30 / 30 days = 1.0
        }
    )
    synth_profile = compute_duck_curve_profile(synth_monthly, DEFAULT_FILTERS)
    assert len(synth_profile) == 1
    assert synth_profile.iloc[0]["consumption_mwh"] == pytest.approx(15.0)
    assert synth_profile.iloc[0]["production_mwh"] == pytest.approx(14.0)
    assert synth_profile.iloc[0]["net_load_mwh"] == pytest.approx(1.0)
    assert int(synth_profile.iloc[0]["calendar_days"]) == 30

    # Real processed data check against hourly_market_context means and pipeline_summary hours
    monthly = load_monthly_hourly_profile()
    market = load_hourly_market_context()
    summary = load_pipeline_summary()

    profile = compute_duck_curve_profile(monthly, DEFAULT_FILTERS)
    assert list(profile["hour"]) == list(range(24))

    market_means = (
        market.groupby("hour", as_index=False)[["consumption_mwh", "production_mwh", "net_load_mwh"]]
        .mean()
        .sort_values("hour")
        .reset_index(drop=True)
    )
    for col in ("consumption_mwh", "production_mwh", "net_load_mwh"):
        assert (profile[col] - market_means[col]).abs().max() < 1e-4

    dc_summary = compute_duck_curve_summary(profile)
    assert dc_summary["is_empty"] is False
    assert dc_summary["peak_production_hour"] == summary["duck_curve_findings"]["overall"]["peak_production_hour"]
    assert dc_summary["trough_net_load_hour"] == summary["duck_curve_findings"]["overall"]["trough_net_load_hour"]
    assert dc_summary["peak_evening_net_load_hour"] == summary["duck_curve_findings"]["overall"]["peak_evening_net_load_hour"]
    assert dc_summary["evening_ramp_mwh"] == pytest.approx(20.64, abs=0.05)

    # Passing exact daily/hourly ramps preserves exact overview numbers while retaining profile hours
    exact_summary = compute_duck_curve_summary(
        profile,
        exact_evening_ramp=24.95,
        exact_max_hourly_ramp=25.51,
        ramp_is_profile_approx=False,
    )
    assert exact_summary["evening_ramp_mwh"] == pytest.approx(24.95)
    assert exact_summary["max_hourly_ramp_mwh"] == pytest.approx(25.51)
    assert exact_summary["ramp_is_profile_approx"] is False

    empty_profile = compute_duck_curve_profile(
        monthly,
        FilterState(customer_segment="Residential", contract_type="Combined"),
    )
    assert empty_profile.empty
    assert compute_duck_curve_summary(empty_profile)["is_empty"] is True


def test_compute_duck_curve_summary_restricts_evening_peak_to_17_22_with_fallback():
    morning_spike_profile = pd.DataFrame(
        {
            "hour": [8, 12, 16, 17, 19, 22, 23],
            "production_mwh": [1.0, 20.0, 4.0, 1.0, 0.0, 0.0, 0.0],
            "consumption_mwh": [101.0, 10.0, 74.0, 21.0, 45.0, 46.0, 80.0],
            "net_load_mwh": [100.0, -10.0, 70.0, 20.0, 45.0, 46.0, 80.0],
        }
    )
    summary = compute_duck_curve_summary(morning_spike_profile)
    assert summary["is_empty"] is False
    assert summary["peak_production_hour"] == 12
    assert summary["trough_net_load_hour"] == 12
    # Morning spike at 08:00 (100.0) and late night 23:00 (80.0) must not override evening window 17..22 (max 46.0 at 22:00)
    assert summary["peak_evening_net_load_hour"] == 22
    assert summary["peak_evening_net_load_mwh"] == pytest.approx(46.0)

    # Boundary test at hour 17
    boundary_17 = pd.DataFrame(
        {
            "hour": [8, 12, 17, 20],
            "production_mwh": [1.0, 15.0, 1.0, 0.0],
            "consumption_mwh": [91.0, 5.0, 51.0, 30.0],
            "net_load_mwh": [90.0, -10.0, 50.0, 30.0],
        }
    )
    boundary_summary = compute_duck_curve_summary(boundary_17)
    assert boundary_summary["peak_evening_net_load_hour"] == 17
    assert boundary_summary["peak_evening_net_load_mwh"] == pytest.approx(50.0)

    # Partial fixture with no rows in 17..22 falls back cleanly to 24h maximum
    partial_no_evening = pd.DataFrame(
        {
            "hour": [8, 12, 14],
            "production_mwh": [1.0, 15.0, 10.0],
            "consumption_mwh": [61.0, 5.0, 15.0],
            "net_load_mwh": [60.0, -10.0, 5.0],
        }
    )
    fallback_summary = compute_duck_curve_summary(partial_no_evening)
    assert fallback_summary["peak_evening_net_load_hour"] == 8
    assert fallback_summary["peak_evening_net_load_mwh"] == pytest.approx(60.0)


def test_compute_duck_curve_comparison_segments_and_seasons():
    monthly = load_monthly_hourly_profile()

    # Segment comparison ignores active customer_segment filter so both segments appear
    seg_comp = compute_duck_curve_comparison(
        monthly,
        FilterState(customer_segment="Residential"),
        compare_by="customer_segment",
    )
    assert list(seg_comp.columns) == [
        "hour",
        "group",
        "consumption_mwh",
        "production_mwh",
        "net_load_mwh",
        "calendar_days",
    ]
    assert seg_comp["group"].unique().tolist() == ["Residential", "Business"]
    assert len(seg_comp) == 48
    noon_res = seg_comp.loc[(seg_comp["group"] == "Residential") & (seg_comp["hour"] == 12), "net_load_mwh"].iloc[0]
    noon_biz = seg_comp.loc[(seg_comp["group"] == "Business") & (seg_comp["hour"] == 12), "net_load_mwh"].iloc[0]
    assert noon_res < 0.0  # Residential becomes net exporter at midday on average
    assert noon_biz > 10.0  # Business stays net importer at midday

    # Season comparison ignores active season filter so all 4 Estonian seasons appear
    season_comp = compute_duck_curve_comparison(
        monthly,
        FilterState(season="Winter"),
        compare_by="season",
    )
    assert season_comp["group"].unique().tolist() == ["Winter", "Spring", "Summer", "Autumn"]
    assert len(season_comp) == 96
    noon_summer = season_comp.loc[(season_comp["group"] == "Summer") & (season_comp["hour"] == 12), "net_load_mwh"].iloc[0]
    noon_winter = season_comp.loc[(season_comp["group"] == "Winter") & (season_comp["hour"] == 12), "net_load_mwh"].iloc[0]
    assert noon_summer < noon_winter

    # Combined contract exists only in Business
    combined_comp = compute_duck_curve_comparison(
        monthly,
        FilterState(contract_type="Combined"),
        compare_by="customer_segment",
    )
    assert combined_comp["group"].unique().tolist() == ["Business"]

    # Empty date/season slice returns empty comparison frame
    empty_comp = compute_duck_curve_comparison(
        monthly,
        FilterState(season="Summer", month_start="2021-09", month_end="2021-12"),
        compare_by="customer_segment",
    )
    assert empty_comp.empty

    with pytest.raises(ValueError):
        compute_duck_curve_comparison(monthly, DEFAULT_FILTERS, compare_by="unknown")


def test_compute_weather_kpis_daylight_excludes_unknown_and_handles_empty():
    # Synthetic check: night hours (02:00) and UNKNOWN county must be excluded from daylight KPIs
    synth = pd.DataFrame(
        {
            "year_month": ["2022-06", "2022-06", "2022-06", "2022-06"],
            "season": ["Summer", "Summer", "Summer", "Summer"],
            "hour": [2, 6, 20, 12],
            "county": ["Harjumaa", "Harjumaa", "Tartumaa", "UNKNOWN"],
            "is_known_county": [True, True, True, False],
            "cloudcover_error_pp": [99.0, 10.0, -2.0, 88.0],
            "abs_cloudcover_error_pp": [99.0, 10.0, 2.0, 88.0],
            "solar_radiation_error_wm2": [500.0, 30.0, -10.0, 400.0],
            "abs_solar_radiation_error_wm2": [500.0, 30.0, 10.0, 400.0],
        }
    )
    synth_kpis = compute_weather_kpis(synth, DEFAULT_FILTERS)
    assert synth_kpis["is_empty"] is False
    assert synth_kpis["daylight_hours_count"] == 2
    assert synth_kpis["mean_cloudcover_error_pp"] == pytest.approx(4.0)
    assert synth_kpis["mae_cloudcover_error_pp"] == pytest.approx(6.0)
    assert synth_kpis["mean_solar_radiation_error_wm2"] == pytest.approx(10.0)
    assert synth_kpis["mae_solar_radiation_error_wm2"] == pytest.approx(20.0)

    # Real data check matches pipeline_summary.json["weather_findings"]["forecast_error_daylight"]
    weather = load_hourly_county_weather()
    summary = load_pipeline_summary()["weather_findings"]["forecast_error_daylight"]
    real_kpis = compute_weather_kpis(weather, DEFAULT_FILTERS)
    assert real_kpis["is_empty"] is False
    assert real_kpis["mae_cloudcover_error_pp"] == pytest.approx(summary["mae_cloudcover_error_pp"], abs=0.01)
    assert real_kpis["mean_cloudcover_error_pp"] == pytest.approx(summary["mean_cloudcover_error_pp"], abs=0.01)
    assert real_kpis["mae_solar_radiation_error_wm2"] == pytest.approx(summary["mae_solar_radiation_error_wm2"], abs=0.01)
    assert real_kpis["mean_solar_radiation_error_wm2"] == pytest.approx(summary["mean_solar_radiation_error_wm2"], abs=0.01)
    assert real_kpis["daylight_hours_count"] == 143_100

    # Empty season/month slice returns clean empty struct
    empty_kpis = compute_weather_kpis(
        weather,
        FilterState(season="Summer", month_start="2021-09", month_end="2021-12"),
    )
    assert empty_kpis["is_empty"] is True
    assert empty_kpis["daylight_hours_count"] == 0
    assert math.isnan(empty_kpis["mae_cloudcover_error_pp"])
    assert math.isnan(empty_kpis["mae_solar_radiation_error_wm2"])


def test_compute_weather_factor_profile_weighted_ratio_all_factors_and_empty():
    # Synthetic worked example: capacity-weighted ratio excludes night and UNKNOWN
    synth = pd.DataFrame(
        {
            "year_month": ["2022-06", "2022-06", "2022-06", "2022-06"],
            "season": ["Summer", "Summer", "Summer", "Summer"],
            "hour": [12, 13, 2, 12],
            "county": ["Harjumaa", "Tartumaa", "Harjumaa", "UNKNOWN"],
            "is_known_county": [True, True, True, False],
            "solar_radiation_wm2": [550.0, 520.0, 550.0, 550.0],
            "cloudcover_pct": [10.0, 15.0, 10.0, 10.0],
            "temperature": [22.0, 21.0, 22.0, 22.0],
            "rain": [0.0, 0.0, 0.0, 0.0],
            "snowfall": [0.0, 0.0, 0.0, 0.0],
            "production_mwh": [1.0, 4.0, 100.0, 100.0],  # valid daylight known sum = 5.0 MWh = 5000 kWh
            "capacity_kw_hours": [10_000.0, 10_000.0, 10_000.0, 10_000.0],  # sum = 20000 -> ratio = 25.0%
        }
    )
    sr_synth = compute_weather_factor_profile(synth, DEFAULT_FILTERS, "Solar Radiation")
    assert list(sr_synth.columns) == ["bin_label", "solar_export_ratio_pct", "avg_production_mwh", "hours_count"]
    assert len(sr_synth) == 1
    assert sr_synth.iloc[0]["bin_label"] == ">500 W/m²"
    assert sr_synth.iloc[0]["solar_export_ratio_pct"] == pytest.approx(25.0)
    assert sr_synth.iloc[0]["avg_production_mwh"] == pytest.approx(2.5)
    assert int(sr_synth.iloc[0]["hours_count"]) == 2

    # Real data across all 4 core factors
    weather = load_hourly_county_weather()
    sr = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Solar Radiation")
    assert len(sr) == 5
    assert sr["solar_export_ratio_pct"].is_monotonic_increasing
    assert sr.iloc[0]["solar_export_ratio_pct"] < 0.2
    assert sr.iloc[-1]["solar_export_ratio_pct"] == pytest.approx(41.64, abs=0.05)

    cc = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Cloud Cover")
    assert len(cc) == 4
    assert cc["solar_export_ratio_pct"].is_monotonic_decreasing
    assert cc.iloc[0]["solar_export_ratio_pct"] == pytest.approx(18.88, abs=0.05)
    assert cc.iloc[-1]["solar_export_ratio_pct"] == pytest.approx(3.22, abs=0.05)

    temp = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Temperature")
    assert len(temp) == 4
    assert temp["solar_export_ratio_pct"].is_monotonic_increasing

    precip = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Snowfall / Rain")
    assert len(precip) == 3
    by_label = precip.set_index("bin_label")["solar_export_ratio_pct"]
    assert by_label["Salju / Campuran Salju"] < 1.5
    assert by_label["Kering (Tanpa Hujan/Salju)"] > 10.0

    # Empty filter yields empty DataFrame with expected schema
    empty_prof = compute_weather_factor_profile(
        weather,
        FilterState(season="Summer", month_start="2021-09", month_end="2021-12"),
        "Solar Radiation",
    )
    assert empty_prof.empty
    assert list(empty_prof.columns) == ["bin_label", "solar_export_ratio_pct", "avg_production_mwh", "hours_count"]

    with pytest.raises(ValueError):
        compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Wind Speed")


def test_compute_forecast_error_vs_imbalance_bins_daylight_and_empty():
    # Synthetic worked example: excludes night (03:00), UNKNOWN county, and NaN imbalance
    synth = pd.DataFrame(
        {
            "year_month": ["2022-06"] * 5,
            "season": ["Summer"] * 5,
            "hour": [10, 12, 3, 12, 14],
            "county": ["Harjumaa", "Harjumaa", "Harjumaa", "UNKNOWN", "Harjumaa"],
            "is_known_county": [True, True, True, False, True],
            "abs_solar_radiation_error_wm2": [10.0, 90.0, 90.0, 90.0, 12.0],
            "abs_cloudcover_error_pp": [5.0, 60.0, 60.0, 60.0, 5.0],
            "simulated_imbalance_mwh": [0.4, -1.2, 5.0, 5.0, float("nan")],
            "shortage_mwh": [0.4, 0.0, 5.0, 5.0, float("nan")],
            "surplus_mwh": [0.0, 1.2, 0.0, 0.0, float("nan")],
            "abs_imbalance_mwh": [0.4, 1.2, 5.0, 5.0, float("nan")],
        }
    )
    res = compute_forecast_error_vs_imbalance(synth, DEFAULT_FILTERS)
    assert list(res.columns) == ["bin_label", "shortage_mwh", "surplus_mwh", "abs_imbalance_mwh", "hours_count"]
    assert len(res) == 2
    assert list(res["bin_label"]) == ["0–15 W/m²", ">80 W/m²"]
    assert res.iloc[0]["shortage_mwh"] == pytest.approx(0.4)
    assert res.iloc[1]["surplus_mwh"] == pytest.approx(1.2)
    assert list(res["hours_count"]) == [1, 1]

    # Real data check: solar radiation error tiers rise monotonically in abs_imbalance_mwh
    weather = load_hourly_county_weather()
    solar_err = compute_forecast_error_vs_imbalance(weather, DEFAULT_FILTERS)
    assert list(solar_err["bin_label"]) == ["0–15 W/m²", "15–40 W/m²", "40–80 W/m²", ">80 W/m²"]
    assert solar_err["abs_imbalance_mwh"].is_monotonic_increasing
    assert solar_err.iloc[-1]["abs_imbalance_mwh"] > solar_err.iloc[0]["abs_imbalance_mwh"] * 2.0

    empty_err = compute_forecast_error_vs_imbalance(
        weather,
        FilterState(season="Summer", month_start="2021-09", month_end="2021-12"),
    )
    assert empty_err.empty
    assert list(empty_err.columns) == ["bin_label", "shortage_mwh", "surplus_mwh", "abs_imbalance_mwh", "hours_count"]


def test_compute_county_exposure_ranking_excludes_unknown_scales_linearly_and_handles_empty():
    daily = load_daily_unit_summary()
    expected_counties = load_pipeline_summary()["county_ranking"]["mainland_counties"]

    ranking = compute_county_exposure_ranking(daily, DEFAULT_FILTERS)
    assert list(ranking.columns) == [
        "county",
        "total_exposure_eur",
        "shortage_exposure_eur",
        "surplus_exposure_eur",
        "share_of_mainland_pct",
        "solar_export_ratio_pct",
    ]
    assert len(ranking) == 15
    assert "UNKNOWN" not in set(ranking["county"])
    assert ranking["total_exposure_eur"].is_monotonic_decreasing
    assert ranking.iloc[0]["county"] == "Harjumaa"
    assert ranking.iloc[0]["total_exposure_eur"] == pytest.approx(expected_counties[0]["total_base_exposure_eur"], abs=0.05)
    assert ranking.iloc[0]["shortage_exposure_eur"] == pytest.approx(expected_counties[0]["shortage_exposure_eur"], abs=0.05)
    assert ranking.iloc[0]["surplus_exposure_eur"] == pytest.approx(expected_counties[0]["surplus_exposure_eur"], abs=0.05)
    assert ranking.iloc[0]["share_of_mainland_pct"] == pytest.approx(expected_counties[0]["share_of_mainland_exposure_pct"], abs=0.02)
    assert ranking.iloc[0]["solar_export_ratio_pct"] == pytest.approx(expected_counties[0]["solar_export_ratio_pct"], abs=0.02)
    assert ranking.iloc[1]["county"] == "Tartumaa"
    assert ranking.iloc[1]["total_exposure_eur"] == pytest.approx(expected_counties[1]["total_base_exposure_eur"], abs=0.05)
    assert ranking["share_of_mainland_pct"].sum() == pytest.approx(100.0, abs=0.05)

    # Linear multiplier scaling (0.5x and 2.0x) keeps shares invariant
    half = compute_county_exposure_ranking(daily, replace(DEFAULT_FILTERS, multiplier=0.5))
    double = compute_county_exposure_ranking(daily, replace(DEFAULT_FILTERS, multiplier=2.0))
    assert half.iloc[0]["total_exposure_eur"] == pytest.approx(ranking.iloc[0]["total_exposure_eur"] * 0.5, abs=0.05)
    assert double.iloc[0]["total_exposure_eur"] == pytest.approx(ranking.iloc[0]["total_exposure_eur"] * 2.0, abs=0.05)
    assert double.iloc[0]["shortage_exposure_eur"] == pytest.approx(ranking.iloc[0]["shortage_exposure_eur"] * 2.0, abs=0.05)
    assert double.iloc[0]["share_of_mainland_pct"] == pytest.approx(ranking.iloc[0]["share_of_mainland_pct"], abs=1e-6)

    # Empty combination returns clean empty DataFrame
    empty = compute_county_exposure_ranking(
        daily,
        FilterState(customer_segment="Residential", contract_type="Combined"),
    )
    assert empty.empty
    assert list(empty.columns) == list(ranking.columns)


def test_compute_cost_direction_summary_matches_national_totals_and_scales_linearly():
    daily = load_daily_unit_summary()
    ov = load_pipeline_summary()["overview_kpis"]

    direction = compute_cost_direction_summary(daily, DEFAULT_FILTERS)
    assert direction["is_empty"] is False
    assert direction["total_exposure_eur"] == pytest.approx(ov["total_base_exposure_eur"], abs=0.05)
    assert direction["shortage_exposure_eur"] == pytest.approx(ov["total_shortage_exposure_eur"], abs=0.05)
    assert direction["surplus_exposure_eur"] == pytest.approx(ov["total_surplus_exposure_eur"], abs=0.05)
    assert direction["shortage_share_pct"] == pytest.approx(ov["shortage_exposure_share_pct"], abs=0.02)
    assert direction["surplus_share_pct"] == pytest.approx(ov["surplus_exposure_share_pct"], abs=0.02)

    half = compute_cost_direction_summary(daily, replace(DEFAULT_FILTERS, multiplier=0.5))
    double = compute_cost_direction_summary(daily, replace(DEFAULT_FILTERS, multiplier=2.0))
    assert half["total_exposure_eur"] == pytest.approx(direction["total_exposure_eur"] * 0.5, abs=0.05)
    assert double["shortage_exposure_eur"] == pytest.approx(direction["shortage_exposure_eur"] * 2.0, abs=0.05)
    assert double["shortage_share_pct"] == pytest.approx(direction["shortage_share_pct"], abs=1e-6)

    empty = compute_cost_direction_summary(
        daily,
        FilterState(customer_segment="Residential", contract_type="Combined"),
    )
    assert empty["is_empty"] is True
    assert math.isnan(empty["total_exposure_eur"])
    assert math.isnan(empty["shortage_share_pct"])


def test_compute_contract_risk_comparison_national_county_multiplier_and_empty():
    contract_seg = load_hourly_contract_segment()
    daily = load_daily_unit_summary()
    expected = load_pipeline_summary()["contract_findings"]["by_contract_type"]

    nat = compute_contract_risk_comparison(contract_seg, DEFAULT_FILTERS, daily_df=daily)
    expected_cols = [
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
    assert list(nat.columns) == expected_cols
    assert list(nat["contract_type"]) == ["Spot", "Fixed", "Combined", "General service"]
    assert nat["negative_price_available"].all()

    by_ct = nat.set_index("contract_type")
    for ct, exp_row in expected.items():
        assert by_ct.loc[ct, "total_exposure_eur"] == pytest.approx(exp_row["total_base_exposure_eur"], abs=0.05)
        assert by_ct.loc[ct, "shortage_exposure_eur"] == pytest.approx(exp_row["shortage_exposure_eur"], abs=0.05)
        assert by_ct.loc[ct, "surplus_exposure_eur"] == pytest.approx(exp_row["surplus_exposure_eur"], abs=0.05)
        assert by_ct.loc[ct, "exposure_share_pct"] == pytest.approx(exp_row["exposure_share_pct"], abs=0.02)
        assert by_ct.loc[ct, "aug_2022_crisis_exposure_eur"] == pytest.approx(
            exp_row["aug_2022_crisis_exposure_eur"], abs=0.05
        )
        assert by_ct.loc[ct, "negative_price_hours_exposure_eur"] == pytest.approx(
            exp_row["negative_price_hours_exposure_eur"], abs=0.02
        )
        assert by_ct.loc[ct, "solar_export_ratio_pct"] == pytest.approx(exp_row["solar_export_ratio_pct"], abs=0.02)

    # Linear multiplier scaling (0.5x and 2.0x)
    half = compute_contract_risk_comparison(contract_seg, replace(DEFAULT_FILTERS, multiplier=0.5))
    double = compute_contract_risk_comparison(contract_seg, replace(DEFAULT_FILTERS, multiplier=2.0))
    assert half.iloc[0]["total_exposure_eur"] == pytest.approx(nat.iloc[0]["total_exposure_eur"] * 0.5, abs=0.05)
    assert double.iloc[0]["aug_2022_crisis_exposure_eur"] == pytest.approx(
        nat.iloc[0]["aug_2022_crisis_exposure_eur"] * 2.0, abs=0.05
    )
    assert double.iloc[0]["negative_price_hours_exposure_eur"] == pytest.approx(
        nat.iloc[0]["negative_price_hours_exposure_eur"] * 2.0, abs=0.02
    )
    assert double.iloc[0]["exposure_share_pct"] == pytest.approx(nat.iloc[0]["exposure_share_pct"], abs=1e-6)

    # County-scoped mode uses daily_df for accurate county contract totals and flags hourly negative price unavailable
    harju = compute_contract_risk_comparison(contract_seg, FilterState(county="Harjumaa"), daily_df=daily)
    assert list(harju["contract_type"]) == ["Spot", "Fixed", "Combined", "General service"]
    assert (~harju["negative_price_available"]).all()
    assert harju["negative_price_hours_exposure_eur"].isna().all()
    assert harju.set_index("contract_type").loc["Spot", "total_exposure_eur"] == pytest.approx(4_482_076.74, abs=0.05)

    # Narrow county with only Spot
    laanemaa = compute_contract_risk_comparison(contract_seg, FilterState(county="Läänemaa"), daily_df=daily)
    assert list(laanemaa["contract_type"]) == ["Spot"]

    # Empty combination returns empty DataFrame with expected columns
    empty = compute_contract_risk_comparison(
        contract_seg,
        FilterState(customer_segment="Residential", contract_type="Combined"),
        daily_df=daily,
    )
    assert empty.empty
    assert list(empty.columns) == expected_cols
