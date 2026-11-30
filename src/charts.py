"""Plotly chart builders for Enefit Prosumer Analytics (DESIGN.md sketchpad light palette)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.domain import EVENING_RAMP_HIGH_HOURS, PALETTE, SEASON_ORDER
from src.formatting import format_decimal, format_eur, format_int, format_mwh, format_pct

CONTRACT_MODE_TOTAL_CRISIS = "Total Eksposur & Krisis Agu 2022"
CONTRACT_MODE_NEGATIVE_PRICE = "Eksposur 28 Negative Price Hour"

_HOUR_TICK_VALS = [0, 3, 6, 9, 12, 15, 18, 21]
_HOUR_TICK_TEXT = [f"{h:02d}:00" for h in _HOUR_TICK_VALS]

_FONT_BODY = "Inter, system-ui, -apple-system, Segoe UI, sans-serif"
_FONT_HEADING = "Poppins, Inter, system-ui, -apple-system, sans-serif"
_INK_PRIMARY = "#000000"
_INK_MUTED = "#525252"
_GRID_HAIRLINE = "#E6E6E6"
_REF_LINE = "#767676"

_COMPARISON_COLORS: dict[str, str] = {
    "Residential": PALETTE["production"],
    "Business": PALETTE["net_load"],
    "Winter": PALETTE["net_load"],
    "Spring": PALETTE["production"],
    "Summer": PALETTE["day_ahead_price"],
    "Autumn": PALETTE["consumption"],
}


def _apply_clean_layout(
    fig: go.Figure,
    title: str,
    yaxis_title: str,
    *,
    xaxis_title: str = "",
    height: int = 335,
    top_margin: int = 76,
) -> go.Figure:
    """Apply consistent Paper White sketchpad layout, Poppins/Inter typography, and high-contrast ink."""
    fig.update_layout(
        template="plotly_white",
        title=dict(
            text=title,
            font=dict(family=_FONT_HEADING, size=13.5, color=_INK_PRIMARY),
            x=0.0,
            xanchor="left",
            y=0.95,
            yanchor="top",
        ),
        height=height,
        margin=dict(l=18, r=36, t=top_margin + 12, b=30),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family=_FONT_BODY, size=11.5, color=_INK_PRIMARY),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor=_INK_PRIMARY,
            bordercolor=_INK_PRIMARY,
            font=dict(family=_FONT_BODY, size=12, color="#FFFFFF"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            traceorder="normal",
            bgcolor="rgba(255,255,255,0.92)",
            font=dict(family=_FONT_BODY, size=11.5, color=_INK_PRIMARY),
        ),
        xaxis=dict(
            title=dict(text=xaxis_title, font=dict(color=_INK_PRIMARY, size=11.5)),
            tickfont=dict(color=_INK_PRIMARY, size=11),
            showgrid=True,
            gridcolor=_GRID_HAIRLINE,
            zeroline=False,
            automargin=True,
        ),
        yaxis=dict(
            title=dict(text=yaxis_title, font=dict(color=_INK_PRIMARY, size=11.5)),
            tickfont=dict(color=_INK_PRIMARY, size=11),
            showgrid=True,
            gridcolor=_GRID_HAIRLINE,
            zeroline=False,
            automargin=True,
        ),
    )
    return fig


def _empty_figure(title: str, message: str = "Tidak ada data untuk kombinasi filter ini.") -> go.Figure:
    """Return an empty Paper White Plotly figure with a readable explanatory message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(family=_FONT_BODY, size=13, color=_INK_MUTED),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _apply_clean_layout(fig, title=title, yaxis_title="", height=325)


def _add_duck_curve_guides(fig: go.Figure) -> None:
    """Add Evening Ramp 17:00-22:00 highlighter shading, y=0 reference line, and 24-hour axis ticks."""
    ramp_lo, ramp_hi = EVENING_RAMP_HIGH_HOURS
    fig.add_vrect(
        x0=ramp_lo,
        x1=ramp_hi,
        fillcolor=PALETTE["evening_ramp_shade"],
        line_width=0,
        annotation_text="<b>Evening Ramp</b><br>17:00–22:00",
        annotation_position="top",
        annotation_font=dict(family=_FONT_BODY, size=10.5, color=_INK_PRIMARY),
    )
    fig.add_hline(y=0, line_dash="dot", line_color=_REF_LINE, line_width=1.3)
    fig.update_xaxes(
        tickmode="array",
        tickvals=_HOUR_TICK_VALS,
        ticktext=_HOUR_TICK_TEXT,
        range=[-0.3, 23.3],
    )


