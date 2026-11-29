"""Tests for Indonesian-locale domain formatting helpers in src.formatting."""

from __future__ import annotations

from src.formatting import (
    format_decimal,
    format_eur,
    format_int,
    format_month_label,
    format_mwh,
    format_pct,
    format_price,
)


def test_format_eur_handles_compact_exact_negative_and_missing():
    assert format_eur(18_995_811.50, compact=True) == "€19,00 jt"
    assert format_eur(5_521_223.66, compact=True) == "€5,52 jt"
    assert format_eur(450_200.0, compact=True) == "€450,2 rb"
    assert format_eur(250.5, compact=True) == "€250,50"
    assert format_eur(-1_250_000.0, compact=True) == "-€1,25 jt"

    assert format_eur(18_995_811.50, compact=False) == "€18.995.812"
    assert format_eur(42.5, compact=False) == "€42,50"
    assert format_eur(-10.06, compact=False) == "-€10,06"
    assert format_eur(float("nan")) == "—"
    assert format_eur(None) == "—"


def test_format_units_and_indonesian_month_labels():
    assert format_mwh(24.95) == "24,95 MWh"
    assert format_mwh(1_234.5, decimals=1) == "1.234,5 MWh"
    assert format_mwh(None) == "—"

    assert format_pct(6.07) == "6,07%"
    assert format_pct(float("nan")) == "—"

    assert format_price(128.41) == "128,41 EUR/MWh"
    assert format_price(4000.0, decimals=0) == "4.000 EUR/MWh"
    assert format_price(-10.06) == "-10,06 EUR/MWh"
    assert format_price(None) == "—"

    assert format_int(28) == "28"
    assert format_int(15264) == "15.264"
    assert format_int(None) == "—"

    assert format_month_label("2021-09") == "Sep 2021"
    assert format_month_label("2022-08") == "Agu 2022"
    assert format_month_label("2022-10") == "Okt 2022"
    assert format_month_label("2022-12") == "Des 2022"
    assert format_month_label("2023-05") == "Mei 2023"


def test_format_decimal_handles_optional_units_signs_and_missing():
    assert format_decimal(0.89) == "0,89"
    assert format_decimal(-0.43) == "-0,43"
    assert format_decimal(-0.0) == "0,00"
    assert format_decimal(17.87, unit="pp") == "17,87 pp"
    assert format_decimal(31.62, unit="W/m²") == "31,62 W/m²"
    assert format_decimal(1_234.567, decimals=1, unit="pp") == "1.234,6 pp"
    assert format_decimal(float("nan"), unit="pp") == "—"
    assert format_decimal(None) == "—"
