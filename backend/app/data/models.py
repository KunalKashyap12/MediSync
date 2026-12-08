"""SQLAlchemy ORM models for MediSync SQLite storage."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all ORM tables."""


class FacilityORM(Base):
    __tablename__ = "facilities"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(32), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    storage_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    cold_chain_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MedicineORM(Base):
    __tablename__ = "medicines"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    form: Mapped[str] = mapped_column(String(32), nullable=False)
    strength: Mapped[str] = mapped_column(String(32), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    pack_size: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)
    shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False, default=730)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    cold_chain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    criticality: Mapped[str] = mapped_column(String(16), nullable=False, default="essential")
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    demo_tag: Mapped[str | None] = mapped_column(String(32), nullable=True)


class InventoryBatchORM(Base):
    __tablename__ = "inventory_batches"

    batch_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    facility_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("facilities.id"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("medicines.id"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    unit_cost: Mapped[float] = mapped_column(Float, nullable=False)


class ConsumptionHistoryORM(Base):
    __tablename__ = "consumption_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("facilities.id"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("medicines.id"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    qty: Mapped[float] = mapped_column(Float, nullable=False)


class InTransitOrderORM(Base):
    __tablename__ = "in_transit_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("facilities.id"), nullable=False, index=True
    )
    medicine_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("medicines.id"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_arrival_date: Mapped[date] = mapped_column(Date, nullable=False)


class TransferProposalORM(Base):
    __tablename__ = "transfer_proposals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    from_facility_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("facilities.id"), nullable=False
    )
    to_facility_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("facilities.id"), nullable=False
    )
    medicine_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("medicines.id"), nullable=False
    )
    batch_id: Mapped[str] = mapped_column(String(64), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    est_cost: Mapped[float] = mapped_column(Float, nullable=False)
    stockout_averted_days: Mapped[float] = mapped_column(Float, nullable=False)
    waste_avoided_units: Mapped[int] = mapped_column(Integer, nullable=False)
    waste_avoided_value: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    alert_id: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(128), nullable=True)


class AuditLogORM(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False, default="NETWORK_ADMIN")
    details_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    email: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    facility_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SimulationStateORM(Base):
    __tablename__ = "simulation_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    event_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    facility_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    medicine_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    demand_multiplier: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    extra_lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class AppSettingsORM(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    overrides_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    last_recompute_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
