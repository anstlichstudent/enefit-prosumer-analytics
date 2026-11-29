"""Plotly chart builders for Enefit Prosumer Analytics (Light mode + domain PALETTE)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.domain import EVENING_RAMP_HIGH_HOURS, PALETTE, SEASON_ORDER

_HOUR_TICK_VALS = [0, 3, 6, 9, 12, 15, 18, 21]
_HOUR_TICK_TEXT = [f"{h:02d}:00" for h in _HOUR_TICK_VALS]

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
    height: int = 380,
) -> go.Figure:
    """Apply consistent Light-mode layout, crisp typography, and horizontal top legend."""
    fig.update_layout(
        template="plotly_white",
        title=dict(text=title, font=dict(size=15, color="#0F172A"), x=0.0, xanchor="left"),
        height=height,
        margin=dict(l=16, r=16, t=78, b=24),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#FFFFFF",
        font=dict(family="sans-serif", size=12, color="#0F172A"),
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.05,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(255,255,255,0.85)",
        ),
        xaxis=dict(title=xaxis_title, showgrid=True, gridcolor="#F1F5F9", zeroline=False),
        yaxis=dict(title=yaxis_title, showgrid=True, gridcolor="#E2E8F0", zeroline=False),
    )
    return fig


def _empty_figure(title: str, message: str = "Tidak ada data untuk kombinasi filter ini.") -> go.Figure:
    """Return an empty Light-mode Plotly figure with an explanatory message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=13, color="#64748B"),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _apply_clean_layout(fig, title=title, yaxis_title="", height=320)


def _add_duck_curve_guides(fig: go.Figure) -> None:
    """Add Evening Ramp 17:00-22:00 shading, y=0 reference line, and 24-hour axis ticks."""
    ramp_lo, ramp_hi = EVENING_RAMP_HIGH_HOURS
    fig.add_vrect(
        x0=ramp_lo,
        x1=ramp_hi,
        fillcolor=PALETTE["evening_ramp_shade"],
        line_width=0,
        annotation_text="Evening Ramp<br>17:00–22:00",
        annotation_position="top",
        annotation_font=dict(size=10, color="#92400E"),
    )
    fig.add_hline(y=0, line_dash="dot", line_color="#94A3B8", line_width=1.2)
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
    title = "Tren Day-Ahead Price Harian (Median & Titik Ekstrem)"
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
            line=dict(color=PALETTE["day_ahead_price"], width=2.2),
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
                line=dict(color=PALETTE["gas_price"], width=1.8, dash="dash"),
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
                marker=dict(color=PALETTE["negative_price"], size=8, symbol="circle"),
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
                    size=11,
                    symbol="diamond",
                    line=dict(color="#FFFFFF", width=1.5),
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
            text="Puncak krisis 17 Agu 2022<br>4.000 EUR/MWh (jam 17:00)",
            showarrow=True,
            arrowhead=2,
            arrowcolor=PALETTE["crisis_peak"],
            ax=-50,
            ay=-28,
            bgcolor="#FEF2F2",
            bordercolor=PALETTE["crisis_peak"],
            borderwidth=1,
            font=dict(size=11, color="#991B1B"),
        )

    fig.add_hline(y=0, line_dash="dot", line_color="#94A3B8", line_width=1.1)
    return _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="EUR / MWh",
        xaxis_title="Tanggal",
        height=390,
    )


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
            line=dict(color=PALETTE["consumption"], width=2.2, dash="dash"),
            marker=dict(size=5),
            hovertemplate="Jam %{x:02d}:00<br>Consumption: %{y:,.2f} MWh<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["hour"],
            y=ordered["production_mwh"],
            name="Production",
            mode="lines+markers",
            line=dict(color=PALETTE["production"], width=2.2),
            marker=dict(size=5),
            hovertemplate="Jam %{x:02d}:00<br>Production: %{y:,.2f} MWh<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["hour"],
            y=ordered["net_load_mwh"],
            name="Net Load",
            mode="lines+markers",
            line=dict(color=PALETTE["net_load"], width=3.2),
            marker=dict(size=6),
            hovertemplate="Jam %{x:02d}:00<br>Net Load: %{y:,.2f} MWh<extra></extra>",
        )
    )

    _add_duck_curve_guides(fig)
    return _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Rata-rata MWh / Hari",
        xaxis_title="Jam (Waktu Estonia)",
        height=390,
    )


def build_duck_comparison_chart(
    comp_df: pd.DataFrame,
    group_label: str = "Customer Segment",
) -> go.Figure:
    """Build multi-line 24-hour Net Load comparison across Customer Segments or Estonian Seasons."""
    title = f"Perbandingan Net Load 24 Jam per {group_label}"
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
                marker=dict(size=5),
                hovertemplate=f"{group_name} (Jam %{{x:02d}}:00)<br>Net Load: %{{y:,.2f}} MWh<extra></extra>",
            )
        )

    _add_duck_curve_guides(fig)
    return _apply_clean_layout(
        fig,
        title=title,
        yaxis_title="Rata-rata Net Load (MWh / Hari)",
        xaxis_title="Jam (Waktu Estonia)",
        height=390,
    )
