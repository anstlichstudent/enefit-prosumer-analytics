"""Enefit Prosumer Analytics — Complete 4-Tab Streamlit Dashboard."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.analytics import (
    CONTRACT_ALL,
    COUNTY_ALL,
    DEFAULT_FILTERS,
    SEASON_ALL,
    SEGMENT_ALL,
    WEATHER_FACTORS,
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
    filter_market_context,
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
from src.data_loader import DashboardData, load_dashboard_data
from src.domain import CONTRACT_TYPE_ORDER, SEASON_ORDER
from src.formatting import (
    format_decimal,
    format_eur,
    format_int,
    format_month_label,
    format_mwh,
    format_pct,
    format_price,
)

st.set_page_config(
    page_title="Enefit Prosumer Analytics",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stHeader"] {
        height: 2.4rem;
        background: transparent;
    }
    .block-container,
    [data-testid="stMainBlockContainer"] {
        padding-top: 2.25rem !important;
        padding-bottom: 2.0rem !important;
    }
    [data-testid="stMainBlockContainer"] h1 {
        font-size: 1.75rem !important;
        padding-top: 0 !important;
        padding-bottom: 0.1rem !important;
        margin-bottom: 0 !important;
        line-height: 1.2 !important;
    }
    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {
        gap: 0.55rem;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        padding-top: 1.25rem;
    }
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: 0.5rem;
    }
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 9px 12px;
        min-height: 92px;
        height: 100%;
    }
    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] p,
    [data-testid="stMetricLabel"] div {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        line-height: 1.2;
        font-size: 0.78rem;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.18rem;
        line-height: 1.2;
    }
    div[data-testid="stMetricValue"] > div {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
        overflow-wrap: anywhere;
    }
    div[data-testid="stMetricDelta"] {
        font-size: 0.74rem;
    }
    div[data-testid="stMetricDelta"] svg {
        display: none !important;
    }
    div[data-testid="stMetricDelta"] > div,
    div[data-testid="stMetricDelta"] p {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: unset !important;
    }
    .insight-box {
        background-color: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-left: 4px solid #2563EB;
        border-radius: 8px;
        padding: 14px 18px;
        color: #0F172A;
        margin-top: 0.5rem;
        margin-bottom: 0.5rem;
        line-height: 1.55;
    }
    .caveat-box {
        background-color: #F8FAFC;
        border: 1px solid #CBD5E1;
        border-left: 4px solid #D97706;
        border-radius: 8px;
        padding: 14px 18px;
        color: #1E293B;
        margin-top: 0.5rem;
        margin-bottom: 0.5rem;
        line-height: 1.55;
        font-size: 0.92rem;
    }
    .filter-pill {
        background-color: #F1F5F9;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 0.74rem;
        color: #334155;
        margin-bottom: 0.25rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _reset_filters(year_months: list[str]) -> None:
    """Callback to reset all sidebar filters to their initial defaults."""
    st.session_state["filter_season"] = DEFAULT_FILTERS.season
    st.session_state["filter_months"] = (year_months[0], year_months[-1])
    st.session_state["filter_county"] = DEFAULT_FILTERS.county
    st.session_state["filter_segment"] = DEFAULT_FILTERS.customer_segment
    st.session_state["filter_contract"] = DEFAULT_FILTERS.contract_type
    st.session_state["filter_multiplier"] = DEFAULT_FILTERS.multiplier


def _render_sidebar(year_months: list[str], mainland_counties: list[str]) -> FilterState:
    """Render all 7 global filter controls in the left sidebar and return active FilterState."""
    with st.sidebar:
        st.header("Filter Analisis")
        st.caption("Semua kontrol di bawah ini menyaring KPI dan grafik secara konsisten lintas tab.")

        season = st.selectbox(
            "Musim Estonia",
            options=[SEASON_ALL, *SEASON_ORDER],
            index=0,
            key="filter_season",
        )

        month_start, month_end = st.select_slider(
            "Rentang Bulan",
            options=year_months,
            value=(year_months[0], year_months[-1]),
            format_func=format_month_label,
            key="filter_months",
        )

        county = st.selectbox(
            "County",
            options=[COUNTY_ALL, *mainland_counties],
            index=0,
            key="filter_county",
            help="Menampilkan 15 County daratan. Kode UNKNOWN masuk ke total nasional tetapi dikecualikan dari daftar wilayah.",
        )

        customer_segment = st.selectbox(
            "Customer Segment",
            options=[SEGMENT_ALL, "Residential", "Business"],
            index=0,
            key="filter_segment",
        )

        contract_type = st.selectbox(
            "Contract Type",
            options=[CONTRACT_ALL, *CONTRACT_TYPE_ORDER],
            index=0,
            key="filter_contract",
        )

        multiplier = st.slider(
            "Pengali Simulasi Biaya",
            min_value=0.5,
            max_value=2.0,
            value=DEFAULT_FILTERS.multiplier,
            step=0.1,
            format="%.1fx",
            key="filter_multiplier",
        )
        st.caption(
            "Simulasi linear berbasis Day-Ahead Price: |Simulated Imbalance| × |Day-Ahead Price| × pengali "
            "(bukan biaya penalti keseimbangan aktual dari operator jaringan (TSO) maupun Enefit)."
        )

        st.button(
            "Reset Filter",
            on_click=_reset_filters,
            args=(year_months,),
            use_container_width=True,
        )

    return FilterState(
        season=season,
        month_start=month_start,
        month_end=month_end,
        county=county,
        customer_segment=customer_segment,
        contract_type=contract_type,
        multiplier=float(multiplier),
    )


def _render_empty_filter_warning(context_label: str) -> None:
    """Display a consistent friendly empty-state guidance banner."""
    st.warning(
        f"Tidak ada data {context_label} yang cocok dengan kombinasi filter saat ini "
        "(misalnya Residential tidak memiliki Contract Type Combined, beberapa County hanya memiliki Contract Type tertentu, "
        "atau musim yang dipilih tidak ada pada rentang bulan tersebut). "
        "Silakan ubah filter atau klik **Reset Filter** di sidebar."
    )


def _render_overview_tab(
    kpis: dict[str, Any],
    filt_market: pd.DataFrame,
    filters: FilterState,
    summary: dict[str, Any],
) -> None:
    """Render Tab 1 (Ringkasan) with 4 KPI cards, price trend chart, recruiter summary, and caveats."""
    dq = summary["data_quality"]
    ov = summary["overview_kpis"]
    dc = summary["duck_curve_findings"]
    dc_overall = dc["overall"]
    dc_seasons = dc["by_season"]
    dc_segments = dc["by_customer_segment"]
    wf = summary["weather_findings"]
    county_rank = summary["county_ranking"]
    contracts = summary["contract_findings"]["by_contract_type"]
    neg_by_month = ov["negative_price_hours_by_month"]
    top1, top2 = county_rank["mainland_counties"][0], county_rank["mainland_counties"][1]
    daylight_window = wf["daylight_hours_window"].replace("-", "–")

    if kpis["is_empty"]:
        _render_empty_filter_warning("Prosumer")
        if not filt_market.empty:
            st.caption(
                "Catatan: Grafik tren Day-Ahead Price di bawah tetap menampilkan kondisi pasar nasional "
                "pada rentang waktu dan musim terpilih."
            )
    else:
        col1, col2, col3, col4 = st.columns(4)
        ramp_caption = (
            "Estimasi profil rata-rata (County + Segmen/Kontrak aktif)"
            if kpis["ramp_is_profile_approx"]
            else f"Max 1 jam: {format_mwh(kpis['max_hourly_ramp_mwh'], unit='MWh/jam')}"
        )
        with col1:
            st.metric(
                label="Evening Ramp Rata-rata",
                value=format_mwh(kpis["avg_daily_evening_ramp_mwh"], unit="MWh/hari"),
                delta=ramp_caption,
                delta_color="off",
            )
        with col2:
            st.metric(
                label="Solar Export Ratio",
                value=format_pct(kpis["solar_export_ratio_pct"]),
                delta="vs Installed Capacity",
                delta_color="off",
            )
        with col3:
            st.metric(
                label="Estimated Imbalance Exposure",
                value=format_eur(kpis["estimated_exposure_eur"], compact=True),
                delta=f"{format_eur(kpis['estimated_exposure_eur'], decimals=2)} ({filters.multiplier:.1f}x)",
                delta_color="off",
            )
        with col4:
            st.metric(
                label="Median Day-Ahead Price",
                value=format_price(kpis["median_day_ahead_price_eur_mwh"]),
                delta=f"{format_int(kpis['negative_price_hours_count'])} Negative Price Hour",
                delta_color="off",
            )

    show_gas = st.checkbox("Tampilkan konteks harga gas 2022", value=False, key="overview_show_gas")
    st.plotly_chart(
        build_price_trend_chart(filt_market, show_gas=show_gas),
        use_container_width=True,
    )

    st.markdown(
        f"""
        <div class="insight-box">
          <strong>Ringkasan 30 Detik untuk Recruiter</strong><br/>
          • <strong>Dinamika Duck Curve &amp; Evening Ramp:</strong> Ekspor panel surya (<strong>Production</strong>) pada siang hari
          menekan <strong>Net Load</strong> nasional ke titik terendah pukul <code>{dc_overall['trough_net_load_hour']:02d}:00</code>
          sebelum melonjak tajam menuju puncak malam pukul <code>{dc_overall['peak_evening_net_load_hour']:02d}:00</code>,
          menciptakan rata-rata <strong>Evening Ramp</strong> <code>{format_mwh(ov['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>
          (tercuram di <em>Spring</em> <code>{format_mwh(dc_seasons['Spring']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>
          dan <em>Summer</em> <code>{format_mwh(dc_seasons['Summer']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>
          vs <em>Winter</em> <code>{format_mwh(dc_seasons['Winter']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>).<br/>
          • <strong>Guncangan Day-Ahead Price &amp; Negative Price Hour:</strong> Harga pasar melonjak ekstrem saat krisis gas Agustus 2022 hingga
          <code>{format_price(ov['max_day_ahead_price_eur_mwh'], decimals=0)}</code> (17 Agu 2022 pukul 17:00), lalu bergeser ke
          <code>{format_int(dq['negative_price_hours_count'])}</code> <strong>Negative Price Hour</strong>
          (<code>{format_int(dq['may_2023_negative_price_hours_count'])}</code> jam pada Mei 2023,
          <code>{format_int(neg_by_month.get('2023-04', 0))}</code> jam April 2023, dan
          <code>{format_int(neg_by_month.get('2022-12', 0))}</code> jam Desember 2022;
          terendah <code>{format_price(ov['min_day_ahead_price_eur_mwh'])}</code>).<br/>
          • <strong>Simulasi Risiko Imbalance &amp; Cuaca:</strong> Total <strong>Estimated Imbalance Exposure</strong> dasar nasional mencapai
          <code>{format_eur(ov['total_base_exposure_eur'], compact=True)}</code>
          (<code>{format_eur(ov['total_base_exposure_eur'], decimals=2)}</code>;
          <strong>Shortage</strong> <code>{format_pct(ov['shortage_exposure_share_pct'])}</code> vs
          <strong>Surplus</strong> <code>{format_pct(ov['surplus_exposure_share_pct'])}</code>), didominasi segmen <em>Business</em>
          (<code>{format_pct(dc_segments['Business']['exposure_share_pct'])}</code>),
          <strong>Contract Type</strong> <em>Spot</em> (<code>{format_pct(contracts['Spot']['exposure_share_pct'])}</code>),
          serta <strong>County</strong> <em>{top1['county']}</em> &amp; <em>{top2['county']}</em>
          (<code>{format_pct(county_rank['top_2_national_share_pct'])}</code> total nasional).
          Pada jam siang (<code>{daylight_window}</code>), <strong>Solar Export Ratio</strong> berkorelasi erat dengan radiasi surya
          (<code>r = {format_decimal(wf['daylight_correlations_with_solar_export_ratio']['solar_radiation_wm2'], decimals=2)}</code>),
          sementara <strong>Weather Forecast Error</strong> D-1 turut menggerakkan lonjakan <strong>Simulated Imbalance</strong>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="caveat-box">
          <strong>Catatan Transparansi Data</strong><br/>
          • <strong>Cakupan jendela bersih:</strong> <code>{format_int(dq['clean_days_count'])}</code> hari bersih
          (<code>1 Sep 2021 – 29 Mei 2023</code>, <code>{format_int(dq['clean_hours_count'])}</code> jam agregat)
          agar seluruh tabel memiliki batas tanggal seragam.<br/>
          • <strong>Penanganan jam DST tanpa imputasi:</strong> <code>{format_int(dq['missing_target_rows'])}</code> nilai target kosong
          (<code>{format_int(dq['missing_target_unit_hours'])}</code> pasangan unit-jam pada jam <code>03:00</code> transisi DST)
          serta <code>{format_int(dq['missing_price_hours_count'])}</code> jam harga pasar yang kosong saat transisi DST musim semi
          dibiarkan <code>NaN</code> tanpa pengisian buatan.<br/>
          • <strong>County UNKNOWN:</strong> <strong>County</strong> berkode <code>UNKNOWN</code>
          (<code>{format_pct(county_rank['unknown_county']['share_of_national_exposure_pct'])}</code> dari total eksposur nasional)
          tetap diikutsertakan pada total nasional agar neraca energi konsisten, namun dikecualikan dari analisis cuaca dan peringkat wilayah pada Tab 3 &amp; Tab 4.<br/>
          • <strong>Sifat simulasi biaya:</strong> <strong>Simulated Imbalance</strong> dihitung terhadap baseline <code>t − 24 jam</code> per <code>prediction_unit_id</code>,
          dan <strong>Estimated Imbalance Exposure</strong> memakai rumus simulasi <code>|Simulated Imbalance| × |Day-Ahead Price| × pengali</code>.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_duck_curve_tab(
    data: DashboardData,
    kpis: dict[str, Any],
    filters: FilterState,
) -> None:
    """Render Tab 2 (Duck Curve) with ramp metrics, 24h profile chart, segment/season comparison, and insight."""
    profile_df = compute_duck_curve_profile(data.monthly, filters)
    if profile_df.empty or kpis["is_empty"]:
        _render_empty_filter_warning("profil Duck Curve 24 jam")
        return

    dc_summary = compute_duck_curve_summary(
        profile_df,
        exact_evening_ramp=None if kpis["ramp_is_profile_approx"] else kpis["avg_daily_evening_ramp_mwh"],
        exact_max_hourly_ramp=None if kpis["ramp_is_profile_approx"] else kpis["max_hourly_ramp_mwh"],
        ramp_is_profile_approx=kpis["ramp_is_profile_approx"],
    )

    mcol1, mcol2 = st.columns(2)
    with mcol1:
        st.metric(
            label="Evening Ramp (Jendela 17:00–22:00 vs 10:00–15:00)",
            value=format_mwh(dc_summary["evening_ramp_mwh"], unit="MWh/hari"),
        )
    with mcol2:
        st.metric(
            label="Max Hourly Ramp (Kenaikan 1 Jam Tertajam)",
            value=format_mwh(dc_summary["max_hourly_ramp_mwh"], unit="MWh/jam"),
        )

    peak_prod_h = dc_summary["peak_production_hour"]
    trough_net_h = dc_summary["trough_net_load_hour"]
    peak_net_h = dc_summary["peak_evening_net_load_hour"]
    caption_parts = [
        f"Puncak <strong>Production</strong>: pukul <code>{peak_prod_h:02d}:00</code>",
        f"Titik terendah <strong>Net Load</strong>: pukul <code>{trough_net_h:02d}:00</code>",
        f"Puncak sore <strong>Net Load</strong>: pukul <code>{peak_net_h:02d}:00</code>",
    ]
    if dc_summary["ramp_is_profile_approx"]:
        caption_parts.append(
            "Catatan: angka ramp dihitung dari profil rata-rata 24 jam karena filter County dan Segmen/Kontrak aktif bersamaan"
        )
    st.markdown(" · ".join(caption_parts), unsafe_allow_html=True)

    compare_option = st.radio(
        "Bandingkan profil Net Load 24 jam berdasarkan:",
        options=[
            "Customer Segment (Residential vs Business)",
            "Antar Musim Estonia (Winter, Spring, Summer, Autumn)",
        ],
        horizontal=True,
        key="duck_compare_radio",
    )
    compare_by = "customer_segment" if compare_option.startswith("Customer Segment") else "season"
    group_label = "Customer Segment" if compare_by == "customer_segment" else "Musim Estonia"
    comp_df = compute_duck_curve_comparison(data.monthly, filters, compare_by=compare_by)

    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.plotly_chart(
            build_duck_curve_chart(profile_df, title="Profil Duck Curve 24 Jam (Filter Aktif)"),
            use_container_width=True,
        )
    with chart_col2:
        st.plotly_chart(
            build_duck_comparison_chart(comp_df, group_label=group_label),
            use_container_width=True,
        )

    if compare_by == "customer_segment" and filters.contract_type == "Combined":
        st.caption(
            "Catatan: Contract Type Combined hanya digunakan oleh segmen Business sehingga kurva Residential tidak muncul."
        )
    elif compare_by == "customer_segment" and filters.customer_segment != SEGMENT_ALL:
        st.caption(
            "Catatan: Grafik kanan menampilkan kedua Customer Segment (Residential vs Business) agar perbandingan tetap terlihat."
        )
    elif compare_by == "season" and filters.season != SEASON_ALL:
        st.caption(
            "Catatan: Grafik kanan menampilkan seluruh Musim Estonia yang tersedia pada rentang bulan terpilih."
        )

    dc = data.summary["duck_curve_findings"]
    dc_overall = dc["overall"]
    dc_seasons = dc["by_season"]
    dc_segments = dc["by_customer_segment"]
    st.markdown(
        f"""
        <div class="insight-box">
          <strong>Apa artinya?</strong><br/>
          • <strong>Perut Duck Curve di siang hari:</strong> Saat radiasi matahari memuncak sekitar pukul
          <code>{dc_overall['peak_production_hour']:02d}:00</code>, lonjakan <strong>Production</strong> dari panel surya
          mendorong <strong>Net Load</strong> turun ke titik terendah—bahkan menjadi negatif (ekspor bersih ke jaringan)
          pada kelompok <em>Residential</em> dengan <strong>Solar Export Ratio</strong> rata-rata
          <code>{format_pct(dc_segments['Residential']['solar_export_ratio_pct'])}</code>.<br/>
          • <strong>Tanjakan tajam Evening Ramp (17:00–22:00):</strong> Menjelang senja, <strong>Production</strong> surya merosot cepat tepat ketika
          <strong>Consumption</strong> rumah tangga meningkat, memaksa jaringan menanggung tanjakan beban hingga puncaknya sekitar pukul
          <code>{dc_overall['peak_evening_net_load_hour']:02d}:00</code>.<br/>
          • <strong>Perbedaan Residential vs Business &amp; Musim:</strong> Segmen <em>Business</em> menyerap sebagian besar listriknya sendiri di jam kerja
          (<strong>Solar Export Ratio</strong> <code>{format_pct(dc_segments['Business']['solar_export_ratio_pct'])}</code>,
          <strong>Net Load</strong> tetap positif sepanjang hari), sementara pada skala musiman,
          <em>Spring</em> (<code>{format_mwh(dc_seasons['Spring']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>) dan
          <em>Summer</em> (<code>{format_mwh(dc_seasons['Summer']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>)
          menghasilkan <strong>Evening Ramp</strong> jauh lebih curam dibandingkan <em>Winter</em>
          (<code>{format_mwh(dc_seasons['Winter']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>) ketika produksi surya sangat minim.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_weather_tab(
    data: DashboardData,
    kpis: dict[str, Any],
    filters: FilterState,
) -> None:
    """Render Tab 3 (Cuaca) with daylight forecast error KPIs, 4-factor selector, 2 charts, and insight."""
    weather_kpis = compute_weather_kpis(data.weather, filters)
    if kpis["is_empty"] or weather_kpis["is_empty"]:
        _render_empty_filter_warning("cuaca dan Prosumer")
        return

    wcol1, wcol2 = st.columns(2)
    with wcol1:
        st.metric(
            label="MAE Weather Forecast Error Cloud Cover (D-1)",
            value=format_decimal(weather_kpis["mae_cloudcover_error_pp"], decimals=2, unit="pp"),
            delta=f"Bias rata-rata (ramalan − aktual): {format_decimal(weather_kpis['mean_cloudcover_error_pp'], decimals=2, unit='pp')}",
            delta_color="off",
        )
    with wcol2:
        st.metric(
            label="MAE Weather Forecast Error Solar Radiation (D-1)",
            value=format_decimal(weather_kpis["mae_solar_radiation_error_wm2"], decimals=2, unit="W/m²"),
            delta=f"Bias rata-rata (ramalan − aktual): {format_decimal(weather_kpis['mean_solar_radiation_error_wm2'], decimals=2, unit='W/m²')}",
            delta_color="off",
        )

    scope_label = f"County {filters.county}" if filters.county != COUNTY_ALL else "15 County daratan (UNKNOWN dikecualikan)"
    ctrl_col, info_col = st.columns([1.3, 2.7], vertical_alignment="bottom")
    with ctrl_col:
        selected_factor = st.selectbox(
            "Pilih Faktor Cuaca Inti",
            options=list(WEATHER_FACTORS),
            index=0,
            key="weather_factor_select",
        )
    with info_col:
        st.caption(
            f"Jendela jam siang: 06:00–20:00 · Cakupan: {scope_label} · "
            f"{format_int(weather_kpis['daylight_hours_count'])} observasi jam-county."
        )
        if filters.customer_segment != SEGMENT_ALL or filters.contract_type != CONTRACT_ALL:
            st.caption(
                "Catatan filter: Data cuaca historis & ramalan D-1 pada Tab 3 dihitung pada tingkat portofolio County "
                "(tidak terpecah per Customer Segment maupun Contract Type)."
            )

    factor_df = compute_weather_factor_profile(data.weather, filters, selected_factor)
    err_df = compute_forecast_error_vs_imbalance(data.weather, filters)

    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.plotly_chart(
            build_weather_factor_chart(factor_df, selected_factor),
            use_container_width=True,
        )
    with chart_col2:
        st.plotly_chart(
            build_forecast_error_imbalance_chart(err_df),
            use_container_width=True,
        )

    wf = data.summary["weather_findings"]
    wf_corr = wf["daylight_correlations_with_solar_export_ratio"]
    wf_hi = wf["solar_export_ratio_highlights"]
    wf_err = wf["forecast_error_daylight"]
    wf_jump = wf["forecast_error_jump"]
    daylight_window = wf["daylight_hours_window"].replace("-", "–")
    st.markdown(
        f"""
        <div class="insight-box">
          <strong>Apa artinya?</strong><br/>
          • <strong>Penggerak utama Solar Export Ratio di jam siang ({daylight_window}):</strong> Radiasi surya menjadi penentu paling kuat
          (<code>r = {format_decimal(wf_corr['solar_radiation_wm2'], decimals=2)}</code>), mendorong <strong>Solar Export Ratio</strong>
          dari <code>{format_pct(wf_hi['solar_0_10_pct'])}</code> (<code>0–10 W/m²</code>) hingga
          <code>{format_pct(wf_hi['solar_gt_500_pct'])}</code> pada intensitas <code>&gt;500 W/m²</code>.
          Sebaliknya, tutupan awan tebal (<code>80–100%</code>) menekan rasio ekspor ke
          <code>{format_pct(wf_hi['cloud_80_100_pct'])}</code>
          (<code>r = {format_decimal(wf_corr['cloudcover_pct'], decimals=2)}</code>) dan salju menurunkannya ke
          <code>{format_pct(wf_hi['snow_pct'])}</code>, sedangkan suhu hangat (<code>&gt;20 °C</code>,
          <code>{format_pct(wf_hi['temp_gt_20_pct'])}</code>) mencerminkan tingginya sinar matahari pada musim semi dan panas.<br/>
          • <strong>Weather Forecast Error D-1 memicu lonjakan Simulated Imbalance:</strong> Rata-rata deviasi absolut ramalan cuaca D-1
          mencapai <code>{format_decimal(wf_err['mae_cloudcover_error_pp'], decimals=2, unit='pp')}</code> untuk tutupan awan dan
          <code>{format_decimal(wf_err['mae_solar_radiation_error_wm2'], decimals=2, unit='W/m²')}</code> untuk radiasi surya. Saat
          <code>|Weather Forecast Error|</code> radiasi surya melampaui <code>80 W/m²</code>, rata-rata <code>|Simulated Imbalance|</code>
          per <strong>County</strong> melonjak dari <code>{format_mwh(wf_jump['low_err_0_15_abs_mwh'], unit='MWh/jam')}</code>
          (<code>0–15 W/m²</code>) menjadi <code>{format_mwh(wf_jump['high_err_gt_80_abs_mwh'], unit='MWh/jam')}</code>
          (<strong>Shortage</strong> <code>{format_mwh(wf_jump['high_err_shortage_mwh'], unit='MWh/jam')}</code> vs
          <strong>Surplus</strong> <code>{format_mwh(wf_jump['high_err_surplus_mwh'], unit='MWh/jam')}</code>) — lebih dari dua kali lipat.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_cost_contract_tab(
    data: DashboardData,
    kpis: dict[str, Any],
    filters: FilterState,
) -> None:
    """Render Tab 4 (Biaya & Kontrak) with Shortage/Surplus metrics, County ranking, Contract risk, caveat, and insight."""
    direction = compute_cost_direction_summary(data.daily, filters)
    if kpis["is_empty"] or direction["is_empty"]:
        _render_empty_filter_warning("biaya simulasi dan Contract Type")
        return

    county_df = compute_county_exposure_ranking(data.daily, filters)
    contract_df = compute_contract_risk_comparison(data.contract_seg, filters, daily_df=data.daily)

    mcol1, mcol2, mcol3 = st.columns(3)
    with mcol1:
        st.metric(
            label=f"Total Estimated Imbalance Exposure ({filters.multiplier:.1f}x)",
            value=format_eur(direction["total_exposure_eur"], compact=True),
            delta=f"Exact: {format_eur(direction['total_exposure_eur'], decimals=2)}",
            delta_color="off",
        )
    with mcol2:
        st.metric(
            label="Porsi Eksposur Shortage (Pasokan Kurang)",
            value=format_pct(direction["shortage_share_pct"]),
            delta=f"{format_eur(direction['shortage_exposure_eur'], compact=True)} ({format_eur(direction['shortage_exposure_eur'], decimals=2)})",
            delta_color="off",
        )
    with mcol3:
        st.metric(
            label="Porsi Eksposur Surplus (Pasokan Berlebih)",
            value=format_pct(direction["surplus_share_pct"]),
            delta=f"{format_eur(direction['surplus_exposure_eur'], compact=True)} ({format_eur(direction['surplus_exposure_eur'], decimals=2)})",
            delta_color="off",
        )

    contract_mode = st.radio(
        "Pilih sudut pandang risiko Contract Type:",
        options=[CONTRACT_MODE_TOTAL_CRISIS, CONTRACT_MODE_NEGATIVE_PRICE],
        horizontal=True,
        key="contract_chart_mode",
    )

    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.plotly_chart(
            build_county_exposure_chart(county_df, multiplier=filters.multiplier),
            use_container_width=True,
        )
    with chart_col2:
        st.plotly_chart(
            build_contract_risk_chart(contract_df, metric_mode=contract_mode, multiplier=filters.multiplier),
            use_container_width=True,
        )

    if filters.county != COUNTY_ALL:
        st.caption(
            f"Catatan filter County ({filters.county}): Total eksposur, Shortage/Surplus, dan Krisis Agu 2022 per Contract Type "
            "sudah disaring khusus untuk County ini, sedangkan rincian jam-per-jam 28 Negative Price Hour hanya tersedia "
            "pada skala nasional (County: Semua (Nasional))."
        )

    dq = data.summary["data_quality"]
    ov = data.summary["overview_kpis"]
    county_rank = data.summary["county_ranking"]
    contracts = data.summary["contract_findings"]["by_contract_type"]
    top1, top2 = county_rank["mainland_counties"][0], county_rank["mainland_counties"][1]
    spot = contracts["Spot"]
    fixed = contracts["Fixed"]
    combined = contracts["Combined"]
    gen_svc = contracts["General service"]

    st.markdown(
        f"""
        <div class="caveat-box">
          <strong>Catatan Transparansi Simulasi Biaya</strong><br/>
          • Angka pada tab ini merupakan <strong>simulasi berbasis Day-Ahead Price</strong> dengan rumus
          <code>|Simulated Imbalance| × |Day-Ahead Price| × {filters.multiplier:.1f}x</code> (baseline <code>t − 24 jam</code>),
          <strong>bukan</strong> biaya penalti keseimbangan aktual dari operator jaringan (TSO) maupun Enefit.<br/>
          • <strong>County</strong> berkode <code>UNKNOWN</code>
          (<code>{format_pct(county_rank['unknown_county']['share_of_national_exposure_pct'])}</code> eksposur nasional pada segmen <em>Business</em> + <em>Spot</em>)
          tetap masuk dalam total nasional &amp; perbandingan <strong>Contract Type</strong> di atas saat <code>County: Semua (Nasional)</code>,
          tetapi dikecualikan dari grafik peringkat {format_int(dq['mainland_counties_count'])} <strong>County</strong> daratan.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="insight-box">
          <strong>Apa artinya?</strong><br/>
          • <strong>Konsentrasi geografis &amp; dominasi Shortage:</strong> Pada skala dasar <code>1.0x</code>, <strong>Shortage</strong> menyumbang
          <code>{format_pct(ov['shortage_exposure_share_pct'])}</code> (<code>{format_eur(ov['total_shortage_exposure_eur'], compact=True)}</code>) vs
          <strong>Surplus</strong> <code>{format_pct(ov['surplus_exposure_share_pct'])}</code> (<code>{format_eur(ov['total_surplus_exposure_eur'], compact=True)}</code>).
          Dari {format_int(dq['mainland_counties_count'])} <strong>County</strong> daratan,
          <em>{top1['county']}</em> (<code>{format_eur(top1['total_base_exposure_eur'], compact=True)}</code>;
          <code>{format_pct(top1['share_of_national_exposure_pct'])}</code> nasional) dan
          <em>{top2['county']}</em> (<code>{format_eur(top2['total_base_exposure_eur'], compact=True)}</code>;
          <code>{format_pct(top2['share_of_national_exposure_pct'])}</code> nasional) saja sudah menyumbang
          <code>{format_pct(county_rank['top_2_national_share_pct'])}</code> total eksposur nasional.<br/>
          • <strong>Risiko Contract Type Spot saat krisis &amp; Negative Price Hour:</strong> <strong>Contract Type</strong> <em>Spot</em>
          menanggung <code>{format_pct(spot['exposure_share_pct'])}</code> eksposur simulasi
          (<code>{format_eur(spot['total_base_exposure_eur'], compact=True)}</code> total;
          <code>{format_eur(spot['aug_2022_crisis_exposure_eur'], compact=True)}</code> pada krisis Agu 2022;
          <code>{format_eur(spot['negative_price_hours_exposure_eur'], decimals=2)}</code> pada
          <code>{format_int(dq['negative_price_hours_count'])}</code> <strong>Negative Price Hour</strong>), diikuti
          <em>Fixed</em> (<code>{format_pct(fixed['exposure_share_pct'])}</code> / <code>{format_eur(fixed['total_base_exposure_eur'], compact=True)}</code>),
          <em>Combined</em> (<code>{format_pct(combined['exposure_share_pct'])}</code> / <code>{format_eur(combined['total_base_exposure_eur'], compact=True)}</code>), dan
          <em>General service</em> (<code>{format_pct(gen_svc['exposure_share_pct'])}</code> / <code>{format_eur(gen_svc['total_base_exposure_eur'], compact=True)}</code>).
          Portofolio <em>Business</em> ber-<strong>Contract Type</strong> <em>Spot</em> di wilayah urban menjadi pusat prioritas mitigasi risiko ketidakseimbangan.
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Load cached datasets, render sidebar filters, and display the 4 dashboard tabs."""
    data = load_dashboard_data()

    year_months = sorted(data.market["year_month"].unique().tolist())
    mainland_counties = sorted(data.weather["county"].unique().tolist())

    filters = _render_sidebar(year_months, mainland_counties)
    filt_market = filter_market_context(data.market, filters)
    kpis = compute_overview_kpis(
        data.daily,
        data.market,
        data.contract_seg,
        data.weather,
        data.monthly,
        filters,
    )

    st.title("Enefit Prosumer Analytics")
    st.caption(
        "Perilaku Prosumer surya Estonia, dinamika Duck Curve, faktor cuaca, "
        "dan simulasi Estimated Imbalance Exposure (1 Sep 2021 – 29 Mei 2023)."
    )

    st.markdown(
        (
            f'<div class="filter-pill">'
            f'<strong>Filter Aktif:</strong> Musim: <code>{filters.season}</code> · '
            f'Periode: <code>{format_month_label(filters.month_start)} – {format_month_label(filters.month_end)}</code> · '
            f'County: <code>{filters.county}</code> · '
            f'Customer Segment: <code>{filters.customer_segment}</code> · '
            f'Contract Type: <code>{filters.contract_type}</code> · '
            f'Pengali: <code>{filters.multiplier:.1f}x</code>'
            f"</div>"
        ),
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Ringkasan",
            "2. Duck Curve",
            "3. Cuaca",
            "4. Biaya & Kontrak",
        ]
    )

    with tab1:
        _render_overview_tab(kpis, filt_market, filters, data.summary)

    with tab2:
        _render_duck_curve_tab(data, kpis, filters)

    with tab3:
        _render_weather_tab(data, kpis, filters)

    with tab4:
        _render_cost_contract_tab(data, kpis, filters)


if __name__ == "__main__":
    main()