def _reindex_daily_with_gaps(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Reindex daily rows onto a continuous calendar range so non-contiguous seasons don't bridge."""
    if len(daily_df) <= 1:
        return daily_df
    full_dates = pd.date_range(daily_df["date"].min(), daily_df["date"].max(), freq="D")
    return daily_df.set_index("date").reindex(full_dates).rename_axis("date").reset_index()


def build_price_trend_chart(market_df: pd.DataFrame, show_gas: bool = False) -> go.Figure:
    """Build daily Day-Ahead Price trend with 4.000 EUR/MWh peak, Negative Price Hours, and optional gas."""
    title = "Tren Day-Ahead Price Harian<br><sup>Median harian & titik ekstrem</sup>"
    if market_df.empty:
        return _empty_figure(title)

    daily = (
        market_df.groupby("date", as_index=False)
        .agg(
            median_price=("day_ahead_price_eur_mwh", "median"),
            max_price=("day_ahead_price_eur_mwh", "max"),
            min_price=("day_ahead_price_eur_mwh", "min"),
            neg_hours=("is_negative_price", "sum"),
            crisis_peak=("is_crisis_peak", "any"),
            gas_price=("gas_price_mid_eur_mwh", "first"),
        )
        .sort_values("date")
    )
    plot_daily = _reindex_daily_with_gaps(daily)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=plot_daily["date"],
            y=plot_daily["median_price"],
            name="Day-Ahead Price (Median Harian)",
            mode="lines",
            connectgaps=False,
            line=dict(color=PALETTE["day_ahead_price"], width=2.4),
            hovertemplate="Tanggal: %{x|%d %b %Y}<br>Median: %{y:,.2f} EUR/MWh<extra></extra>",
        )
    )

    if show_gas and plot_daily["gas_price"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=plot_daily["date"],
                y=plot_daily["gas_price"],
                name="Harga Gas Acuan (Mid)",
                mode="lines",
                connectgaps=False,
                line=dict(color=PALETTE["gas_price"], width=1.9, dash="dash"),
                hovertemplate="Tanggal: %{x|%d %b %Y}<br>Harga Gas: %{y:,.2f} EUR/MWh<extra></extra>",
            )
        )

    neg_days = daily[daily["neg_hours"] > 0]
    if not neg_days.empty:
        fig.add_trace(
            go.Scatter(
                x=neg_days["date"],
                y=neg_days["min_price"],
                name="Negative Price Hour (Min Harian)",
                mode="markers",
                marker=dict(
                    color=PALETTE["negative_price"],
                    size=8.5,
                    symbol="circle",
                    line=dict(color=_INK_PRIMARY, width=1.0),
                ),
                customdata=neg_days["neg_hours"],
                hovertemplate=(
                    "Tanggal: %{x|%d %b %Y}<br>"
                    "Harga terendah: %{y:,.2f} EUR/MWh<br>"
                    "Durasi: %{customdata} jam negatif<extra></extra>"
                ),
            )
        )

    crisis_days = daily[daily["crisis_peak"] == True]  # noqa: E712
    if not crisis_days.empty:
        fig.add_trace(
            go.Scatter(
                x=crisis_days["date"],
                y=crisis_days["median_price"],
                name="Puncak Krisis 4.000 EUR/MWh",
                mode="markers",
                marker=dict(
                    color=PALETTE["crisis_peak"],
                    size=11.5,
                    symbol="diamond",
                    line=dict(color=_INK_PRIMARY, width=1.5),
                ),
                customdata=crisis_days["max_price"],
                hovertemplate=(
                    "Tanggal: %{x|%d %b %Y}<br>"
                    "Median harian: %{y:,.2f} EUR/MWh<br>"
                    "Puncak jam 17:00: %{customdata:,.0f} EUR/MWh<extra></extra>"
                ),
            )
        )
        peak_row = crisis_days.iloc[0]
        fig.add_annotation(
            x=peak_row["date"],
            y=float(peak_row["median_price"]),
            text="<b>Puncak krisis 17 Agu 2022</b><br>4.000 EUR/MWh (jam 17:00)",
            showarrow=True,
            arrowhead=2,
            arrowcolor=_INK_PRIMARY,
            ax=-52,
            ay=-30,
            bgcolor="#FFFFFF",
            bordercolor=PALETTE["crisis_peak"],
            borderwidth=2,
            borderpad=6,
            font=dict(family=_FONT_BODY, size=11, color=_INK_PRIMARY),
        )

    fig.add_hline(y=0, line_dash="dot", line_color=_REF_LINE, line_width=1.2)
    y_max = float(daily["median_price"].max())
    if show_gas and daily["gas_price"].notna().any():
        y_max = max(y_max, float(daily["gas_price"].max()))
    y_min = float(min(0.0, daily["min_price"].min()))
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="EUR / MWh",
        xaxis_title="Tanggal",
        height=385,
        top_margin=100,
    )
    fig.update_layout(margin=dict(l=18, r=52, t=112, b=30))
    fig.update_yaxes(range=[y_min - 25.0, max(y_max * 1.24, 100.0)])
    return fig


