"""Enefit Prosumer Analytics — Streamlit Dashboard Core (Overview & Duck Curve)."""

from __future__ import annotations

import streamlit as st

from src.analytics import (
    CONTRACT_ALL,
    COUNTY_ALL,
    DEFAULT_FILTERS,
    SEASON_ALL,
    SEGMENT_ALL,
    FilterState,
    compute_duck_curve_comparison,
    compute_duck_curve_profile,
    compute_duck_curve_summary,
    compute_overview_kpis,
    filter_market_context,
)
from src.charts import (
    build_duck_comparison_chart,
    build_duck_curve_chart,
    build_price_trend_chart,
)
from src.data_loader import (
    load_daily_unit_summary,
    load_hourly_contract_segment,
    load_hourly_county_weather,
    load_hourly_market_context,
    load_monthly_hourly_profile,
    load_pipeline_summary,
)
from src.domain import CONTRACT_TYPE_ORDER, SEASON_ORDER
from src.formatting import (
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
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
    }
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 12px 16px;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.55rem;
        line-height: 1.25;
    }
    div[data-testid="stMetricDelta"] {
        font-size: 0.82rem;
    }
    div[data-testid="stMetricDelta"] > div {
        white-space: normal;
    }
    .insight-box {
        background-color: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-left: 4px solid #2563EB;
        border-radius: 8px;
        padding: 14px 18px;
        color: #0F172A;
        margin-top: 0.75rem;
        margin-bottom: 0.75rem;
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
        line-height: 1.55;
        font-size: 0.92rem;
    }
    .filter-pill {
        background-color: #F1F5F9;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 0.85rem;
        color: #334155;
        margin-bottom: 0.75rem;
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
            "(bukan tarif penalti resmi TSO/Enefit)."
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


def _render_overview_tab(
    kpis: dict,
    filt_market,
    filters: FilterState,
    summary: dict,
) -> None:
    """Render Tab 1 (Ringkasan) with 4 KPI cards, price trend chart, recruiter summary, and caveats."""
    dq = summary["data_quality"]
    ov = summary["overview_kpis"]

    if kpis["is_empty"]:
        st.warning(
            "Tidak ada catatan Prosumer yang cocok dengan kombinasi filter saat ini "
            "(misalnya Residential tidak memiliki Contract Type Combined, atau musim yang dipilih tidak ada pada rentang bulan tersebut). "
            "Silakan ubah filter atau klik **Reset Filter** di sidebar."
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
                delta=f"{format_eur(kpis['estimated_exposure_eur'])} ({filters.multiplier:.1f}x)",
                delta_color="off",
            )
        with col4:
            st.metric(
                label="Median Day-Ahead Price",
                value=format_price(kpis["median_day_ahead_price_eur_mwh"]),
                delta=f"{format_int(kpis['negative_price_hours_count'])} Negative Price Hour",
                delta_color="off",
            )

    show_gas = st.checkbox("Tampilkan konteks harga gas 2022", value=False)
    st.plotly_chart(
        build_price_trend_chart(filt_market, show_gas=show_gas),
        use_container_width=True,
    )

    st.markdown(
        f"""
        <div class="insight-box">
          <strong>Ringkasan 30 Detik untuk Recruiter</strong><br/>
          • <strong>Dinamika Duck Curve &amp; Evening Ramp:</strong> Ekspor panel surya (<strong>Production</strong>) pada siang hari
          menekan <strong>Net Load</strong> nasional ke titik terendah pukul <code>12:00</code> sebelum melonjak tajam menuju puncak malam pukul
          <code>20:00</code>, menciptakan rata-rata <strong>Evening Ramp</strong> <code>{format_mwh(ov['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</code>
          (tercuram di <em>Spring</em> <code>48,14 MWh/hari</code> dan <em>Summer</em> <code>42,37 MWh/hari</code> vs <em>Winter</em> <code>2,16 MWh/hari</code>).<br/>
          • <strong>Guncangan Day-Ahead Price &amp; Negative Price Hour:</strong> Harga pasar melonjak ekstrem saat krisis gas Agustus 2022 hingga
          <code>4.000 EUR/MWh</code> (17 Agu 2022 pukul 17:00), lalu bergeser ke <code>{dq['negative_price_hours_count']}</code>
          <strong>Negative Price Hour</strong> (<code>{dq['may_2023_negative_price_hours_count']}</code> jam pada Mei 2023,
          <code>2</code> jam April 2023, dan <code>2</code> jam Desember 2022; terendah <code>-10,06 EUR/MWh</code>).<br/>
          • <strong>Simulasi Risiko Imbalance &amp; Cuaca:</strong> Total <strong>Estimated Imbalance Exposure</strong> dasar nasional mencapai
          <code>{format_eur(ov['total_base_exposure_eur'], compact=True)}</code> (<code>{format_eur(ov['total_base_exposure_eur'])}</code>;
          <strong>Shortage</strong> <code>54,75%</code> vs <strong>Surplus</strong> <code>45,25%</code>), didominasi segmen <em>Business</em>
          (<code>77,31%</code>), <strong>Contract Type</strong> <em>Spot</em> (<code>75,65%</code>), serta <strong>County</strong> <em>Harjumaa</em> &amp; <em>Tartumaa</em>
          (<code>46,81%</code> total nasional). Pada jam siang (<code>06:00–20:00</code>), <strong>Solar Export Ratio</strong> berkorelasi erat dengan
          radiasi surya (<code>r = 0,89</code>), sementara <strong>Weather Forecast Error</strong> D-1 turut menggerakkan lonjakan <strong>Simulated Imbalance</strong>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="caveat-box">
          <strong>Catatan Transparansi Data</strong><br/>
          • <strong>Cakupan jendela bersih:</strong> <code>{dq['clean_days_count']}</code> hari bersih (<code>1 Sep 2021 – 29 Mei 2023</code>,
          <code>{format_int(dq['clean_hours_count'])}</code> jam agregat) agar seluruh tabel memiliki batas tanggal seragam.<br/>
          • <strong>Penanganan jam DST tanpa imputasi:</strong> <code>{dq['missing_target_rows']}</code> nilai target kosong
          (<code>{dq['missing_target_unit_hours']}</code> pasangan unit-jam pada jam <code>03:00</code> transisi DST) serta <code>{dq['missing_price_hours_count']}</code> jam
          harga pasar yang kosong saat transisi DST musim semi dibiarkan <code>NaN</code> tanpa pengisian buatan.<br/>
          • <strong>County UNKNOWN:</strong> <strong>County</strong> berkode <code>UNKNOWN</code> (<code>1,35%</code> dari total eksposur nasional) tetap
          diikutsertakan pada total nasional agar neraca energi konsisten, namun dikecualikan dari analisis cuaca dan peringkat wilayah pada Tab 3 &amp; Tab 4.<br/>
          • <strong>Sifat simulasi biaya:</strong> <strong>Simulated Imbalance</strong> dihitung terhadap baseline <code>t − 24 jam</code> per <code>prediction_unit_id</code>,
          dan <strong>Estimated Imbalance Exposure</strong> memakai rumus simulasi <code>|Simulated Imbalance| × |Day-Ahead Price| × pengali</code>.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_duck_curve_tab(
    monthly_df,
    kpis: dict,
    filters: FilterState,
) -> None:
    """Render Tab 2 (Duck Curve) with ramp metrics, 24h profile chart, segment/season comparison, and insight."""
    profile_df = compute_duck_curve_profile(monthly_df, filters)
    if profile_df.empty or kpis["is_empty"]:
        st.warning(
            "Tidak ada profil 24 jam yang tersedia untuk kombinasi filter saat ini. "
            "Silakan ubah filter atau klik **Reset Filter** di sidebar."
        )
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
    )
    compare_by = "customer_segment" if compare_option.startswith("Customer Segment") else "season"
    group_label = "Customer Segment" if compare_by == "customer_segment" else "Musim Estonia"
    comp_df = compute_duck_curve_comparison(monthly_df, filters, compare_by=compare_by)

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
        st.caption("Catatan: Contract Type Combined hanya digunakan oleh segmen Business sehingga kurva Residential tidak muncul.")

    st.markdown(
        """
        <div class="insight-box">
          <strong>Apa artinya?</strong><br/>
          • <strong>Perut Duck Curve di siang hari:</strong> Saat radiasi matahari memuncak sekitar pukul <code>12:00</code>, lonjakan
          <strong>Production</strong> dari panel surya mendorong <strong>Net Load</strong> turun ke titik terendah—bahkan menjadi negatif
          (ekspor bersih ke jaringan) pada kelompok <em>Residential</em> dengan <strong>Solar Export Ratio</strong> rata-rata <code>7,73%</code>.<br/>
          • <strong>Tanjakan tajam Evening Ramp (17:00–22:00):</strong> Menjelang senja, <strong>Production</strong> surya merosot cepat tepat ketika
          <strong>Consumption</strong> rumah tangga meningkat, memaksa jaringan menanggung tanjakan beban hingga puncaknya sekitar pukul <code>20:00</code>.<br/>
          • <strong>Perbedaan Residential vs Business &amp; Musim:</strong> Segmen <em>Business</em> menyerap sebagian besar listriknya sendiri di jam kerja
          (<strong>Solar Export Ratio</strong> <code>4,94%</code>, <strong>Net Load</strong> tetap positif sepanjang hari), sementara pada skala musiman,
          <em>Spring</em> (<code>48,14 MWh/hari</code>) dan <em>Summer</em> (<code>42,37 MWh/hari</code>) menghasilkan <strong>Evening Ramp</strong>
          jauh lebih curam dibandingkan <em>Winter</em> (<code>2,16 MWh/hari</code>) ketika produksi surya sangat minim.
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Load cached datasets, render sidebar filters, and display the 4 dashboard tabs."""
    daily_df = load_daily_unit_summary()
    monthly_df = load_monthly_hourly_profile()
    weather_df = load_hourly_county_weather()
    market_df = load_hourly_market_context()
    contract_seg_df = load_hourly_contract_segment()
    summary = load_pipeline_summary()

    year_months = sorted(market_df["year_month"].unique().tolist())
    mainland_counties = sorted(weather_df["county"].unique().tolist())

    filters = _render_sidebar(year_months, mainland_counties)
    filt_market = filter_market_context(market_df, filters)
    kpis = compute_overview_kpis(
        daily_df,
        market_df,
        contract_seg_df,
        weather_df,
        monthly_df,
        filters,
    )

    st.title("Enefit Prosumer Analytics")
    st.caption(
        "Analisis perilaku Prosumer panel surya Estonia, dinamika Duck Curve, pengaruh cuaca, "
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
        _render_overview_tab(kpis, filt_market, filters, summary)

    with tab2:
        _render_duck_curve_tab(monthly_df, kpis, filters)

    with tab3:
        st.info(
            "Tab **3. Cuaca** (analisis pengaruh radiasi surya, tutupan awan, suhu, salju/hujan terhadap "
            "**Solar Export Ratio** serta dampak **Weather Forecast Error** D-1 jam siang `06:00–20:00` di 15 **County** daratan) "
            "akan diselesaikan pada Ticket 03."
        )

    with tab4:
        st.info(
            "Tab **4. Biaya & Kontrak** (peringkat **Estimated Imbalance Exposure** per **County** terpecah **Shortage** vs **Surplus**, "
            "serta perbandingan risiko 4 **Contract Type** saat krisis 2022 & 28 **Negative Price Hour**) "
            "akan diselesaikan pada Ticket 03."
        )


if __name__ == "__main__":
    main()
