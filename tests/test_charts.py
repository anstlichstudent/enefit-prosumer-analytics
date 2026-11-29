"""Tests for Plotly chart builders in src.charts."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.analytics import (
    DEFAULT_FILTERS,
    FilterState,
    compute_contract_risk_comparison,
    compute_county_exposure_ranking,
    compute_duck_curve_comparison,
    compute_duck_curve_profile,
    compute_forecast_error_vs_imbalance,
    compute_weather_factor_profile,
)
from src.charts import (
    CONTRACT_MODE_NEGATIVE_PRICE,
    CONTRACT_MODE_TOTAL_CRISIS,
    build_contract_risk_chart,
    build_county_exposure_chart,
    build_duck_comparison_chart,
    build_duck_curve_chart,
    build_forecast_error_imbalance_chart,
    build_price_trend_chart,
    build_weather_factor_chart,
)
from src.data_loader import (
    load_daily_unit_summary,
    load_hourly_contract_segment,
    load_hourly_county_weather,
    load_hourly_market_context,
    load_monthly_hourly_profile,
)
from src.domain import PALETTE


def test_build_price_trend_chart_traces_markers_and_gas_toggle():
    market = load_hourly_market_context()

    fig_no_gas = build_price_trend_chart(market, show_gas=False)
    assert isinstance(fig_no_gas, go.Figure)
    trace_names = [t.name for t in fig_no_gas.data]
    assert any("Day-Ahead Price" in name for name in trace_names)
    assert any("Negative Price Hour" in name for name in trace_names)
    assert any("Krisis" in name or "4.000" in name for name in trace_names)
    assert not any("Gas" in name for name in trace_names)

    # Check palette colors on traces
    price_trace = next(t for t in fig_no_gas.data if "Day-Ahead Price" in t.name)
    neg_trace = next(t for t in fig_no_gas.data if "Negative Price Hour" in t.name)
    crisis_trace = next(t for t in fig_no_gas.data if "4.000" in t.name)
    assert price_trace.line.color == PALETTE["day_ahead_price"]
    assert neg_trace.marker.color == PALETTE["negative_price"]
    assert crisis_trace.marker.color == PALETTE["crisis_peak"]
    assert len(neg_trace.x) == 7  # 7 distinct days containing the 28 negative hours

    fig_with_gas = build_price_trend_chart(market, show_gas=True)
    gas_trace = next(t for t in fig_with_gas.data if "Gas" in t.name)
    assert gas_trace.line.color == PALETTE["gas_price"]
    assert gas_trace.line.dash == "dash"

    # Empty input returns graceful figure without raising
    empty_fig = build_price_trend_chart(market.iloc[0:0], show_gas=True)
    assert isinstance(empty_fig, go.Figure)


def test_build_duck_curve_and_comparison_charts():
    monthly = load_monthly_hourly_profile()
    profile = compute_duck_curve_profile(monthly, DEFAULT_FILTERS)

    fig = build_duck_curve_chart(profile)
    assert isinstance(fig, go.Figure)
    by_name = {t.name: t for t in fig.data}
    assert by_name["Net Load"].line.color == PALETTE["net_load"]
    assert by_name["Production"].line.color == PALETTE["production"]
    assert by_name["Consumption"].line.color == PALETTE["consumption"]
    assert by_name["Consumption"].line.dash == "dash"
    # Evening ramp vrect (17..22) and y=0 hline should be present in layout shapes
    assert len(fig.layout.shapes) >= 2

    comp_seg = compute_duck_curve_comparison(monthly, DEFAULT_FILTERS, compare_by="customer_segment")
    fig_comp = build_duck_comparison_chart(comp_seg, group_label="Customer Segment")
    assert isinstance(fig_comp, go.Figure)
    assert [t.name for t in fig_comp.data] == ["Residential", "Business"]
    assert len(fig_comp.layout.shapes) >= 2

    empty_fig = build_duck_curve_chart(pd.DataFrame())
    assert isinstance(empty_fig, go.Figure)
    empty_comp_fig = build_duck_comparison_chart(pd.DataFrame())
    assert isinstance(empty_comp_fig, go.Figure)


def test_build_weather_factor_and_forecast_error_charts():
    weather = load_hourly_county_weather()
    factor_df = compute_weather_factor_profile(weather, DEFAULT_FILTERS, "Solar Radiation")
    fig_factor = build_weather_factor_chart(factor_df, "Solar Radiation")
    assert isinstance(fig_factor, go.Figure)
    assert len(fig_factor.data) == 1
    bar_trace = fig_factor.data[0]
    assert isinstance(bar_trace, go.Bar)
    assert bar_trace.marker.color == PALETTE["solar_export_ratio"]
    assert list(bar_trace.x) == list(factor_df["bin_label"])
    assert any("%" in str(txt) for txt in bar_trace.text)

    err_df = compute_forecast_error_vs_imbalance(weather, DEFAULT_FILTERS)
    fig_err = build_forecast_error_imbalance_chart(err_df)
    assert isinstance(fig_err, go.Figure)
    assert fig_err.layout.barmode == "group"
    by_name = {t.name: t for t in fig_err.data}
    assert "Shortage" in by_name
    assert "Surplus" in by_name
    assert by_name["Shortage"].marker.color == PALETTE["shortage"]
    assert by_name["Surplus"].marker.color == PALETTE["surplus"]

    assert isinstance(build_weather_factor_chart(pd.DataFrame(), "Solar Radiation"), go.Figure)
    assert isinstance(build_forecast_error_imbalance_chart(pd.DataFrame()), go.Figure)


def test_build_county_exposure_and_contract_risk_charts():
    daily = load_daily_unit_summary()
    contract_seg = load_hourly_contract_segment()

    county_df = compute_county_exposure_ranking(daily, DEFAULT_FILTERS)
    fig_county = build_county_exposure_chart(county_df, multiplier=1.0)
    assert isinstance(fig_county, go.Figure)
    assert fig_county.layout.barmode == "stack"
    assert fig_county.layout.yaxis.autorange == "reversed"
    by_name = {t.name: t for t in fig_county.data}
    assert by_name["Shortage"].marker.color == PALETTE["shortage"]
    assert by_name["Surplus"].marker.color == PALETTE["surplus"]
    assert by_name["Shortage"].orientation == "h"
    assert len(by_name["Shortage"].y) == 15
    assert "UNKNOWN" not in set(by_name["Shortage"].y)
    assert by_name["Shortage"].y[0] == "Harjumaa"

    contract_df = compute_contract_risk_comparison(contract_seg, DEFAULT_FILTERS, daily_df=daily)
    fig_total = build_contract_risk_chart(contract_df, metric_mode=CONTRACT_MODE_TOTAL_CRISIS, multiplier=1.0)
    assert isinstance(fig_total, go.Figure)
    assert fig_total.layout.barmode == "group"
    total_traces = {t.name: t for t in fig_total.data}
    assert len(total_traces) == 2
    assert any(t.marker.color == PALETTE["net_load"] for t in fig_total.data)
    assert any(t.marker.color == PALETTE["crisis_peak"] for t in fig_total.data)

    fig_neg = build_contract_risk_chart(contract_df, metric_mode=CONTRACT_MODE_NEGATIVE_PRICE, multiplier=1.0)
    assert isinstance(fig_neg, go.Figure)
    assert len(fig_neg.data) == 1
    assert fig_neg.data[0].marker.color == PALETTE["negative_price"]
    assert list(fig_neg.data[0].x) == ["Spot", "Fixed", "Combined", "General service"]

    # County-filtered negative price mode gracefully returns empty-state annotation figure
    county_contract_df = compute_contract_risk_comparison(contract_seg, FilterState(county="Harjumaa"), daily_df=daily)
    fig_neg_county = build_contract_risk_chart(
        county_contract_df, metric_mode=CONTRACT_MODE_NEGATIVE_PRICE, multiplier=1.0
    )
    assert isinstance(fig_neg_county, go.Figure)
    assert len(fig_neg_county.data) == 0

    assert isinstance(build_county_exposure_chart(pd.DataFrame()), go.Figure)
    assert isinstance(build_contract_risk_chart(pd.DataFrame(), CONTRACT_MODE_TOTAL_CRISIS), go.Figure)