def build_duck_curve_chart(profile_df: pd.DataFrame, title: str = "Profil Duck Curve 24 Jam") -> go.Figure:
    """Build 24-hour Consumption, Production, and Net Load line chart with 17:00-22:00 shading."""
    if profile_df.empty:
        return _empty_figure(title)

    ordered = profile_df.sort_values("hour")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ordered["hour"],
            y=ordered["consumption_mwh"],
            name="Consumption",
            mode="lines+markers",
            line=dict(color=PALETTE["consumption"], width=2.4, dash="dash"),
            marker=dict(size=5.5),
            hovertemplate="Jam %{x:02d}:00<br>Consumption: %{y:,.2f} MWh<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["hour"],
            y=ordered["production_mwh"],
            name="Production",
            mode="lines+markers",
            line=dict(color=PALETTE["production"], width=2.4),
            marker=dict(size=5.5),
            hovertemplate="Jam %{x:02d}:00<br>Production: %{y:,.2f} MWh<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["hour"],
            y=ordered["net_load_mwh"],
            name="Net Load",
            mode="lines+markers",
            line=dict(color=PALETTE["net_load"], width=3.4),
            marker=dict(size=6.5),
            hovertemplate="Jam %{x:02d}:00<br>Net Load: %{y:,.2f} MWh<extra></extra>",
        )
    )

    y_max = float(
        max(
            ordered["consumption_mwh"].max(),
            ordered["production_mwh"].max(),
            ordered["net_load_mwh"].max(),
        )
    )
    y_min = float(
        min(
            0.0,
            ordered["consumption_mwh"].min(),
            ordered["production_mwh"].min(),
            ordered["net_load_mwh"].min(),
        )
    )
    span = max(y_max - y_min, 10.0)
    _add_duck_curve_guides(fig)
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Rata-rata MWh / Hari",
        xaxis_title="Jam (Waktu Estonia)",
        height=335,
        top_margin=78,
    )
    fig.update_yaxes(range=[y_min - span * 0.08, y_max + span * 0.28])
    return fig


def build_duck_comparison_chart(
    comp_df: pd.DataFrame,
    group_label: str = "Customer Segment",
) -> go.Figure:
    """Build multi-line 24-hour Net Load comparison across Customer Segments or Estonian Seasons."""
    title = f"Perbandingan Net Load 24 Jam<br><sup>Per {group_label}</sup>"
    if comp_df.empty:
        return _empty_figure(title)

    fig = go.Figure()
    ordered_groups = list(dict.fromkeys(comp_df["group"].tolist()))
    if set(ordered_groups).issubset(set(SEASON_ORDER)):
        ordered_groups = [s for s in SEASON_ORDER if s in ordered_groups]

    for group_name in ordered_groups:
        sub = comp_df[comp_df["group"] == group_name].sort_values("hour")
        color = _COMPARISON_COLORS.get(group_name, PALETTE["net_load"])
        fig.add_trace(
            go.Scatter(
                x=sub["hour"],
                y=sub["net_load_mwh"],
                name=group_name,
                mode="lines+markers",
                line=dict(color=color, width=2.8),
                marker=dict(size=5.5),
                hovertemplate=f"{group_name} (Jam %{{x:02d}}:00)<br>Net Load: %{{y:,.2f}} MWh<extra></extra>",
            )
        )

    y_max = float(comp_df["net_load_mwh"].max())
    y_min = float(min(0.0, comp_df["net_load_mwh"].min()))
    span = max(y_max - y_min, 10.0)
    _add_duck_curve_guides(fig)
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Rata-rata Net Load (MWh / Hari)",
        xaxis_title="Jam (Waktu Estonia)",
        height=335,
        top_margin=78,
    )
    fig.update_yaxes(range=[y_min - span * 0.08, y_max + span * 0.28])
    return fig


