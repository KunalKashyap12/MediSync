"""Shared helpers for dates, distances, FEFO sorting, risk classification, and validation."""

from __future__ import annotations

import math
import re
from datetime import date, timedelta
from typing import Protocol, Sequence, TypeVar

from app.config import Settings
from app.schemas import RiskLevel


class HasExpiry(Protocol):
    """Protocol for batch-like objects supporting FEFO sorting."""

    expiry_date: date
    qty: int


BatchT = TypeVar("BatchT", bound=HasExpiry)


def days_between(start: date, end: date) -> int:
    """Return signed day difference (end - start)."""
    return (end - start).days


def add_days(start: date, days: int) -> date:
    """Return start date shifted by the given number of days."""
    return start + timedelta(days=days)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points."""
    earth_radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(earth_radius_km * c, 2)


def estimate_travel_minutes(distance_km: float, settings: Settings) -> float:
    """Estimate travel time (min) from straight-line distance and config speed/factor."""
    if distance_km <= 0:
        return 0.0
    safe_speed = max(1.0, settings.avg_speed_kmh)
    return round((distance_km * settings.road_factor / safe_speed) * 60.0, 1)


def sort_batches_fefo(
    batches: Sequence[BatchT],
    reference_date: date,
    include_expired: bool = False,
) -> list[BatchT]:
    """Sort batches by earliest expiry date first (FEFO), optionally excluding expired lots."""
    filtered = [
        b
        for b in batches
        if b.qty > 0 and (include_expired or b.expiry_date > reference_date)
    ]
    return sorted(filtered, key=lambda b: b.expiry_date)


def compute_days_of_cover(usable_stock: float, avg_daily_demand: float) -> float:
    """Compute days of cover safely; returns 999.0 when demand is near zero."""
    if usable_stock <= 0:
        return 0.0
    if avg_daily_demand <= 1e-6:
        return 999.0
    return round(usable_stock / avg_daily_demand, 1)


def classify_risk_level(
    days_of_cover: float,
    lead_time_days: int,
    settings: Settings,
) -> RiskLevel:
    """Classify stockout risk comparing days_of_cover against lead time and safety buffers."""
    if days_of_cover <= lead_time_days:
        return RiskLevel.CRITICAL
    if days_of_cover <= lead_time_days + settings.safety_stock_days:
        return RiskLevel.HIGH
    if (
        days_of_cover
        <= lead_time_days + settings.safety_stock_days + settings.risk_medium_buffer_days
    ):
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def round_to_pack_size(qty: float, pack_size: int) -> int:
    """Round a positive order quantity up to the nearest multiple of pack_size."""
    if qty <= 0:
        return 0
    safe_pack = max(1, pack_size)
    return int(math.ceil(qty / safe_pack) * safe_pack)


_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])-?\d+(?:,\d{3})*(?:\.\d+)?(?![A-Za-z0-9_])")


def extract_numeric_tokens(text: str) -> list[float]:
    """Extract standalone numeric values from prose for hallucination checking."""
    tokens: list[float] = []
    for raw in _NUMBER_RE.findall(text):
        cleaned = raw.replace(",", "")
        try:
            tokens.append(float(cleaned))
        except ValueError:
            continue
    return tokens
