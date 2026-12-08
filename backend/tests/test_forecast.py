"""Unit tests for forecasting, moving-average fallback, backtest MAPE, and stockout risk."""

from app.config import Settings
from app.schemas import ForecastModelType, RiskLevel
from app.services.forecast import forecast_series, predict_stockout


def test_short_history_uses_moving_average_fallback() -> None:
    settings = Settings()
    short_series = [10.0, 12.0, 11.0, 9.0, 13.0, 10.0, 12.0]  # < 28 days
    model_used, preds, lowers, uppers = forecast_series(
        short_series, horizon=settings.forecast_horizon_days, settings=settings
    )
    assert model_used == ForecastModelType.MOVING_AVERAGE
    assert len(preds) == settings.forecast_horizon_days
    assert all(0.0 <= lo <= p <= hi for lo, p, hi in zip(lowers, preds, uppers))


def test_long_history_uses_holt_winters_and_backtests() -> None:
    settings = Settings()
    series = [10.0 + (i % 7) * 0.5 for i in range(90)]
    res = predict_stockout(
        facility_id="FAC-A",
        medicine_id="MED-X",
        history_values=series,
        usable_stock=12,
        expired_qty=0,
        lead_time_days=7,
        settings=settings,
    )
    assert res.model_used == ForecastModelType.HOLT_WINTERS
    assert res.mape >= 0.0
    assert res.mape < 15.0
    assert res.days_of_cover < 3.0
    assert res.risk_level == RiskLevel.CRITICAL
    assert res.lead_time_shortfall_units > 0


def test_demand_multiplier_scales_stockout_risk() -> None:
    settings = Settings()
    series = [2.0 for _ in range(45)]
    baseline = predict_stockout(
        facility_id="FAC-C",
        medicine_id="MED-Y",
        history_values=series,
        usable_stock=28,
        expired_qty=0,
        lead_time_days=5,
        settings=settings,
        demand_multiplier=1.0,
    )
    spiked = predict_stockout(
        facility_id="FAC-C",
        medicine_id="MED-Y",
        history_values=series,
        usable_stock=28,
        expired_qty=0,
        lead_time_days=5,
        settings=settings,
        demand_multiplier=2.0,
    )
    assert spiked.avg_daily_demand > baseline.avg_daily_demand * 1.8
    assert spiked.days_of_cover < baseline.days_of_cover