def build_weather_factor_chart(factor_df: pd.DataFrame, factor_label: str) -> go.Figure:
    """Build column chart of capacity-weighted Solar Export Ratio (%) across weather factor bins."""
    title = f"Pengaruh {factor_label}<br><sup>vs Solar Export Ratio · Jam siang 06:00–20:00 · 15 County</sup>"
    if factor_df.empty:
        return _empty_figure(title)

    pct_labels = [format_pct(v) for v in factor_df["solar_export_ratio_pct"]]
    hours_labels = [format_int(v) for v in factor_df["hours_count"]]
    prod_labels = [format_mwh(v) for v in factor_df["avg_production_mwh"]]
    customdata = list(zip(pct_labels, hours_labels, prod_labels))

    fig = go.Figure(
        data=[
            go.Bar(
                x=factor_df["bin_label"],
                y=factor_df["solar_export_ratio_pct"],
                name="Solar Export Ratio",
                marker=dict(
                    color=PALETTE["solar_export_ratio"],
                    line=dict(color=_INK_PRIMARY, width=1.5),
                ),
                text=pct_labels,
                textposition="outside",
                textfont=dict(family=_FONT_BODY, size=11, color=_INK_PRIMARY),
                cliponaxis=False,
                customdata=customdata,
                hovertemplate=(
                    "Kategori: %{x}<br>"
                    "Solar Export Ratio: %{customdata[0]}<br>"
                    "Rata-rata Production: %{customdata[2]}/jam<br>"
                    "Observasi: %{customdata[1]} jam-county<extra></extra>"
                ),
            )
        ]
    )
    max_val = float(factor_df["solar_export_ratio_pct"].max())
    fig.update_yaxes(range=[0.0, max(max_val * 1.24, 1.0)])
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Solar Export Ratio (%)",
        xaxis_title=factor_label,
        height=330,
        top_margin=62,
    )
    fig.update_layout(showlegend=False, hovermode="closest", margin=dict(l=18, r=52, t=68, b=36))
    return fig


def build_forecast_error_imbalance_chart(err_df: pd.DataFrame) -> go.Figure:
    """Build grouped bar chart of mean hourly Shortage vs Surplus across Weather Forecast Error bins."""
    title = "Forecast Error D-1 vs Imbalance<br><sup>Jam siang 06:00–20:00 · Rata-rata per County</sup>"
    if err_df.empty:
        return _empty_figure(title)

    fig = go.Figure()
    hours_labels = [format_int(v) for v in err_df["hours_count"]]
    abs_labels = [format_mwh(v) for v in err_df["abs_imbalance_mwh"]]

    for col, label, color in (
        ("shortage_mwh", "Shortage", PALETTE["shortage"]),
        ("surplus_mwh", "Surplus", PALETTE["surplus"]),
    ):
        val_labels = [format_mwh(v) for v in err_df[col]]
        fig.add_trace(
            go.Bar(
                x=err_df["bin_label"],
                y=err_df[col],
                name=label,
                marker=dict(color=color, line=dict(color=_INK_PRIMARY, width=1.0)),
                text=[format_decimal(v, decimals=2) for v in err_df[col]],
                textposition="outside",
                textfont=dict(family=_FONT_BODY, size=10.5, color=_INK_PRIMARY),
                cliponaxis=False,
                customdata=list(zip(val_labels, abs_labels, hours_labels)),
                hovertemplate=(
                    f"{label}: %{{customdata[0]}}/jam<br>"
                    "|Simulated Imbalance| total: %{customdata[1]}/jam<br>"
                    "Observasi: %{customdata[2]} jam-county<extra></extra>"
                ),
            )
        )

    max_val = float(max(err_df["shortage_mwh"].max(), err_df["surplus_mwh"].max()))
    fig.update_yaxes(range=[0.0, max(max_val * 1.24, 0.1)])
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Rata-rata MWh / Jam per County",
        xaxis_title="Besaran |Weather Forecast Error| D-1",
        height=330,
        top_margin=78,
    )
    fig.update_layout(barmode="group", bargap=0.22, bargroupgap=0.12)
    return fig


