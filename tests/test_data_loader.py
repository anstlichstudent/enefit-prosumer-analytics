"""Tests for cached data loaders in src.data_loader."""

from __future__ import annotations

from src.data_loader import (
    PROCESSED_DIR,
    load_daily_unit_summary,
    load_hourly_contract_segment,
    load_hourly_county_weather,
    load_hourly_market_context,
    load_monthly_hourly_profile,
    load_pipeline_summary,
)


def test_loaders_return_processed_tables_and_summary(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert PROCESSED_DIR.name == "processed"

    daily = load_daily_unit_summary()
    monthly = load_monthly_hourly_profile()
    weather = load_hourly_county_weather()
    market = load_hourly_market_context()
    contract_seg = load_hourly_contract_segment()
    summary = load_pipeline_summary()

    assert len(daily) == 41919
    assert len(monthly) == 33384
    assert len(weather) == 228960
    assert len(market) == 15264
    assert len(contract_seg) == 106848
    assert summary["data_quality"]["clean_days_count"] == 636
