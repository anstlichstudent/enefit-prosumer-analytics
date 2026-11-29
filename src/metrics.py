"""Core metric calculations for Enefit Prosumer Analytics."""

from __future__ import annotations

import pandas as pd

from src.domain import DAYLIGHT_HOURS, EVENING_RAMP_HIGH_HOURS, EVENING_RAMP_LOW_HOURS


def _scalar_or_series_float(value: pd.Series | float | None) -> pd.Series | float:
    """Convert a Series to float64 or a scalar/None to float (NaN if missing)."""
    if isinstance(value, pd.Series):
        return value.astype("float64")
    if value is None or pd.isna(value):
        return float("nan")
    return float(value)


def _positive_ratio_pct(
    numerator: pd.Series | float | None,
    denominator: pd.Series | float | None,
) -> pd.Series | float:
    """Compute (numerator / denominator) * 100 while returning NaN when denominator <= 0."""
    num = _scalar_or_series_float(numerator)
    den = _scalar_or_series_float(denominator)
    if isinstance(den, pd.Series):
        return (num / den.where(den > 0.0)) * 100.0
    if pd.isna(den) or den <= 0.0:
        if isinstance(num, pd.Series):
            return pd.Series(float("nan"), index=num.index, dtype="float64")
        return float("nan")
    if isinstance(num, pd.Series):
        return (num / den) * 100.0
    if pd.isna(num):
        return float("nan")
    return (num / den) * 100.0


def compute_net_load(
    consumption: pd.Series | float | None,
    production: pd.Series | float | None,
) -> pd.Series | float:
    """Compute Net Load as Consumption minus Production, preserving missing values."""
    cons = _scalar_or_series_float(consumption)
    prod = _scalar_or_series_float(production)
    if isinstance(cons, pd.Series) or isinstance(prod, pd.Series):
        return cons - prod
    if pd.isna(cons) or pd.isna(prod):
        return float("nan")
    return cons - prod


def compute_solar_export_ratio(
    production_kwh: pd.Series | float | None,
    installed_capacity_kw: pd.Series | float | None,
) -> pd.Series | float:
    """Compute hourly Solar Export Ratio (%) = (production_kwh / installed_capacity_kw) * 100."""
    return _positive_ratio_pct(production_kwh, installed_capacity_kw)


def compute_weighted_solar_export_ratio(
    production_mwh: pd.Series | float | None,
    capacity_kw_hours: pd.Series | float | None,
) -> pd.Series | float:
    """Compute capacity-weighted Solar Export Ratio (%) from aggregated MWh and kW-hours."""
    prod = _scalar_or_series_float(production_mwh)
    return _positive_ratio_pct(prod * 1000.0, capacity_kw_hours)


def compute_evening_ramp(
    hourly_df: pd.DataFrame,
    datetime_col: str = "datetime",
    net_load_col: str = "net_load_mwh",
) -> pd.DataFrame:
    """Compute daily Evening Ramp = max(17..22) - min(10..15) from hourly Net Load."""
    cols = ["date", "low_daytime_mwh", "high_evening_mwh", "evening_ramp_mwh"]
    if hourly_df.empty:
        return pd.DataFrame(columns=cols)

    dt = pd.to_datetime(hourly_df[datetime_col])
    work = pd.DataFrame(
        {
            "date": dt.dt.normalize(),
            "hour": dt.dt.hour,
            "net_load": pd.to_numeric(hourly_df[net_load_col], errors="coerce"),
        }
    )

    dates = pd.DataFrame({"date": sorted(work["date"].dropna().unique())})
    low_lo, low_hi = EVENING_RAMP_LOW_HOURS
    high_lo, high_hi = EVENING_RAMP_HIGH_HOURS

    low_df = (
        work[work["hour"].between(low_lo, low_hi)]
        .groupby("date", as_index=False)["net_load"]
        .min()
        .rename(columns={"net_load": "low_daytime_mwh"})
    )
    high_df = (
        work[work["hour"].between(high_lo, high_hi)]
        .groupby("date", as_index=False)["net_load"]
        .max()
        .rename(columns={"net_load": "high_evening_mwh"})
    )

    out = dates.merge(low_df, on="date", how="left").merge(high_df, on="date", how="left")
    out["evening_ramp_mwh"] = out["high_evening_mwh"] - out["low_daytime_mwh"]
    return out[cols]


