"""Enefit Prosumer Analytics: 4-Tab Streamlit Dashboard styled with DESIGN.md."""

from __future__ import annotations

import html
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

st.html(
    """
    <style>
    :root {
        --color-highlighter-yellow: #e6e51e;
        --color-annotation-red: #f34646;
        --color-signal-blue: #466cf3;
        --color-peach-wash: #ff8562;
        --color-carbon: #000000;
        --color-paper-white: #ffffff;
        --color-graphite-mist: #f2f2f2;
        --color-hairline-gray: #e6e6e6;
        --color-shadow-gray: #cccccc;
        --color-sunbeam: #fff705;
        --color-ink-muted: #4a4a4a;
        --font-poppins: 'Poppins', system-ui, -apple-system, 'Segoe UI', sans-serif;
        --font-inter: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
        --radius-nav: 30px;
        --radius-card: 30px;
        --radius-frame: 16px;
        --radius-pill: 3000px;
        --shadow-nav: 0px 10px 10px -5px rgba(0, 0, 0, 0.2);
    }

    html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
        font-family: var(--font-inter);
        color: var(--color-carbon);
    }

    /* Dot-grid texture kept per owner R-37 decision (digital sketchpad canvas identity). */
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background-color: var(--color-graphite-mist);
        background-image: radial-gradient(var(--color-hairline-gray) 1.5px, transparent 1.5px);
        background-size: 20px 20px;
        overflow-x: clip;
    }

    [data-testid="stHeader"] {
        background: transparent;
        height: 3.4rem;
    }

    .block-container,
    [data-testid="stMainBlockContainer"] {
        max-width: 1240px;
        padding-top: 2.6rem !important;
        padding-bottom: 3rem !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }

    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {
        gap: 0.9rem;
    }

    /* Base pointer cursor and high-contrast keyboard focus (R-32, R-39). */
    a[href],
    button:not(:disabled),
    summary,
    select:not(:disabled),
    input[type="checkbox"]:not(:disabled),
    input[type="radio"]:not(:disabled),
    label,
    [role="tab"],
    [role="button"]:not([aria-disabled="true"]),
    [role="option"],
    [data-testid="stTabs"] [data-testid="stTab"],
    [data-testid="stSelectbox"] .react-aria-ComboBox [role="group"],
    [data-testid="stSelectbox"] input[role="combobox"],
    [data-testid="stSelectbox"] .react-aria-ComboBox button,
    [data-testid="stRadioOption"],
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapseButton"] button {
        cursor: pointer !important;
    }

    button:disabled,
    [aria-disabled="true"],
    input:disabled,
    select:disabled {
        cursor: not-allowed !important;
    }

    button:focus-visible,
    a:focus-visible,
    [role="tab"]:focus-visible,
    [data-testid="stTabs"] [data-testid="stTab"]:focus-visible,
    [data-testid="stSlider"] [role="group"]:focus-within,
    [data-testid="stCheckbox"] label:has(input:focus-visible) > span + div,
    [data-testid="stRadioOption"]:has(input:focus-visible) > span + div > div:first-child,
    input:focus-visible,
    select:focus-visible,
    [data-testid="stSelectbox"] .react-aria-ComboBox [role="group"]:focus-within,
    [data-testid="stExpandSidebarButton"]:focus-visible,
    [data-testid="stSidebarCollapseButton"] button:focus-visible {
        outline: 3px solid var(--color-signal-blue) !important;
        outline-offset: 2px !important;
    }

    /* Sidebar expand and collapse triggers meet 44px minimum tap target (R-03). */
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapseButton"] button {
        min-width: 44px !important;
        min-height: 44px !important;
        border-radius: var(--radius-pill) !important;
        border: 1.5px solid var(--color-carbon) !important;
        background-color: var(--color-paper-white) !important;
        color: var(--color-carbon) !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        transition: background-color 140ms ease;
    }

    [data-testid="stExpandSidebarButton"]:hover,
    [data-testid="stSidebarCollapseButton"] button:hover {
        background-color: var(--color-highlighter-yellow) !important;
    }

    [data-testid="stExpandSidebarButton"]:active,
    [data-testid="stSidebarCollapseButton"] button:active {
        background-color: var(--color-graphite-mist) !important;
    }

    /* Sidebar shell designed as Paper White control drawer. */
    section[data-testid="stSidebar"] {
        background-color: var(--color-paper-white);
        border-right: 1.5px solid var(--color-hairline-gray);
    }

    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        padding: 1.25rem 1.25rem 2rem;
    }

    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: 0.65rem;
    }

    .sidebar-brand-title {
        font-family: var(--font-poppins) !important;
        font-weight: 700;
        font-size: 1.15rem;
        letter-spacing: -0.03em;
        color: var(--color-carbon);
        margin: 0 0 0.2rem 0;
        line-height: 1.2;
    }

    .sidebar-brand-note {
        font-size: 0.84rem;
        line-height: 1.45;
        color: var(--color-ink-muted);
        margin: 0 0 0.75rem 0;
    }

    .sidebar-group-label {
        font-family: var(--font-poppins) !important;
        font-weight: 700;
        font-size: 0.84rem;
        color: var(--color-carbon);
        margin: 0.55rem 0 0.1rem 0;
        padding-top: 0.55rem;
        border-top: 1px solid var(--color-hairline-gray);
    }

    label[data-testid="stWidgetLabel"],
    label[data-testid="stWidgetLabel"] p {
        color: var(--color-carbon) !important;
        font-weight: 600 !important;
    }

    /* Slider thumb labels and captions use Carbon/Ink Muted for >= 4.5:1 AA contrast (R-25). */
    [data-testid="stSliderThumbValue"],
    [data-testid="stSliderTickBar"],
    [data-testid="stSliderTickBar"] p {
        color: var(--color-carbon) !important;
        font-weight: 600 !important;
    }

    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p {
        color: var(--color-ink-muted) !important;
        opacity: 1 !important;
    }

    /* React Aria Selectbox inputs styled for Paper White 16px frame and 44px touch height. */
    [data-testid="stSelectbox"] .react-aria-ComboBox [role="group"] {
        background-color: var(--color-paper-white) !important;
        border: 1.5px solid var(--color-carbon) !important;
        border-radius: var(--radius-frame) !important;
        min-height: 44px !important;
        color: var(--color-carbon) !important;
        transition: background-color 140ms ease;
    }

    [data-testid="stSelectbox"] .react-aria-ComboBox [role="group"]:hover {
        background-color: var(--color-graphite-mist) !important;
    }

    [data-testid="stSelectbox"] input[role="combobox"],
    [data-testid="stSelectbox"] .react-aria-ComboBox button {
        min-height: 42px !important;
        color: var(--color-carbon) !important;
        background: transparent !important;
    }

    [role="listbox"] [role="option"] {
        color: var(--color-carbon) !important;
        min-height: 40px !important;
    }

    [role="listbox"] [role="option"]:hover,
    [role="listbox"] [role="option"][data-focused="true"] {
        background-color: var(--color-graphite-mist) !important;
    }

    [role="listbox"] [role="option"][aria-selected="true"] {
        background-color: var(--color-highlighter-yellow) !important;
        font-weight: 600 !important;
    }

    /* Yellow-Black Pill Button Pair (DESIGN.md Signature Device #2). */
    .stButton > button,
    [data-testid="stBaseButton-primary"],
    [data-testid="stBaseButton-secondary"] {
        border-radius: var(--radius-pill) !important;
        min-height: 46px !important;
        padding: 0.65rem 1.35rem !important;
        font-family: var(--font-inter) !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        border: 1.5px solid var(--color-carbon) !important;
        transition: background-color 140ms ease, color 140ms ease, transform 140ms ease;
    }

    .stButton > button[kind="primary"],
    button[data-testid="stBaseButton-primary"] {
        background-color: var(--color-highlighter-yellow) !important;
        color: var(--color-carbon) !important;
    }

    .stButton > button[kind="primary"]:hover,
    button[data-testid="stBaseButton-primary"]:hover {
        background-color: var(--color-sunbeam) !important;
        color: var(--color-carbon) !important;
        transform: translateY(-1px);
    }

    .stButton > button[kind="primary"]:active,
    button[data-testid="stBaseButton-primary"]:active {
        transform: translateY(0px);
        background-color: #d6d516 !important;
    }

    .stButton > button[kind="secondary"],
    button[data-testid="stBaseButton-secondary"] {
        background-color: var(--color-carbon) !important;
        color: var(--color-paper-white) !important;
    }

    .stButton > button[kind="secondary"]:hover,
    button[data-testid="stBaseButton-secondary"]:hover {
        background-color: #242424 !important;
        color: var(--color-paper-white) !important;
        transform: translateY(-1px);
    }

    .stButton > button[kind="secondary"]:active,
    button[data-testid="stBaseButton-secondary"]:active {
        transform: translateY(0px);
        background-color: #3a3a3a !important;
    }

    .stButton > button:disabled,
    button[data-testid="stBaseButton-primary"]:disabled,
    button[data-testid="stBaseButton-secondary"]:disabled {
        opacity: 0.55;
        transform: none !important;
    }

    .stButton > button p {
        color: inherit !important;
        font-weight: 600 !important;
    }

    /* Floating Header Bar (sole elevation shadow per DESIGN.md and R-12). */
    .app-header-bar {
        background-color: var(--color-paper-white);
        border: 1.5px solid var(--color-hairline-gray);
        border-radius: var(--radius-nav);
        box-shadow: var(--shadow-nav);
        padding: 22px 26px;
        margin-bottom: 0.35rem;
    }

    .app-header-top {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: baseline;
        gap: 10px 20px;
    }

    [data-testid="stMarkdownContainer"] h1.app-header-title,
    h1.app-header-title {
        font-family: var(--font-poppins) !important;
        font-weight: 700 !important;
        font-size: clamp(1.65rem, 3vw, 2.5rem) !important;
        letter-spacing: -0.045em !important;
        line-height: 1.06 !important;
        color: var(--color-carbon) !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    .app-header-window {
        font-family: var(--font-inter);
        font-weight: 600;
        font-size: 0.85rem;
        color: var(--color-carbon);
        background-color: var(--color-graphite-mist);
        border: 1px solid #b8b8b8;
        border-radius: var(--radius-pill);
        padding: 6px 14px;
        white-space: nowrap;
    }

    .app-header-subtitle {
        font-family: var(--font-inter);
        font-size: clamp(0.92rem, 1.15vw, 1rem);
        line-height: 1.5;
        color: var(--color-ink-muted);
        margin: 0.55rem 0 0.85rem 0;
        max-width: 78ch;
    }

    .filter-chip-row {
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
        align-items: center;
    }

    .filter-chip {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        border-radius: var(--radius-pill);
        padding: 3px 8px;
        font-size: 0.74rem;
        line-height: 1.3;
        white-space: nowrap;
        background-color: var(--color-graphite-mist);
        border: 1px solid #b8b8b8;
        color: var(--color-carbon);
    }

    .filter-chip--active {
        background-color: var(--color-highlighter-yellow);
        border: 1.5px solid var(--color-carbon);
        font-weight: 600;
    }

    .filter-chip-key {
        color: var(--color-ink-muted);
        font-weight: 500;
    }

    .filter-chip--active .filter-chip-key {
        color: var(--color-carbon);
        font-weight: 700;
    }

    /* React Aria Pill Tabs Navigation (Ghost Pill inactive -> Highlighter Yellow active). */
    [data-testid="stTabs"] > div,
    [data-testid="stTabs"] [role="tablist"] {
        border-bottom: none !important;
        box-shadow: none !important;
    }

    [data-testid="stTabs"] [role="tablist"] {
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 10px !important;
        padding: 4px 0 10px 0 !important;
        background: transparent !important;
    }

    [data-testid="stTabs"] .react-aria-SelectionIndicator {
        display: none !important;
    }

    [data-testid="stTabs"] [data-testid="stTab"][role="tab"] {
        border-radius: var(--radius-pill) !important;
        min-height: 44px !important;
        height: auto !important;
        padding: 0.55rem 1.25rem !important;
        background-color: var(--color-paper-white) !important;
        border: 1.5px solid var(--color-carbon) !important;
        color: var(--color-carbon) !important;
        font-family: var(--font-inter) !important;
        font-weight: 500 !important;
        font-size: 0.92rem !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        transition: background-color 140ms ease, transform 140ms ease;
    }

    [data-testid="stTabs"] [data-testid="stTab"][role="tab"]:hover {
        background-color: var(--color-graphite-mist) !important;
        transform: translateY(-1px);
    }

    [data-testid="stTabs"] [data-testid="stTab"][role="tab"]:active {
        background-color: var(--color-hairline-gray) !important;
        transform: translateY(0px);
    }

    [data-testid="stTabs"] [data-testid="stTab"][role="tab"][aria-selected="true"] {
        background-color: var(--color-highlighter-yellow) !important;
        border: 2px solid var(--color-carbon) !important;
        color: var(--color-carbon) !important;
        font-weight: 700 !important;
    }

    [data-testid="stTabs"] [data-testid="stTab"] p {
        font-size: 0.92rem !important;
        color: inherit !important;
        font-weight: inherit !important;
        margin: 0 !important;
    }

    /* Responsive KPI Grid and Flat Paper White Cards (4 -> 2 -> 1 reflow). */
    .kpi-grid {
        display: grid;
        gap: 14px;
        align-items: stretch;
        margin-bottom: 0.25rem;
    }

    .kpi-grid--4 {
        grid-template-columns: repeat(4, minmax(0, 1fr));
    }

    .kpi-grid--3 {
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    .kpi-grid--2 {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .kpi-card {
        background-color: var(--color-paper-white);
        border: 1.5px solid var(--color-hairline-gray);
        border-radius: var(--radius-frame);
        padding: 18px 20px;
        min-height: 118px;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        gap: 6px;
    }

    .kpi-card--focal {
        border: 3px solid var(--color-sunbeam);
        box-shadow: inset 0 0 0 1.5px var(--color-carbon);
        background-color: var(--color-paper-white);
    }

    .kpi-card-label {
        font-family: var(--font-inter);
        font-size: 0.82rem;
        font-weight: 600;
        color: var(--color-ink-muted);
        line-height: 1.3;
    }

    .kpi-card-value {
        font-family: var(--font-poppins) !important;
        font-size: clamp(1.25rem, 1.85vw, 1.68rem);
        font-weight: 700;
        letter-spacing: -0.03em;
        line-height: 1.15;
        color: var(--color-carbon);
        overflow-wrap: anywhere;
    }

    .kpi-card-sub {
        font-family: var(--font-inter);
        font-size: 0.78rem;
        line-height: 1.35;
        color: var(--color-ink-muted);
    }

    /* Chart Frames (Paper White 16px rounded frame). */
    [data-testid="stPlotlyChart"] {
        background-color: var(--color-paper-white);
        border: 1.5px solid var(--color-hairline-gray);
        border-radius: var(--radius-frame);
        padding: 10px 12px 4px;
    }

    /* Inline control bar styling (radios and checkboxes). */
    [data-testid="stRadioGroup"] {
        gap: 12px !important;
        flex-wrap: wrap !important;
    }

    [data-testid="stRadioOption"],
    [data-testid="stCheckbox"] label {
        min-height: 44px !important;
        display: inline-flex !important;
        align-items: center !important;
        color: var(--color-carbon) !important;
    }

    [data-testid="stRadioOption"] p,
    [data-testid="stCheckbox"] label p {
        color: var(--color-carbon) !important;
    }

    /* Ensure checkbox and radio control outlines meet >= 3:1 non-text contrast (R-25). */
    [data-testid="stCheckbox"] label > span + div {
        border: 1.5px solid var(--color-carbon) !important;
        background-color: var(--color-paper-white) !important;
    }

    [data-testid="stCheckbox"] label:has(input:checked) > span + div {
        background-color: var(--color-signal-blue) !important;
        border-color: var(--color-carbon) !important;
    }

    [data-testid="stRadioOption"] > span + div > div:first-child {
        border: 1.5px solid var(--color-carbon) !important;
    }

    [data-testid="stRadioOption"][data-selected="true"] > span + div > div:first-child {
        border-color: var(--color-signal-blue) !important;
    }

    /* Duck Curve Key Timing Strip. */
    .timing-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 10px 22px;
        background-color: var(--color-paper-white);
        border: 1.5px solid var(--color-hairline-gray);
        border-radius: var(--radius-frame);
        padding: 12px 18px;
        font-size: 0.88rem;
        color: var(--color-carbon);
        align-items: center;
    }

    .timing-item {
        display: inline-flex;
        align-items: center;
        gap: 8px;
    }

    [data-testid="stHorizontalBlock"] [data-testid="stElementContainer"]:has(.sketch-card),
    [data-testid="stHorizontalBlock"] [data-testid="stMarkdown"]:has(.sketch-card),
    [data-testid="stHorizontalBlock"] [data-testid="stMarkdown"]:has(.sketch-card) > div,
    [data-testid="stHorizontalBlock"] [data-testid="stMarkdownContainer"]:has(.sketch-card) {
        height: 100%;
    }

    /* Editorial Sketch Cards (30px radius, flat white, no colored left stripes). */
    .sketch-card {
        background-color: var(--color-paper-white);
        border: 1.5px solid var(--color-hairline-gray);
        border-radius: var(--radius-card);
        padding: 24px 28px;
        color: var(--color-carbon);
        line-height: 1.62;
        font-size: 0.94rem;
        height: 100%;
    }

    .sketch-card--warm {
        background-color: var(--color-paper-white);
        border: 2px solid var(--color-peach-wash);
    }

    .sketch-card--error {
        background-color: var(--color-paper-white);
        border: 2px solid var(--color-annotation-red);
    }

    .card-tag {
        display: inline-block;
        border-radius: var(--radius-pill);
        padding: 4px 13px;
        font-family: var(--font-inter);
        font-size: 0.78rem;
        font-weight: 700;
        color: var(--color-carbon);
        border: 1px solid var(--color-carbon);
        margin-bottom: 12px;
    }

    .card-tag--yellow {
        background-color: var(--color-highlighter-yellow);
    }

    .card-tag--peach {
        background-color: var(--color-peach-wash);
    }

    .card-tag--red {
        background-color: var(--color-annotation-red);
    }

    [data-testid="stMarkdownContainer"] .sketch-card h3,
    .sketch-card h3 {
        font-family: var(--font-poppins) !important;
        font-weight: 700;
        font-size: 1.18rem;
        letter-spacing: -0.025em;
        color: var(--color-carbon);
        margin: 0 0 12px 0;
        line-height: 1.25;
    }

    .sketch-list {
        margin: 0;
        padding-left: 1.15rem;
        display: flex;
        flex-direction: column;
        gap: 10px;
    }

    .sketch-list li {
        color: var(--color-carbon);
    }

    .metric-token {
        display: inline-block;
        background-color: var(--color-graphite-mist);
        border: 1px solid #b8b8b8;
        border-radius: 6px;
        padding: 0 6px;
        font-weight: 600;
        color: var(--color-carbon);
    }

    .scope-note {
        font-size: 0.85rem;
        line-height: 1.5;
        color: var(--color-ink-muted);
        margin: 0.25rem 0;
    }

    /* Tablet breakpoint (641px - 1024px). */
    @media (max-width: 1024px) {
        .block-container,
        [data-testid="stMainBlockContainer"] {
            padding-left: 1.25rem !important;
            padding-right: 1.25rem !important;
        }
        .app-header-bar {
            padding: 18px 22px;
            border-radius: 24px;
        }
        /* Stack 2-column Streamlit blocks on tablet so charts and editorial cards keep full width. */
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            gap: 0.9rem !important;
        }
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 0 !important;
        }
        .kpi-grid--4,
        .kpi-grid--3,
        .kpi-grid--2 {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
        .kpi-grid--3 > .kpi-card--focal {
            grid-column: 1 / -1;
        }
        .sketch-card {
            padding: 20px 22px;
            border-radius: 24px;
        }
    }

    /* Mobile breakpoint (<= 640px). */
    @media (max-width: 640px) {
        .block-container,
        [data-testid="stMainBlockContainer"] {
            padding-top: 2.2rem !important;
            padding-left: 0.85rem !important;
            padding-right: 0.85rem !important;
        }
        .app-header-bar {
            padding: 16px 18px;
            border-radius: 20px;
        }
        .app-header-window {
            white-space: normal;
        }
        .kpi-grid--4,
        .kpi-grid--3,
        .kpi-grid--2 {
            grid-template-columns: 1fr;
            gap: 10px;
        }
        .kpi-grid--3 > .kpi-card--focal {
            grid-column: auto;
        }
        .sketch-card {
            padding: 18px 18px;
            border-radius: 20px;
        }
        [data-testid="stTabs"] [data-testid="stTab"][role="tab"] {
            padding: 0.5rem 1rem !important;
            font-size: 0.86rem !important;
        }
        .kpi-card {
            min-height: 102px;
            padding: 14px 16px;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            transition: none !important;
            animation: none !important;
            transform: none !important;
        }
    }
    </style>
    """
)


