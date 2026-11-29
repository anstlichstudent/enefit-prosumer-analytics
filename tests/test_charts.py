"""Tests for Plotly chart builders in src.charts."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.analytics import DEFAULT_FILTERS, compute_duck_curve_comparison, compute_duck_curve_profile
from src.charts import build_duck_comparison_chart, build_duck_curve_chart, build_price_trend_chart
from src.data_loader import load_hourly_market_context, load_monthly_hourly_profile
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