def compute_max_hourly_ramp(
    hourly_df: pd.DataFrame,
    datetime_col: str = "datetime",
    net_load_col: str = "net_load_mwh",
) -> float:
    """Compute maximum 1-hour Net Load increase via exact t - 1h timestamp matching."""
    if hourly_df.empty:
        return float("nan")

    curr = pd.DataFrame(
        {
            "dt": pd.to_datetime(hourly_df[datetime_col]),
            "val": pd.to_numeric(hourly_df[net_load_col], errors="coerce"),
        }
    )
    if curr["dt"].duplicated().any():
        raise ValueError("compute_max_hourly_ramp requires unique timestamps.")

    prev = curr.copy()
    prev["dt"] = prev["dt"] + pd.Timedelta(1, "h")
    prev = prev.rename(columns={"val": "val_prev"})

    merged = curr.merge(prev, on="dt", how="inner")
    ramps = (merged["val"] - merged["val_prev"]).dropna()
    if ramps.empty:
        return float("nan")
    return float(ramps.max())


def compute_simulated_imbalance(
    unit_hourly_df: pd.DataFrame,
    unit_col: str = "prediction_unit_id",
    datetime_col: str = "datetime",
    net_load_col: str = "net_load_mwh",
) -> pd.DataFrame:
    """Compute Simulated Imbalance = Net Load[t] - Net Load[t - 24h] via exact per-unit timestamp match."""
    out = unit_hourly_df.copy()
    if out.empty:
        for col in ("simulated_imbalance_mwh", "shortage_mwh", "surplus_mwh", "abs_imbalance_mwh"):
            out[col] = pd.Series(dtype="float64")
        return out

    dt = pd.to_datetime(out[datetime_col])
    if pd.DataFrame({unit_col: out[unit_col], "_dt": dt}).duplicated().any():
        raise ValueError("compute_simulated_imbalance requires unique (unit, datetime) pairs.")

    curr = pd.DataFrame(
        {
            unit_col: out[unit_col].to_numpy(),
            "_dt": dt.to_numpy(),
            "_net_load": pd.to_numeric(out[net_load_col], errors="coerce").to_numpy(),
        },
        index=out.index,
    )
    prev = curr.copy()
    prev["_dt"] = pd.to_datetime(prev["_dt"]) + pd.Timedelta(24, "h")
    prev = prev.rename(columns={"_net_load": "_net_load_prev"})

    merged = curr.merge(prev, on=[unit_col, "_dt"], how="left")
    imb = pd.Series(
        (merged["_net_load"] - merged["_net_load_prev"]).to_numpy(),
        index=out.index,
        dtype="float64",
    )

    out["simulated_imbalance_mwh"] = imb
    out["shortage_mwh"] = imb.clip(lower=0.0)
    out["surplus_mwh"] = (-imb).clip(lower=0.0)
    out["abs_imbalance_mwh"] = imb.abs()
    return out


def compute_estimated_imbalance_exposure(
    simulated_imbalance_mwh: pd.Series | float | None,
    day_ahead_price_eur_mwh: pd.Series | float | None,
    multiplier: float = 1.0,
) -> pd.Series | float:
    """Compute Estimated Imbalance Exposure (EUR) = |imbalance| * |price| * multiplier."""
    imb = _scalar_or_series_float(simulated_imbalance_mwh)
    price = _scalar_or_series_float(day_ahead_price_eur_mwh)
    if isinstance(imb, pd.Series) or isinstance(price, pd.Series):
        imb_abs = imb.abs() if isinstance(imb, pd.Series) else abs(imb)
        price_abs = price.abs() if isinstance(price, pd.Series) else abs(price)
        return imb_abs * price_abs * float(multiplier)
    if pd.isna(imb) or pd.isna(price):
        return float("nan")
    return abs(imb) * abs(price) * float(multiplier)


def compute_weather_forecast_error(
    forecast_cloud_pct: pd.Series,
    actual_cloud_pct: pd.Series,
    forecast_solar_wm2: pd.Series,
    actual_solar_wm2: pd.Series,
    hour: pd.Series,
) -> pd.DataFrame:
    """Compute daylight (06..20) Weather Forecast Error = Forecast (D-1) - Actual."""
    day_start, day_end = DAYLIGHT_HOURS
    inputs = (forecast_cloud_pct, actual_cloud_pct, forecast_solar_wm2, actual_solar_wm2, hour)
    ref_index = next((arg.index for arg in inputs if isinstance(arg, pd.Series)), None)

    def _to_series(arg: pd.Series) -> pd.Series:
        if isinstance(arg, pd.Series):
            return arg.astype("float64")
        return pd.Series(arg, index=ref_index, dtype="float64")

    is_daylight = _to_series(hour).between(day_start, day_end)
    cloud_err = (_to_series(forecast_cloud_pct) - _to_series(actual_cloud_pct)).where(is_daylight)
    solar_err = (_to_series(forecast_solar_wm2) - _to_series(actual_solar_wm2)).where(is_daylight)

    return pd.DataFrame(
        {
            "cloudcover_error_pp": cloud_err,
            "abs_cloudcover_error_pp": cloud_err.abs(),
            "solar_radiation_error_wm2": solar_err,
            "abs_solar_radiation_error_wm2": solar_err.abs(),
        }
    )