def build_county_exposure_chart(county_df: pd.DataFrame, multiplier: float = 1.0) -> go.Figure:
    """Build horizontal stacked bar chart of Estimated Imbalance Exposure by mainland County."""
    title = (
        f"Peringkat Exposure per County ({multiplier:.1f}x)"
        "<br><sup>15 County daratan (UNKNOWN dikecualikan)</sup>"
    )
    if county_df.empty:
        return _empty_figure(title)

    known = county_df[county_df["county"] != "UNKNOWN"].sort_values(
        ["total_exposure_eur", "county"],
        ascending=[False, True],
    )
    if known.empty:
        return _empty_figure(title)

    total_labels = [format_eur(v, compact=True) for v in known["total_exposure_eur"]]
    total_exact_labels = [format_eur(v) for v in known["total_exposure_eur"]]
    shortage_labels = [format_eur(v) for v in known["shortage_exposure_eur"]]
    surplus_labels = [format_eur(v) for v in known["surplus_exposure_eur"]]
    share_labels = [format_pct(v) for v in known["share_of_mainland_pct"]]
    solar_labels = [format_pct(v) for v in known["solar_export_ratio_pct"]]
    customdata = list(zip(total_exact_labels, shortage_labels, surplus_labels, share_labels, solar_labels))

    fig = go.Figure()
    for col, label, color in (
        ("shortage_exposure_eur", "Shortage", PALETTE["shortage"]),
        ("surplus_exposure_eur", "Surplus", PALETTE["surplus"]),
    ):
        fig.add_trace(
            go.Bar(
                y=known["county"],
                x=known[col],
                name=label,
                orientation="h",
                marker=dict(color=color, line=dict(color="#FFFFFF", width=0.8)),
                customdata=customdata,
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Total eksposur: %{customdata[0]} (%{customdata[3]} daratan)<br>"
                    "Shortage: %{customdata[1]}<br>"
                    "Surplus: %{customdata[2]}<br>"
                    "Solar Export Ratio: %{customdata[4]}<extra></extra>"
                ),
            )
        )

    for county_name, total_val, label_txt in zip(known["county"], known["total_exposure_eur"], total_labels):
        fig.add_annotation(
            x=float(total_val),
            y=county_name,
            text=label_txt,
            xanchor="left",
            xshift=6,
            showarrow=False,
            font=dict(family=_FONT_BODY, size=11, color=_INK_PRIMARY),
        )

    max_total = float(known["total_exposure_eur"].max())
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="",
        xaxis_title="Estimated Imbalance Exposure (EUR)",
        height=370,
        top_margin=74,
    )
    fig.update_layout(
        barmode="stack",
        hovermode="closest",
        margin=dict(l=18, r=32, t=74, b=28),
        yaxis=dict(autorange="reversed", showgrid=False, tickfont=dict(size=11, color=_INK_PRIMARY)),
        xaxis=dict(range=[0.0, max(max_total * 1.26, 1.0)], showgrid=True, gridcolor=_GRID_HAIRLINE),
    )
    return fig


