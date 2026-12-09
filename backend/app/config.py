"""Centralized application configuration and tunables for MediSync."""

import json
from datetime import date
from functools import lru_cache
from secrets import token_urlsafe
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables with safe defaults."""

    model_config = SettingsConfigDict(
        env_file=(".env.example", ".env", "../.env.example", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MediSync AI Supply Intelligence"
    app_env: Literal["development", "production"] = "development"
    api_prefix: str = "/api/v1"
    currency_symbol: str = "₹"
    database_url: str = "sqlite:///./medisync.db"
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, v: object) -> list[str]:
        if isinstance(v, list):
            return [str(item).strip().rstrip("/") for item in v if str(item).strip()]
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return ["http://localhost:5173", "http://127.0.0.1:5173"]
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(item).strip().rstrip("/") for item in parsed if str(item).strip()]
            return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
        return ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Deterministic simulated reference date ("today" in simulated dataset)
    reference_date: date = date(2026, 12, 7)
    seed_random_state: int = 42
    history_days: int = 365

    # Forecasting & stockout thresholds
    forecast_horizon_days: int = 30
    backtest_window_days: int = 30
    min_ets_history_days: int = 28
    moving_average_window_days: int = 14
    forecast_z_score: float = 1.645  # 90% prediction interval
    safety_stock_days: int = 7
    risk_medium_buffer_days: int = 7

    # Expiry intelligence
    expiry_warning_window_days: int = 45
    return_to_supplier_min_days: int = 21
    discount_use_first_max_days: int = 20

    # Redistribution optimization
    transport_cost_per_km_per_unit: float = 0.04
    fixed_transfer_cost: float = 12.0
    max_transfer_distance_km: float = 180.0
    vehicle_capacity_units: int = 150
    expiry_priority_bonus_per_unit: float = 2.5
    min_transfer_qty: int = 2
    road_factor: float = 1.3
    avg_speed_kmh: float = 30.0
    distance_rings_km: list[float] = [5.0, 10.0, 20.0]
    demo_center_lat: float = 28.6139
    demo_center_lon: float = 77.2090

    # Procurement planning
    review_period_days: int = 14

    # Pagination
    default_page_size: int = 50
    max_page_size: int = 200

    # Optional LLM rephrasing (Gemini)
    ai_explanations_enabled: bool = True
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 8.0
    seed_version: str = "v2.0-40meds-7fac"

    # Demo auth & JWT cookie settings (loaded from env / .env.example)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    auth_cookie_name: str = "medisync_session"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    demo_password: str = ""
    demo_manager_password: str = ""
    demo_admin_password: str = ""
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 60
    jwt_secret: str = Field(default_factory=lambda: token_urlsafe(32), min_length=32)

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.app_env == "production":
            if "jwt_secret" not in self.model_fields_set:
                raise ValueError("JWT_SECRET must be explicitly configured in production.")
            if not self.auth_cookie_secure:
                raise ValueError("AUTH_COOKIE_SECURE must be true in production.")
            if not self.demo_manager_password or not self.demo_admin_password:
                raise ValueError("Private demo account passwords must be configured in production.")
            private_passwords = {
                self.demo_manager_password,
                self.demo_admin_password,
            }
            if self.demo_password and self.demo_password in private_passwords:
                raise ValueError("Private demo account passwords must differ from DEMO_PASSWORD.")
            if len(private_passwords) != 2:
                raise ValueError("DEMO_MANAGER_PASSWORD and DEMO_ADMIN_PASSWORD must differ.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
