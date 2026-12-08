"""Demand forecasting, 30-day backtest MAPE, and stockout risk prediction."""

from __future__ import annotations

import logging
import math
import warnings
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.config import Settings
from app.core.utils import add_days, classify_risk_level, compute_days_of_cover
from app.schemas import ForecastModelType, ForecastPoint, RiskLevel

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ForecastResult:
    """Computed forecast, backtest accuracy, and stockout risk metrics."""

    facility_id: str
    medicine_id: str
    model_used: ForecastModelType
    mape: float
    avg_daily_demand: float
    forecast_points: list[ForecastPoint]
    usable_stock: int
    expired_qty: int
    days_of_cover: float
    stockout_date: date | None
    risk_level: RiskLevel
    effective_lead_time_days: int
    lead_time_shortfall_units: int
    target_shortfall_units: int


def _fit_moving_average(
    values: np.ndarray,
    horizon: int,
    window: int,
    z_score: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Moving-average fallback for short or degenerate consumption histories."""
    if len(values) == 0:
        zeros = np.zeros(horizon, dtype=float)
        return zeros, zeros, zeros

    recent = values[-min(len(values), window) :]
    mean_val = float(np.mean(recent))
    std_val = float(np.std(recent, ddof=1)) if len(recent) > 1 else max(0.1 * mean_val, 0.1)

    steps = np.arange(1, horizon + 1, dtype=float)
    preds = np.full(horizon, max(0.05, mean_val), dtype=float)
    margin = z_score * std_val * np.sqrt(1.0 + steps / max(1.0, float(len(recent))))
    lowers = np.maximum(0.0, preds - margin)
    uppers = preds + margin
    return preds, lowers, uppers


def _fit_holt_winters(
    values: np.ndarray,
    horizon: int,
    z_score: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit Holt-Winters additive ETS with weekly seasonality and prediction intervals."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        use_seasonal = len(values) >= 14 and float(np.std(values)) > 1e-6
        model = ExponentialSmoothing(
            values,
            trend="add",
            damped_trend=True,
            seasonal="add" if use_seasonal else None,
            seasonal_periods=7 if use_seasonal else None,
            initialization_method="heuristic",
        )
        if use_seasonal:
            fit_res = model.fit(
                smoothing_level=0.3,
                smoothing_trend=0.05,
                smoothing_seasonal=0.1,
                damping_trend=0.95,
                optimized=False,
            )
        else:
            fit_res = model.fit(
                smoothing_level=0.3,
                smoothing_trend=0.05,
                damping_trend=0.95,
                optimized=False,
            )
        preds = np.maximum(0.05, np.asarray(fit_res.forecast(horizon), dtype=float))
        residuals = values - np.asarray(fit_res.fittedvalues, dtype=float)
        sigma = (
            float(np.std(residuals, ddof=1))
            if len(residuals) > 2
            else 0.15 * float(np.mean(preds))
        )
        sigma = max(sigma, 0.05)

    steps = np.arange(1, horizon + 1, dtype=float)
    margin = z_score * sigma * np.sqrt(1.0 + 0.03 * steps)
    lowers = np.maximum(0.0, preds - margin)
    uppers = preds + margin
    return preds, lowers, uppers


def forecast_series(
    values: list[float],
    horizon: int,
    settings: Settings,
) -> tuple[ForecastModelType, np.ndarray, np.ndarray, np.ndarray]:
    """Forecast a daily consumption series using ETS with automatic moving-average fallback."""
    arr = np.asarray(values, dtype=float)
    if len(arr) < settings.min_ets_history_days:
        preds, lowers, uppers = _fit_moving_average(
            arr,
            horizon=horizon,
            window=settings.moving_average_window_days,
            z_score=settings.forecast_z_score,
        )
        return ForecastModelType.MOVING_AVERAGE, preds, lowers, uppers

    try:
        preds, lowers, uppers = _fit_holt_winters(
            arr,
            horizon=horizon,
            z_score=settings.forecast_z_score,
        )
        if np.any(np.isnan(preds)) or np.any(np.isinf(preds)):
            raise ValueError("NaN/Inf in Holt-Winters forecast")
        return ForecastModelType.HOLT_WINTERS, preds, lowers, uppers
    except Exception as exc:
        logger.debug("ETS fallback to moving average: %s", exc)
        preds, lowers, uppers = _fit_moving_average(
            arr,
            horizon=horizon,
            window=settings.moving_average_window_days,
            z_score=settings.forecast_z_score,
        )
        return ForecastModelType.MOVING_AVERAGE, preds, lowers, uppers


def compute_backtest_mape(
    values: list[float], settings: Settings
) -> tuple[ForecastModelType, float]:
    """Hold out the last backtest window (default 30d), forecast it, and compute MAPE (%)."""
    n = len(values)
    if n <= 3:
        return ForecastModelType.MOVING_AVERAGE, 0.0

    holdout = settings.backtest_window_days
    if n - holdout < settings.min_ets_history_days:
        holdout = max(1, min(settings.backtest_window_days, n // 3))

    train = values[:-holdout]
    actual = np.asarray(values[-holdout:], dtype=float)
    model_used, preds, _, _ = forecast_series(train, horizon=holdout, settings=settings)
    denom = np.maximum(actual, 1e-3)
    mape = float(np.mean(np.abs(actual - preds) / denom) * 100.0)
    return model_used, round(min(mape, 999.0), 2)


@lru_cache(maxsize=512)
def _cached_baseline_forecast(
    series_key: tuple[float, ...],
    horizon: int,
    backtest_window: int,
    min_ets_history: int,
    ma_window: int,
    z_score: float,
) -> tuple[ForecastModelType, float, tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
    """Cache baseline ETS/MA fit & backtest MAPE for immutable historical series."""
    cfg = Settings(
        forecast_horizon_days=horizon,
        backtest_window_days=backtest_window,
        min_ets_history_days=min_ets_history,
        moving_average_window_days=ma_window,
        forecast_z_score=z_score,
    )
    vals = list(series_key)
    _, mape = compute_backtest_mape(vals, cfg)
    model_used, preds, lowers, uppers = forecast_series(vals, horizon=horizon, settings=cfg)
    return (
        model_used,
        mape,
        tuple(float(x) for x in preds),
        tuple(float(x) for x in lowers),
        tuple(float(x) for x in uppers),
    )


def predict_stockout(
    *,
    facility_id: str,
    medicine_id: str,
    history_values: list[float],
    usable_stock: int,
    expired_qty: int,
    lead_time_days: int,
    settings: Settings,
    demand_multiplier: float = 1.0,
    extra_lead_time_days: int = 0,
) -> ForecastResult:
    """Compute demand forecast, 30-day backtest MAPE, days of cover, and stockout risk."""
    horizon = settings.forecast_horizon_days
    model_used, mape, base_p, base_l, base_u = _cached_baseline_forecast(
        tuple(history_values),
        horizon,
        settings.backtest_window_days,
        settings.min_ets_history_days,
        settings.moving_average_window_days,
        settings.forecast_z_score,
    )

    mult = max(0.1, demand_multiplier)
    preds = np.round(np.asarray(base_p, dtype=float) * mult, 2)
    lowers = np.round(np.asarray(base_l, dtype=float) * mult, 2)
    uppers = np.round(np.asarray(base_u, dtype=float) * mult, 2)

    forecast_points: list[ForecastPoint] = [
        ForecastPoint(
            date=add_days(settings.reference_date, idx + 1),
            predicted=float(preds[idx]),
            lower=float(lowers[idx]),
            upper=float(uppers[idx]),
        )
        for idx in range(horizon)
    ]

    avg_daily = round(float(np.mean(preds)) if len(preds) > 0 else 0.0, 2)
    days_of_cover = compute_days_of_cover(usable_stock, avg_daily)
    effective_lt = lead_time_days + max(0, extra_lead_time_days)
    risk_level = classify_risk_level(days_of_cover, effective_lt, settings)

    stockout_date: date | None = None
    if days_of_cover < 180.0:
        stockout_date = add_days(settings.reference_date, int(round(days_of_cover)))

    lt_window = min(horizon, max(1, effective_lt))
    target_window = min(horizon, max(1, effective_lt + settings.safety_stock_days))
    lt_demand = float(np.sum(preds[:lt_window]))
    target_demand = float(np.sum(preds[:target_window]))

    lead_time_shortfall = max(0, int(math.ceil(lt_demand - usable_stock)))
    target_shortfall = max(0, int(math.ceil(target_demand - usable_stock)))

    return ForecastResult(
        facility_id=facility_id,
        medicine_id=medicine_id,
        model_used=model_used,
        mape=mape,
        avg_daily_demand=avg_daily,
        forecast_points=forecast_points,
        usable_stock=usable_stock,
        expired_qty=expired_qty,
        days_of_cover=days_of_cover,
        stockout_date=stockout_date,
        risk_level=risk_level,
        effective_lead_time_days=effective_lt,
        lead_time_shortfall_units=lead_time_shortfall,
        target_shortfall_units=target_shortfall,
    )