def build_contract_risk_chart(
    contract_df: pd.DataFrame,
    metric_mode: str = CONTRACT_MODE_TOTAL_CRISIS,
    multiplier: float = 1.0,
) -> go.Figure:
    """Compare Contract Types either on Total vs Aug 2022 Crisis exposure or 28 Negative Price Hours."""
    if metric_mode not in (CONTRACT_MODE_TOTAL_CRISIS, CONTRACT_MODE_NEGATIVE_PRICE):
        raise ValueError(
            f"Unsupported metric_mode '{metric_mode}'. Expected one of "
            f"{(CONTRACT_MODE_TOTAL_CRISIS, CONTRACT_MODE_NEGATIVE_PRICE)}."
        )

    if metric_mode == CONTRACT_MODE_NEGATIVE_PRICE:
        title = (
            f"28 Negative Price Hour ({multiplier:.1f}x)"
            "<br><sup>Eksposur per Contract Type</sup>"
        )
        if contract_df.empty:
            return _empty_figure(title)
        if (
            "negative_price_available" in contract_df.columns
            and not bool(contract_df["negative_price_available"].any())
        ) or contract_df["negative_price_hours_exposure_eur"].isna().all():
            return _empty_figure(
                title,
                message=(
                    "Rincian 28 Negative Price Hour hanya tersedia pada skala nasional "
                    "(pilih County: Semua (Nasional))."
                ),
            )

        val_labels = [format_eur(v) for v in contract_df["negative_price_hours_exposure_eur"]]
        total_labels = [format_eur(v, compact=True) for v in contract_df["total_exposure_eur"]]
        solar_labels = [format_pct(v) for v in contract_df["solar_export_ratio_pct"]]

        fig = go.Figure(
            data=[
                go.Bar(
                    x=contract_df["contract_type"],
                    y=contract_df["negative_price_hours_exposure_eur"],
                    name="28 Negative Price Hour",
                    marker=dict(
                        color=PALETTE["negative_price"],
                        line=dict(color=_INK_PRIMARY, width=1.2),
                    ),
                    text=val_labels,
                    textposition="outside",
                    textfont=dict(family=_FONT_BODY, size=11, color=_INK_PRIMARY),
                    cliponaxis=False,
                    customdata=list(zip(val_labels, total_labels, solar_labels)),
                    hovertemplate=(
                        "<b>%{x}</b><br>"
                        "Eksposur 28 Negative Price Hour: %{customdata[0]}<br>"
                        "Total eksposur periode aktif: %{customdata[1]}<br>"
                        "Solar Export Ratio: %{customdata[2]}<extra></extra>"
                    ),
                )
            ]
        )
        max_val = float(contract_df["negative_price_hours_exposure_eur"].max())
        fig.update_yaxes(range=[0.0, max(max_val * 1.24, 1.0)])
        _apply_clean_layout(
            fig,
            title=title,
            yaxis_title="Estimated Imbalance Exposure (EUR)",
            xaxis_title="Contract Type",
            height=370,
            top_margin=66,
        )
        fig.update_layout(showlegend=False, hovermode="closest")
        return fig

    title = (
        f"Risiko Contract Type ({multiplier:.1f}x)"
        "<br><sup>Total vs Krisis Agu 2022</sup>"
    )
    if contract_df.empty:
        return _empty_figure(title)

    total_compact = [format_eur(v, compact=True) for v in contract_df["total_exposure_eur"]]
    crisis_compact = [format_eur(v, compact=True) for v in contract_df["aug_2022_crisis_exposure_eur"]]
    total_exact = [format_eur(v) for v in contract_df["total_exposure_eur"]]
    crisis_exact = [format_eur(v) for v in contract_df["aug_2022_crisis_exposure_eur"]]
    share_labels = [format_pct(v) for v in contract_df["exposure_share_pct"]]
    solar_labels = [format_pct(v) for v in contract_df["solar_export_ratio_pct"]]
    customdata = list(zip(total_exact, crisis_exact, share_labels, solar_labels))

    fig = go.Figure()
    for col, label, color, text_vals in (
        ("total_exposure_eur", "Total Eksposur", PALETTE["net_load"], total_compact),
        ("aug_2022_crisis_exposure_eur", "Krisis Agu 2022", PALETTE["crisis_peak"], crisis_compact),
    ):
        fig.add_trace(
            go.Bar(
                x=contract_df["contract_type"],
                y=contract_df[col],
                name=label,
                marker=dict(color=color, line=dict(color=_INK_PRIMARY, width=1.0)),
                text=text_vals,
                textposition="outside",
                textfont=dict(family=_FONT_BODY, size=10.5, color=_INK_PRIMARY),
                cliponaxis=False,
                customdata=customdata,
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "Total eksposur: %{customdata[0]} (porsi %{customdata[2]})<br>"
                    "Krisis Agu 2022: %{customdata[1]}<br>"
                    "Solar Export Ratio: %{customdata[3]}<extra></extra>"
                ),
            )
        )

    max_val = float(
        max(
            contract_df["total_exposure_eur"].max(),
            contract_df["aug_2022_crisis_exposure_eur"].max(),
        )
    )
    fig.update_yaxes(range=[0.0, max(max_val * 1.24, 1.0)])
    _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Estimated Imbalance Exposure (EUR)",
        xaxis_title="Contract Type",
        height=370,
        top_margin=74,
    )
    fig.update_layout(barmode="group", bargap=0.22, bargroupgap=0.12)
    return fig
