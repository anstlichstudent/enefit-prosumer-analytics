"""Tests for core domain metrics at the public src.metrics seam."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from src.metrics import (
    compute_estimated_imbalance_exposure,
    compute_evening_ramp,
    compute_max_hourly_ramp,
    compute_net_load,
    compute_simulated_imbalance,
    compute_solar_export_ratio,
    compute_weather_forecast_error,
    compute_weighted_solar_export_ratio,
)


def test_compute_net_load_handles_surplus_shortage_and_missing():
    consumption = pd.Series([150.0, 40.0, float("nan"), 100.0])
    production = pd.Series([50.0, 120.0, 30.0, float("nan")])

    result = compute_net_load(consumption, production)

    assert result.iloc[0] == pytest.approx(100.0)
    assert result.iloc[1] == pytest.approx(-80.0)
    assert math.isnan(result.iloc[2])
    assert math.isnan(result.iloc[3])
    assert compute_net_load(75.0, 100.0) == pytest.approx(-25.0)
    assert math.isnan(compute_net_load(float("nan"), 10.0))


def test_compute_solar_export_ratio_handles_valid_zero_and_missing_capacity():
    production_kwh = pd.Series([125.0, 0.0, 50.0, 50.0, 50.0, float("nan")])
    capacity_kw = pd.Series([500.0, 200.0, 0.0, -10.0, float("nan"), 200.0])

    result = compute_solar_export_ratio(production_kwh, capacity_kw)

    assert result.iloc[0] == pytest.approx(25.0)
    assert result.iloc[1] == pytest.approx(0.0)
    assert math.isnan(result.iloc[2])
    assert math.isnan(result.iloc[3])
    assert math.isnan(result.iloc[4])
    assert math.isnan(result.iloc[5])
    assert compute_solar_export_ratio(60.0, 200.0) == pytest.approx(30.0)
    assert math.isnan(compute_solar_export_ratio(60.0, 0.0))


def test_compute_weighted_solar_export_ratio_converts_mwh_and_guards_zero_capacity():
    production_mwh = pd.Series([2.4, 0.6, 1.0, float("nan")])
    capacity_kw_hours = pd.Series([2400.0, 2000.0, 0.0, 1000.0])

    result = compute_weighted_solar_export_ratio(production_mwh, capacity_kw_hours)

    assert result.iloc[0] == pytest.approx(100.0)
    assert result.iloc[1] == pytest.approx(30.0)
    assert math.isnan(result.iloc[2])
    assert math.isnan(result.iloc[3])
    assert compute_weighted_solar_export_ratio(0.3, 1000.0) == pytest.approx(30.0)
    assert math.isnan(compute_weighted_solar_export_ratio(0.3, -5.0))


def test_compute_evening_ramp_uses_inclusive_windows_and_preserves_missing():
    hourly_df = pd.DataFrame(
        {
            "datetime": pd.to_datetime(
                [
                    "2022-06-01 09:00:00",
                    "2022-06-01 10:00:00",
                    "2022-06-01 12:00:00",
                    "2022-06-01 15:00:00",
                    "2022-06-01 16:00:00",
                    "2022-06-01 17:00:00",
                    "2022-06-01 20:00:00",
                    "2022-06-01 22:00:00",
                    "2022-06-01 23:00:00",
                    "2022-06-02 12:00:00",
                    "2022-06-02 18:00:00",
                ]
            ),
            "net_load_mwh": [-50.0, -10.0, -25.0, -5.0, 100.0, 20.0, 45.0, 35.0, 90.0, 5.0, float("nan")],
        }
    )

    result = compute_evening_ramp(hourly_df)

    assert list(result.columns) == ["date", "low_daytime_mwh", "high_evening_mwh", "evening_ramp_mwh"]
    assert len(result) == 2
    assert result.iloc[0]["low_daytime_mwh"] == pytest.approx(-25.0)
    assert result.iloc[0]["high_evening_mwh"] == pytest.approx(45.0)
    assert result.iloc[0]["evening_ramp_mwh"] == pytest.approx(70.0)
    assert result.iloc[1]["low_daytime_mwh"] == pytest.approx(5.0)
    assert math.isnan(result.iloc[1]["high_evening_mwh"])
    assert math.isnan(result.iloc[1]["evening_ramp_mwh"])


def test_compute_max_hourly_ramp_does_not_bridge_missing_or_dst_gaps():
    hourly_df = pd.DataFrame(
        {
            "datetime": pd.to_datetime(
                [
                    "2022-03-27 01:00:00",
                    "2022-03-27 02:00:00",
                    "2022-03-27 03:00:00",
                    "2022-03-27 04:00:00",
                    "2022-03-27 05:00:00",
                    "2022-03-27 07:00:00",
                ]
            ),
            "net_load_mwh": [10.0, 15.0, float("nan"), 90.0, 102.0, 200.0],
        }
    )

    assert compute_max_hourly_ramp(hourly_df) == pytest.approx(12.0)

    no_consecutive_df = pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2022-03-27 01:00:00", "2022-03-27 03:00:00"]),
            "net_load_mwh": [10.0, 50.0],
        }
    )
    assert math.isnan(compute_max_hourly_ramp(no_consecutive_df))


def test_compute_simulated_imbalance_matches_exact_24h_per_unit():
    df = pd.DataFrame(
        {
            "prediction_unit_id": [1, 2, 1, 2, 1, 1, 1, 1],
            "datetime": pd.to_datetime(
                [
                    "2022-05-01 12:00:00",
                    "2022-05-01 12:00:00",
                    "2022-05-02 12:00:00",
                    "2022-05-02 12:00:00",
                    "2022-05-03 12:00:00",
                    "2022-05-04 12:00:00",
                    "2022-05-05 12:00:00",
                    "2022-05-07 12:00:00",
                ]
            ),
            "net_load_mwh": [10.0, 100.0, 14.5, 95.0, 8.0, float("nan"), 12.0, 20.0],
        }
    )

    out = compute_simulated_imbalance(df)

    # Row 0 (unit 1, day 1): no t-24h baseline
    assert math.isnan(out.loc[0, "simulated_imbalance_mwh"])
    assert math.isnan(out.loc[0, "shortage_mwh"])
    assert math.isnan(out.loc[0, "surplus_mwh"])
    assert math.isnan(out.loc[0, "abs_imbalance_mwh"])

    # Row 2 (unit 1, day 2): shortage +4.5
    assert out.loc[2, "simulated_imbalance_mwh"] == pytest.approx(4.5)
    assert out.loc[2, "shortage_mwh"] == pytest.approx(4.5)
    assert out.loc[2, "surplus_mwh"] == pytest.approx(0.0)
    assert out.loc[2, "abs_imbalance_mwh"] == pytest.approx(4.5)

    # Row 3 (unit 2, day 2): surplus -5.0
    assert out.loc[3, "simulated_imbalance_mwh"] == pytest.approx(-5.0)
    assert out.loc[3, "shortage_mwh"] == pytest.approx(0.0)
    assert out.loc[3, "surplus_mwh"] == pytest.approx(5.0)
    assert out.loc[3, "abs_imbalance_mwh"] == pytest.approx(5.0)

    # Row 4 (unit 1, day 3): surplus -6.5
    assert out.loc[4, "simulated_imbalance_mwh"] == pytest.approx(-6.5)
    assert out.loc[4, "surplus_mwh"] == pytest.approx(6.5)

    # Rows 5, 6, 7: NaN, day after NaN, and skipped day stay NaN
    for idx in (5, 6, 7):
        assert math.isnan(out.loc[idx, "simulated_imbalance_mwh"])
        assert math.isnan(out.loc[idx, "shortage_mwh"])
        assert math.isnan(out.loc[idx, "surplus_mwh"])
        assert math.isnan(out.loc[idx, "abs_imbalance_mwh"])


def test_compute_estimated_imbalance_exposure_handles_negative_prices_multiplier_and_nan():
    imb = pd.Series([2.5, -3.0, -4.0, float("nan"), 1.5])
    price = pd.Series([4000.0, -10.0, 120.0, 50.0, float("nan")])

    base = compute_estimated_imbalance_exposure(imb, price)
    scaled = compute_estimated_imbalance_exposure(imb, price, multiplier=1.5)

    assert base.iloc[0] == pytest.approx(10000.0)
    assert base.iloc[1] == pytest.approx(30.0)
    assert base.iloc[2] == pytest.approx(480.0)
    assert math.isnan(base.iloc[3])
    assert math.isnan(base.iloc[4])
    assert scaled.iloc[0] == pytest.approx(15000.0)
    assert compute_estimated_imbalance_exposure(-2.0, -10.0, multiplier=2.0) == pytest.approx(40.0)
    assert math.isnan(compute_estimated_imbalance_exposure(2.0, float("nan")))


def test_compute_weather_forecast_error_masks_non_daylight_hours():
    out = compute_weather_forecast_error(
        forecast_cloud_pct=pd.Series([40.0, 80.0, 20.0, 10.0, 30.0]),
        actual_cloud_pct=pd.Series([10.0, 65.0, 50.0, 10.0, 10.0]),
        forecast_solar_wm2=pd.Series([5.0, 100.0, 650.0, float("nan"), 0.0]),
        actual_solar_wm2=pd.Series([0.0, 140.0, 500.0, 5.0, 0.0]),
        hour=pd.Series([5, 6, 13, 20, 21]),
    )

    assert list(out.columns) == [
        "cloudcover_error_pp",
        "abs_cloudcover_error_pp",
        "solar_radiation_error_wm2",
        "abs_solar_radiation_error_wm2",
    ]
    for idx in (0, 4):
        for col in out.columns:
            assert math.isnan(out.loc[idx, col])

    assert out.loc[1, "cloudcover_error_pp"] == pytest.approx(15.0)
    assert out.loc[1, "abs_cloudcover_error_pp"] == pytest.approx(15.0)
    assert out.loc[1, "solar_radiation_error_wm2"] == pytest.approx(-40.0)
    assert out.loc[1, "abs_solar_radiation_error_wm2"] == pytest.approx(40.0)

    assert out.loc[2, "cloudcover_error_pp"] == pytest.approx(-30.0)
    assert out.loc[2, "abs_cloudcover_error_pp"] == pytest.approx(30.0)
    assert out.loc[2, "solar_radiation_error_wm2"] == pytest.approx(150.0)

    assert out.loc[3, "cloudcover_error_pp"] == pytest.approx(0.0)
    assert math.isnan(out.loc[3, "solar_radiation_error_wm2"])
    assert math.isnan(out.loc[3, "abs_solar_radiation_error_wm2"])
