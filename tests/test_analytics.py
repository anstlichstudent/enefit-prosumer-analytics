"""Vertical-slice tests at the public src.analytics seam."""

from __future__ import annotations

from dataclasses import replace
import math

import pandas as pd
import pytest

from src.analytics import (
    DEFAULT_FILTERS,
    FilterState,
    compute_duck_curve_comparison,
    compute_duck_curve_profile,
    compute_duck_curve_summary,
    compute_overview_kpis,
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