def _reset_filters(year_months: list[str]) -> None:
    """Callback to reset all sidebar filters to their full national defaults."""
    st.session_state["filter_season"] = DEFAULT_FILTERS.season
    st.session_state["filter_months"] = (year_months[0], year_months[-1])
    st.session_state["filter_county"] = DEFAULT_FILTERS.county
    st.session_state["filter_segment"] = DEFAULT_FILTERS.customer_segment
    st.session_state["filter_contract"] = DEFAULT_FILTERS.contract_type
    st.session_state["filter_multiplier"] = DEFAULT_FILTERS.multiplier


def _focus_aug_2022_crisis(year_months: list[str]) -> None:
    """Callback to focus the dashboard on the August 2022 4.000 EUR/MWh price spike."""
    target = "2022-08" if "2022-08" in year_months else year_months[-1]
    st.session_state["filter_season"] = SEASON_ALL
    st.session_state["filter_months"] = (target, target)
    st.session_state["filter_county"] = COUNTY_ALL
    st.session_state["filter_segment"] = SEGMENT_ALL
    st.session_state["filter_contract"] = CONTRACT_ALL
    st.session_state["filter_multiplier"] = 1.0


def _render_kpi_grid(cards: list[dict[str, Any]], columns: int, aria_label: str) -> None:
    """Render a responsive equal-height CSS grid of Paper White KPI cards."""
    parts = [f'<div class="kpi-grid kpi-grid--{columns}" role="region" aria-label="{html.escape(aria_label)}">']
    for card in cards:
        cls = "kpi-card kpi-card--focal" if card.get("focal") else "kpi-card"
        sub = card.get("subtext", "")
        sub_html = f'<div class="kpi-card-sub">{html.escape(sub)}</div>' if sub else ""
        parts.append(
            f'<div class="{cls}">'
            f'<div class="kpi-card-label">{html.escape(card["label"])}</div>'
            f'<div class="kpi-card-value">{html.escape(card["value"])}</div>'
            f"{sub_html}"
            f"</div>"
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def _render_sidebar(year_months: list[str], mainland_counties: list[str]) -> FilterState:
    """Render grouped filter controls and the Yellow-Black action button pair in the sidebar."""
    with st.sidebar:
        st.markdown(
            """
            <h2 class="sidebar-brand-title">Filter Analisis</h2>
            <p class="sidebar-brand-note">
              Semua filter berlaku sinkron di keempat tab. Ubah parameter di bawah untuk menguji skenario Prosumer.
            </p>
            <div class="sidebar-group-label">Waktu &amp; Musim</div>
            """,
            unsafe_allow_html=True,
        )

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

        st.markdown('<div class="sidebar-group-label">Wilayah &amp; Portofolio</div>', unsafe_allow_html=True)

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

        st.markdown('<div class="sidebar-group-label">Simulasi Biaya</div>', unsafe_allow_html=True)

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
            "Rumus simulasi berbasis Day-Ahead Price: |Simulated Imbalance| × |Day-Ahead Price| × pengali "
            "(bukan biaya penalti keseimbangan aktual dari operator jaringan TSO maupun Enefit)."
        )

        st.button(
            "Reset ke Nasional",
            type="primary",
            on_click=_reset_filters,
            args=(year_months,),
            use_container_width=True,
        )
        st.button(
            "Sorot Krisis Agu 2022",
            type="secondary",
            on_click=_focus_aug_2022_crisis,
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


def _render_empty_filter_warning(context_label: str, year_months: list[str], key_suffix: str) -> None:
    """Display an actionable empty-state card explaining the cause and offering a direct reset."""
    st.markdown(
        f"""
        <div class="sketch-card sketch-card--warm" role="status">
          <span class="card-tag card-tag--peach">Data Kosong pada Filter Ini</span>
          <h3>Tidak ada data {html.escape(context_label)} untuk kombinasi filter aktif</h3>
          <p style="margin:0;">
            Kombinasi pilihan saat ini tidak memiliki observasi (misalnya Residential tidak memakai Contract Type Combined,
            sebagian County tidak memiliki seluruh Contract Type, atau musim terpilih tidak muncul di rentang bulan tersebut).
            Klik tombol di bawah untuk kembali ke cakupan nasional penuh.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.button(
        "Reset ke Nasional",
        type="primary",
        on_click=_reset_filters,
        args=(year_months,),
        key=f"empty_reset_{key_suffix}",
    )


def _render_header_bar(filters: FilterState, year_months: list[str], dq: dict[str, Any]) -> None:
    """Render the floating Paper White header bar with Poppins title and wrapping active filter chips."""
    is_full_months = filters.month_start == year_months[0] and filters.month_end == year_months[-1]
    chips = [
        ("Musim", filters.season, filters.season != SEASON_ALL),
        (
            "Periode",
            f"{format_month_label(filters.month_start)} – {format_month_label(filters.month_end)}",
            not is_full_months,
        ),
        ("County", filters.county, filters.county != COUNTY_ALL),
        ("Segmen", filters.customer_segment, filters.customer_segment != SEGMENT_ALL),
        ("Kontrak", filters.contract_type, filters.contract_type != CONTRACT_ALL),
        ("Pengali", f"{filters.multiplier:.1f}x", abs(filters.multiplier - 1.0) > 1e-6),
    ]
    chips_html = "".join(
        (
            f'<span class="filter-chip{" filter-chip--active" if is_active else ""}">'
            f'<span class="filter-chip-key">{html.escape(k)}:</span> '
            f"{html.escape(v)}"
            f"</span>"
        )
        for k, v, is_active in chips
    )

    st.markdown(
        f"""
        <header class="app-header-bar">
          <div class="app-header-top">
            <h1 class="app-header-title">Enefit Prosumer Analytics</h1>
            <span class="app-header-window">
              {format_int(dq['clean_days_count'])} hari bersih · 1 Sep 2021 – 29 Mei 2023
            </span>
          </div>
          <p class="app-header-subtitle">
            Analisis perilaku Prosumer surya Estonia, pola Duck Curve, dampak Weather Forecast Error D-1,
            dan simulasi Estimated Imbalance Exposure lintas County serta Contract Type.
          </p>
          <div class="filter-chip-row" aria-label="Ringkasan filter aktif">
            {chips_html}
          </div>
        </header>
        """,
        unsafe_allow_html=True,
    )


def _render_overview_tab(
    kpis: dict[str, Any],
    filt_market: pd.DataFrame,
    filters: FilterState,
    summary: dict[str, Any],
    year_months: list[str],
) -> None:
    """Render Tab 1 (Ringkasan) with focal KPI strip, price trend chart, and 2-column editorial summary."""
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
        _render_empty_filter_warning("Prosumer", year_months, "overview")
        if not filt_market.empty:
            st.markdown(
                '<p class="scope-note">Grafik tren Day-Ahead Price di bawah tetap menampilkan kondisi pasar nasional '
                "pada rentang waktu dan musim terpilih.</p>",
                unsafe_allow_html=True,
            )
    else:
        ramp_caption = (
            "Estimasi profil rata-rata (County + Segmen/Kontrak aktif)"
            if kpis["ramp_is_profile_approx"]
            else f"Max 1 jam: {format_mwh(kpis['max_hourly_ramp_mwh'], unit='MWh/jam')}"
        )
        _render_kpi_grid(
            [
                {
                    "label": "Estimated Imbalance Exposure",
                    "value": format_eur(kpis["estimated_exposure_eur"], compact=True),
                    "subtext": f"Eksak: {format_eur(kpis['estimated_exposure_eur'], decimals=2)} ({filters.multiplier:.1f}x)",
                    "focal": True,
                },
                {
                    "label": "Evening Ramp Rata-rata",
                    "value": format_mwh(kpis["avg_daily_evening_ramp_mwh"], unit="MWh/hari"),
                    "subtext": ramp_caption,
                },
                {
                    "label": "Solar Export Ratio",
                    "value": format_pct(kpis["solar_export_ratio_pct"]),
                    "subtext": "Rasio Production terhadap Installed Capacity",
                },
                {
                    "label": "Median Day-Ahead Price",
                    "value": format_price(kpis["median_day_ahead_price_eur_mwh"]),
                    "subtext": f"{format_int(kpis['negative_price_hours_count'])} Negative Price Hour",
                },
            ],
            columns=4,
            aria_label="KPI Utama Ringkasan",
        )

    show_gas = st.checkbox("Tampilkan konteks harga gas 2022", value=False, key="overview_show_gas")
    st.plotly_chart(
        build_price_trend_chart(filt_market, show_gas=show_gas),
        use_container_width=True,
    )

    info_col, caveat_col = st.columns([1.45, 1.0])
    with info_col:
        st.markdown(
            f"""
            <section class="sketch-card">
              <span class="card-tag card-tag--yellow">Ringkasan 30 Detik</span>
              <h3>Temuan utama portofolio Prosumer Estonia</h3>
              <ul class="sketch-list">
                <li>
                  Ekspor surya (Production) pada siang hari menekan Net Load nasional ke titik terendah pukul
                  <span class="metric-token">{dc_overall['trough_net_load_hour']:02d}:00</span> sebelum melonjak menuju
                  puncak malam pukul <span class="metric-token">{dc_overall['peak_evening_net_load_hour']:02d}:00</span>,
                  membentuk Evening Ramp rata-rata
                  <span class="metric-token">{format_mwh(ov['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>
                  (tercuram di Spring <span class="metric-token">{format_mwh(dc_seasons['Spring']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>
                  dan Summer <span class="metric-token">{format_mwh(dc_seasons['Summer']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>
                  dibanding Winter <span class="metric-token">{format_mwh(dc_seasons['Winter']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>).
                </li>
                <li>
                  Day-Ahead Price melonjak saat krisis gas Agustus 2022 hingga
                  <span class="metric-token">{format_price(ov['max_day_ahead_price_eur_mwh'], decimals=0)}</span>
                  (17 Agu 2022 pukul 17:00), lalu berbalik menghasilkan
                  <span class="metric-token">{format_int(dq['negative_price_hours_count'])}</span> Negative Price Hour
                  ({format_int(dq['may_2023_negative_price_hours_count'])} jam pada Mei 2023,
                  {format_int(neg_by_month.get('2023-04', 0))} jam April 2023, dan
                  {format_int(neg_by_month.get('2022-12', 0))} jam Desember 2022; terendah
                  <span class="metric-token">{format_price(ov['min_day_ahead_price_eur_mwh'])}</span>).
                </li>
                <li>
                  Total Estimated Imbalance Exposure dasar nasional mencapai
                  <span class="metric-token">{format_eur(ov['total_base_exposure_eur'], compact=True)}</span>
                  ({format_eur(ov['total_base_exposure_eur'], decimals=2)}; Shortage
                  {format_pct(ov['shortage_exposure_share_pct'])} vs Surplus
                  {format_pct(ov['surplus_exposure_share_pct'])}), terpusat pada segmen Business
                  ({format_pct(dc_segments['Business']['exposure_share_pct'])}), Contract Type Spot
                  ({format_pct(contracts['Spot']['exposure_share_pct'])}), serta County {top1['county']} dan
                  {top2['county']} ({format_pct(county_rank['top_2_national_share_pct'])} nasional).
                  Pada jam siang ({daylight_window}), Solar Export Ratio berkorelasi erat dengan radiasi surya
                  (<span class="metric-token">r = {format_decimal(wf['daylight_correlations_with_solar_export_ratio']['solar_radiation_wm2'], decimals=2)}</span>).
                </li>
              </ul>
            </section>
            """,
            unsafe_allow_html=True,
        )

    with caveat_col:
        st.markdown(
            f"""
            <section class="sketch-card sketch-card--warm">
              <span class="card-tag card-tag--peach">Transparansi Data</span>
              <h3>Cakupan dan batasan perhitungan</h3>
              <ul class="sketch-list">
                <li>
                  Jendela bersih mencakup <span class="metric-token">{format_int(dq['clean_days_count'])} hari</span>
                  (1 Sep 2021 – 29 Mei 2023, {format_int(dq['clean_hours_count'])} jam agregat) agar seluruh tabel
                  memiliki batas tanggal seragam.
                </li>
                <li>
                  Jam transisi DST dibiarkan NaN tanpa imputasi buatan:
                  {format_int(dq['missing_target_rows'])} nilai target kosong
                  ({format_int(dq['missing_target_unit_hours'])} pasangan unit-jam pukul 03:00) dan
                  {format_int(dq['missing_price_hours_count'])} jam harga pasar kosong.
                </li>
                <li>
                  County berkode <span class="metric-token">UNKNOWN</span>
                  ({format_pct(county_rank['unknown_county']['share_of_national_exposure_pct'])} eksposur nasional)
                  tetap dihitung di total nasional, namun dikecualikan dari analisis cuaca dan peringkat wilayah pada Tab 3 dan Tab 4.
                </li>
                <li>
                  Simulated Imbalance diukur terhadap baseline t − 24 jam per unit; Estimated Imbalance Exposure
                  memakai rumus |Simulated Imbalance| × |Day-Ahead Price| × pengali.
                </li>
              </ul>
            </section>
            """,
            unsafe_allow_html=True,
        )


def _render_duck_curve_tab(
    data: DashboardData,
    kpis: dict[str, Any],
    filters: FilterState,
    year_months: list[str],
) -> None:
    """Render Tab 2 (Duck Curve) with ramp metrics, 24h profile chart, segment/season comparison, and insight."""
    profile_df = compute_duck_curve_profile(data.monthly, filters)
    if profile_df.empty or kpis["is_empty"]:
        _render_empty_filter_warning("profil Duck Curve 24 jam", year_months, "duck")
        return

    dc_summary = compute_duck_curve_summary(
        profile_df,
        exact_evening_ramp=None if kpis["ramp_is_profile_approx"] else kpis["avg_daily_evening_ramp_mwh"],
        exact_max_hourly_ramp=None if kpis["ramp_is_profile_approx"] else kpis["max_hourly_ramp_mwh"],
        ramp_is_profile_approx=kpis["ramp_is_profile_approx"],
    )

    _render_kpi_grid(
        [
            {
                "label": "Evening Ramp (Jendela 17:00–22:00 vs 10:00–15:00)",
                "value": format_mwh(dc_summary["evening_ramp_mwh"], unit="MWh/hari"),
                "subtext": "Lonjakan beban bersih saat produksi surya turun menjelang malam",
                "focal": True,
            },
            {
                "label": "Max Hourly Ramp (Kenaikan 1 Jam Tertajam)",
                "value": format_mwh(dc_summary["max_hourly_ramp_mwh"], unit="MWh/jam"),
                "subtext": (
                    "Estimasi dari profil rata-rata 24 jam (County + Segmen/Kontrak aktif)"
                    if dc_summary["ramp_is_profile_approx"]
                    else "Kenaikan maksimum antar jam berurutan pada periode terpilih"
                ),
            },
        ],
        columns=2,
        aria_label="KPI Duck Curve",
    )

    peak_prod_h = dc_summary["peak_production_hour"]
    trough_net_h = dc_summary["trough_net_load_hour"]
    peak_net_h = dc_summary["peak_evening_net_load_hour"]
    st.markdown(
        (
            '<div class="timing-strip">'
            f'<span class="timing-item">Puncak Production: <span class="metric-token">{peak_prod_h:02d}:00</span></span>'
            f'<span class="timing-item">Titik terendah Net Load: <span class="metric-token">{trough_net_h:02d}:00</span></span>'
            f'<span class="timing-item">Puncak sore Net Load: <span class="metric-token">{peak_net_h:02d}:00</span></span>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )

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
            build_duck_curve_chart(profile_df, title="Profil Duck Curve 24 Jam<br><sup>Filter aktif</sup>"),
            use_container_width=True,
        )
    with chart_col2:
        st.plotly_chart(
            build_duck_comparison_chart(comp_df, group_label=group_label),
            use_container_width=True,
        )

    if compare_by == "customer_segment" and filters.contract_type == "Combined":
        st.markdown(
            '<p class="scope-note">Catatan: Contract Type Combined hanya digunakan oleh segmen Business sehingga '
            "kurva Residential tidak muncul.</p>",
            unsafe_allow_html=True,
        )
    elif compare_by == "customer_segment" and filters.customer_segment != SEGMENT_ALL:
        st.markdown(
            '<p class="scope-note">Catatan: Grafik kanan menampilkan kedua Customer Segment (Residential vs Business) '
            "agar perbandingan tetap terlihat.</p>",
            unsafe_allow_html=True,
        )
    elif compare_by == "season" and filters.season != SEASON_ALL:
        st.markdown(
            '<p class="scope-note">Catatan: Grafik kanan menampilkan seluruh Musim Estonia yang tersedia pada '
            "rentang bulan terpilih.</p>",
            unsafe_allow_html=True,
        )

    dc = data.summary["duck_curve_findings"]
    dc_overall = dc["overall"]
    dc_seasons = dc["by_season"]
    dc_segments = dc["by_customer_segment"]
    st.markdown(
        f"""
        <section class="sketch-card">
          <span class="card-tag card-tag--yellow">Interpretasi Duck Curve</span>
          <h3>Mengapa beban jaringan melonjak tajam di jam 17:00–22:00</h3>
          <ul class="sketch-list">
            <li>
              Saat radiasi matahari memuncak sekitar pukul
              <span class="metric-token">{dc_overall['peak_production_hour']:02d}:00</span>, lonjakan Production surya
              menekan Net Load ke titik terendah, bahkan menjadi negatif (ekspor bersih ke jaringan) pada kelompok
              Residential dengan Solar Export Ratio rata-rata
              <span class="metric-token">{format_pct(dc_segments['Residential']['solar_export_ratio_pct'])}</span>.
            </li>
            <li>
              Menjelang senja, Production surya turun cepat bersamaan dengan naiknya Consumption rumah tangga,
              sehingga jaringan menanggung tanjakan beban menuju puncak sekitar pukul
              <span class="metric-token">{dc_overall['peak_evening_net_load_hour']:02d}:00</span>.
            </li>
            <li>
              Segmen Business menyerap sebagian besar produksinya di jam kerja (Solar Export Ratio
              <span class="metric-token">{format_pct(dc_segments['Business']['solar_export_ratio_pct'])}</span>, Net Load
              tetap positif sepanjang hari). Secara musiman, Spring
              (<span class="metric-token">{format_mwh(dc_seasons['Spring']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>)
              dan Summer
              (<span class="metric-token">{format_mwh(dc_seasons['Summer']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>)
              menghasilkan Evening Ramp jauh lebih curam daripada Winter
              (<span class="metric-token">{format_mwh(dc_seasons['Winter']['avg_daily_evening_ramp_mwh'], unit='MWh/hari')}</span>).
            </li>
          </ul>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _render_weather_tab(
    data: DashboardData,
    kpis: dict[str, Any],
    filters: FilterState,
    year_months: list[str],
) -> None:
    """Render Tab 3 (Cuaca) with daylight forecast error KPIs, 4-factor selector, 2 charts, and insight."""
    weather_kpis = compute_weather_kpis(data.weather, filters)
    if kpis["is_empty"] or weather_kpis["is_empty"]:
        _render_empty_filter_warning("cuaca dan Prosumer", year_months, "weather")
        return

    _render_kpi_grid(
        [
            {
                "label": "MAE Weather Forecast Error Cloud Cover (D-1)",
                "value": format_decimal(weather_kpis["mae_cloudcover_error_pp"], decimals=2, unit="pp"),
                "subtext": f"Bias rata-rata (ramalan − aktual): {format_decimal(weather_kpis['mean_cloudcover_error_pp'], decimals=2, unit='pp')}",
            },
            {
                "label": "MAE Weather Forecast Error Solar Radiation (D-1)",
                "value": format_decimal(weather_kpis["mae_solar_radiation_error_wm2"], decimals=2, unit="W/m²"),
                "subtext": f"Bias rata-rata (ramalan − aktual): {format_decimal(weather_kpis['mean_solar_radiation_error_wm2'], decimals=2, unit='W/m²')}",
                "focal": True,
            },
        ],
        columns=2,
        aria_label="KPI Cuaca dan Ramalan D-1",
    )

    scope_label = f"County {filters.county}" if filters.county != COUNTY_ALL else "15 County daratan (UNKNOWN dikecualikan)"
    ctrl_col, info_col = st.columns([1.25, 2.75], vertical_alignment="bottom")
    with ctrl_col:
        selected_factor = st.selectbox(
            "Pilih Faktor Cuaca Inti",
            options=list(WEATHER_FACTORS),
            index=0,
            key="weather_factor_select",
        )
    with info_col:
        note_lines = [
            f"Jendela jam siang: 06:00–20:00 · Cakupan: {scope_label} · "
            f"{format_int(weather_kpis['daylight_hours_count'])} observasi jam-county."
        ]
        if filters.customer_segment != SEGMENT_ALL or filters.contract_type != CONTRACT_ALL:
            note_lines.append(
                "Data cuaca historis dan ramalan D-1 dihitung pada tingkat portofolio County "
                "(tidak terpecah per Customer Segment maupun Contract Type)."
            )
        st.markdown(
            f'<p class="scope-note">{"<br/>".join(html.escape(line) for line in note_lines)}</p>',
            unsafe_allow_html=True,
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
        <section class="sketch-card">
          <span class="card-tag card-tag--yellow">Pengaruh Cuaca &amp; Ramalan D-1</span>
          <h3>Radiasi surya menggerakkan ekspor, kesalahan ramalan memperbesar imbalance</h3>
          <ul class="sketch-list">
            <li>
              Pada jam siang ({daylight_window}), radiasi surya menjadi penggerak terkuat Solar Export Ratio
              (<span class="metric-token">r = {format_decimal(wf_corr['solar_radiation_wm2'], decimals=2)}</span>),
              meningkat dari <span class="metric-token">{format_pct(wf_hi['solar_0_10_pct'])}</span> (0–10 W/m²) hingga
              <span class="metric-token">{format_pct(wf_hi['solar_gt_500_pct'])}</span> pada intensitas &gt;500 W/m².
              Tutupan awan tebal (80–100%) menekan rasio ekspor ke
              <span class="metric-token">{format_pct(wf_hi['cloud_80_100_pct'])}</span>
              (r = {format_decimal(wf_corr['cloudcover_pct'], decimals=2)}) dan salju menurunkannya ke
              <span class="metric-token">{format_pct(wf_hi['snow_pct'])}</span>, sedangkan suhu hangat (&gt;20 °C,
              {format_pct(wf_hi['temp_gt_20_pct'])}) mencerminkan intensitas matahari musim semi dan panas.
            </li>
            <li>
              Rata-rata deviasi absolut ramalan cuaca D-1 mencapai
              <span class="metric-token">{format_decimal(wf_err['mae_cloudcover_error_pp'], decimals=2, unit='pp')}</span>
              untuk tutupan awan dan
              <span class="metric-token">{format_decimal(wf_err['mae_solar_radiation_error_wm2'], decimals=2, unit='W/m²')}</span>
              untuk radiasi surya. Ketika |Weather Forecast Error| radiasi surya melampaui 80 W/m², rata-rata
              |Simulated Imbalance| per County naik dari
              <span class="metric-token">{format_mwh(wf_jump['low_err_0_15_abs_mwh'], unit='MWh/jam')}</span> (0–15 W/m²)
              menjadi <span class="metric-token">{format_mwh(wf_jump['high_err_gt_80_abs_mwh'], unit='MWh/jam')}</span>
              (Shortage {format_mwh(wf_jump['high_err_shortage_mwh'], unit='MWh/jam')} vs Surplus
              {format_mwh(wf_jump['high_err_surplus_mwh'], unit='MWh/jam')}), lebih dari dua kali lipat.
            </li>
          </ul>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _render_cost_contract_tab(
    data: DashboardData,
    kpis: dict[str, Any],
    filters: FilterState,
    year_months: list[str],
) -> None:
    """Render Tab 4 (Biaya & Kontrak) with directional KPIs, County ranking, Contract risk, and 2-col cards."""
    direction = compute_cost_direction_summary(data.daily, filters)
    if kpis["is_empty"] or direction["is_empty"]:
        _render_empty_filter_warning("biaya simulasi dan Contract Type", year_months, "cost")
        return

    county_df = compute_county_exposure_ranking(data.daily, filters)
    contract_df = compute_contract_risk_comparison(data.contract_seg, filters, daily_df=data.daily)

    _render_kpi_grid(
        [
            {
                "label": f"Total Estimated Imbalance Exposure ({filters.multiplier:.1f}x)",
                "value": format_eur(direction["total_exposure_eur"], compact=True),
                "subtext": f"Eksak: {format_eur(direction['total_exposure_eur'], decimals=2)}",
                "focal": True,
            },
            {
                "label": "Porsi Eksposur Shortage (Pasokan Kurang)",
                "value": format_pct(direction["shortage_share_pct"]),
                "subtext": f"{format_eur(direction['shortage_exposure_eur'], compact=True)} ({format_eur(direction['shortage_exposure_eur'], decimals=2)})",
            },
            {
                "label": "Porsi Eksposur Surplus (Pasokan Berlebih)",
                "value": format_pct(direction["surplus_share_pct"]),
                "subtext": f"{format_eur(direction['surplus_exposure_eur'], compact=True)} ({format_eur(direction['surplus_exposure_eur'], decimals=2)})",
            },
        ],
        columns=3,
        aria_label="KPI Biaya dan Arah Imbalance",
    )

    contract_mode = st.radio(
        "Pilih sudut pandang risiko Contract Type:",
        options=[CONTRACT_MODE_TOTAL_CRISIS, CONTRACT_MODE_NEGATIVE_PRICE],
        horizontal=True,
        key="contract_chart_mode",
    )

    chart_col1, chart_col2 = st.columns([1.15, 1.0])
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
        st.markdown(
            f'<p class="scope-note">Catatan filter County ({html.escape(filters.county)}): Total eksposur, '
            "Shortage/Surplus, dan Krisis Agu 2022 per Contract Type sudah disaring khusus untuk County ini, "
            "sedangkan rincian jam-per-jam 28 Negative Price Hour hanya tersedia pada skala nasional "
            "(County: Semua (Nasional)).</p>",
            unsafe_allow_html=True,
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

    insight_col, caveat_col = st.columns([1.45, 1.0])
    with insight_col:
        st.markdown(
            f"""
            <section class="sketch-card">
              <span class="card-tag card-tag--yellow">Prioritas Mitigasi Risiko</span>
              <h3>Konsentrasi eksposur di wilayah urban dan Contract Type Spot</h3>
              <ul class="sketch-list">
                <li>
                  Pada skala dasar 1.0x, Shortage menyumbang
                  <span class="metric-token">{format_pct(ov['shortage_exposure_share_pct'])}</span>
                  ({format_eur(ov['total_shortage_exposure_eur'], compact=True)}) dibanding Surplus
                  <span class="metric-token">{format_pct(ov['surplus_exposure_share_pct'])}</span>
                  ({format_eur(ov['total_surplus_exposure_eur'], compact=True)}). Dari
                  {format_int(dq['mainland_counties_count'])} County daratan, {top1['county']}
                  ({format_eur(top1['total_base_exposure_eur'], compact=True)};
                  {format_pct(top1['share_of_national_exposure_pct'])} nasional) dan {top2['county']}
                  ({format_eur(top2['total_base_exposure_eur'], compact=True)};
                  {format_pct(top2['share_of_national_exposure_pct'])} nasional) menyumbang
                  <span class="metric-token">{format_pct(county_rank['top_2_national_share_pct'])}</span> total nasional.
                </li>
                <li>
                  Contract Type Spot menanggung
                  <span class="metric-token">{format_pct(spot['exposure_share_pct'])}</span> eksposur simulasi
                  ({format_eur(spot['total_base_exposure_eur'], compact=True)} total;
                  {format_eur(spot['aug_2022_crisis_exposure_eur'], compact=True)} saat krisis Agu 2022;
                  {format_eur(spot['negative_price_hours_exposure_eur'], decimals=2)} pada
                  {format_int(dq['negative_price_hours_count'])} Negative Price Hour), diikuti Fixed
                  ({format_pct(fixed['exposure_share_pct'])} / {format_eur(fixed['total_base_exposure_eur'], compact=True)}),
                  Combined ({format_pct(combined['exposure_share_pct'])} / {format_eur(combined['total_base_exposure_eur'], compact=True)}),
                  dan General service ({format_pct(gen_svc['exposure_share_pct'])} / {format_eur(gen_svc['total_base_exposure_eur'], compact=True)}).
                  Portofolio Business ber-Contract Type Spot di wilayah urban menjadi fokus utama pengendalian risiko.
                </li>
              </ul>
            </section>
            """,
            unsafe_allow_html=True,
        )

    with caveat_col:
        st.markdown(
            f"""
            <section class="sketch-card sketch-card--warm">
              <span class="card-tag card-tag--peach">Batasan Simulasi</span>
              <h3>Cara membaca nilai EUR di tab ini</h3>
              <ul class="sketch-list">
                <li>
                  Nilai eksposur merupakan simulasi berbasis Day-Ahead Price dengan rumus
                  <span class="metric-token">|Simulated Imbalance| × |Day-Ahead Price| × {filters.multiplier:.1f}x</span>
                  (baseline t − 24 jam), bukan biaya penalti keseimbangan aktual dari operator jaringan TSO maupun Enefit.
                </li>
                <li>
                  County berkode <span class="metric-token">UNKNOWN</span>
                  ({format_pct(county_rank['unknown_county']['share_of_national_exposure_pct'])} eksposur nasional pada
                  segmen Business + Spot) tetap masuk dalam total nasional dan grafik Contract Type saat filter
                  County: Semua (Nasional), namun tidak ditampilkan di peringkat
                  {format_int(dq['mainland_counties_count'])} County daratan.
                </li>
              </ul>
            </section>
            """,
            unsafe_allow_html=True,
        )


def main() -> None:
    """Load cached datasets with explicit loading/error states, render filters, and display the 4 tabs."""
    try:
        with st.spinner("Memuat data Prosumer dan pasar listrik Estonia..."):
            data = load_dashboard_data()
    except Exception as exc:
        st.markdown(
            f"""
            <section class="sketch-card sketch-card--error" role="alert">
              <span class="card-tag card-tag--red">Gagal Memuat Data</span>
              <h3>File data olahan tidak tersedia atau gagal dibaca</h3>
              <p>
                Pastikan seluruh tabel di <code>data/processed/</code> sudah dibuat sebelum menjalankan dashboard.
                Jalankan perintah berikut dari root proyek, lalu muat ulang halaman:
              </p>
              <p><span class="metric-token">.venv/bin/python -m src.build_processed_data</span></p>
              <p class="scope-note">Detail galat: {html.escape(str(exc))}</p>
            </section>
            """,
            unsafe_allow_html=True,
        )
        return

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

    _render_header_bar(filters, year_months, data.summary["data_quality"])

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Ringkasan",
            "2. Duck Curve",
            "3. Cuaca",
            "4. Biaya & Kontrak",
        ]
    )

    with tab1:
        _render_overview_tab(kpis, filt_market, filters, data.summary, year_months)

    with tab2:
        _render_duck_curve_tab(data, kpis, filters, year_months)

    with tab3:
        _render_weather_tab(data, kpis, filters, year_months)

    with tab4:
        _render_cost_contract_tab(data, kpis, filters, year_months)


if __name__ == "__main__":
    main()
