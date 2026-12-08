"""Database engine, session management, and repository queries."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.data.models import (
    AuditLogORM,
    Base,
    ConsumptionHistoryORM,
    FacilityORM,
    InTransitOrderORM,
    InventoryBatchORM,
    MedicineORM,
    SimulationStateORM,
    TransferProposalORM,
)
from app.data.seed import seed_database


def create_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Create SQLAlchemy engine, initialize tables, and return sessionmaker."""
    cfg = settings or get_settings()
    connect_args = {"check_same_thread": False} if cfg.database_url.startswith("sqlite") else {}
    engine = create_engine(cfg.database_url, connect_args=connect_args, future=True)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_session_factory() -> sessionmaker[Session]:
    """Return lazily initialized singleton sessionmaker and seed on first run."""
    global _SESSION_FACTORY
    if _SESSION_FACTORY is None:
        settings = get_settings()
        factory = create_session_factory(settings)
        with factory() as db:
            seed_database(db, settings=settings)
        _SESSION_FACTORY = factory
    return _SESSION_FACTORY


def reset_session_factory_cache() -> None:
    """Reset cached sessionmaker (primarily for isolated tests)."""
    global _SESSION_FACTORY
    _SESSION_FACTORY = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy Session."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()


class MediSyncRepository:
    """Thin data-access layer around MediSync SQLite tables."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_facilities(self) -> list[FacilityORM]:
        return list(self.db.scalars(select(FacilityORM).order_by(FacilityORM.id)))

    def list_medicines(self) -> list[MedicineORM]:
        return list(self.db.scalars(select(MedicineORM).order_by(MedicineORM.id)))

    def get_facility(self, facility_id: str) -> FacilityORM | None:
        return self.db.get(FacilityORM, facility_id)

    def get_medicine(self, medicine_id: str) -> MedicineORM | None:
        return self.db.get(MedicineORM, medicine_id)

    def list_batches(
        self,
        facility_id: str | None = None,
        medicine_id: str | None = None,
    ) -> list[InventoryBatchORM]:
        stmt = select(InventoryBatchORM)
        if facility_id:
            stmt = stmt.where(InventoryBatchORM.facility_id == facility_id)
        if medicine_id:
            stmt = stmt.where(InventoryBatchORM.medicine_id == medicine_id)
        stmt = stmt.order_by(InventoryBatchORM.expiry_date, InventoryBatchORM.batch_id)
        return list(self.db.scalars(stmt))

    def get_history_grouped(self) -> dict[tuple[str, str], list[ConsumptionHistoryORM]]:
        stmt = select(ConsumptionHistoryORM).order_by(
            ConsumptionHistoryORM.facility_id,
            ConsumptionHistoryORM.medicine_id,
            ConsumptionHistoryORM.date,
        )
        grouped: dict[tuple[str, str], list[ConsumptionHistoryORM]] = defaultdict(list)
        for row in self.db.scalars(stmt):
            grouped[(row.facility_id, row.medicine_id)].append(row)
        return grouped

    def get_history_values_grouped(self) -> dict[tuple[str, str], list[float]]:
        stmt = select(
            ConsumptionHistoryORM.facility_id,
            ConsumptionHistoryORM.medicine_id,
            ConsumptionHistoryORM.qty,
        ).order_by(
            ConsumptionHistoryORM.facility_id,
            ConsumptionHistoryORM.medicine_id,
            ConsumptionHistoryORM.date,
        )
        grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
        for fac_id, med_id, qty in self.db.execute(stmt):
            grouped[(fac_id, med_id)].append(float(qty))
        return grouped

    def get_history_pair(self, facility_id: str, medicine_id: str) -> list[ConsumptionHistoryORM]:
        stmt = (
            select(ConsumptionHistoryORM)
            .where(
                ConsumptionHistoryORM.facility_id == facility_id,
                ConsumptionHistoryORM.medicine_id == medicine_id,
            )
            .order_by(ConsumptionHistoryORM.date)
        )
        return list(self.db.scalars(stmt))

    def get_in_transit_map(self) -> dict[tuple[str, str], int]:
        totals: dict[tuple[str, str], int] = defaultdict(int)
        for row in self.db.scalars(select(InTransitOrderORM)):
            totals[(row.facility_id, row.medicine_id)] += row.qty
        return totals

    def get_simulation_state(self) -> SimulationStateORM:
        state = self.db.get(SimulationStateORM, 1)
        if state is None:
            state = SimulationStateORM(
                id=1,
                active=False,
                event_type=None,
                facility_id=None,
                medicine_id=None,
                demand_multiplier=1.0,
                extra_lead_time_days=0,
            )
            self.db.add(state)
            self.db.commit()
        return state

    def save_simulation_state(
        self,
        *,
        active: bool,
        event_type: str | None,
        facility_id: str | None,
        medicine_id: str | None,
        demand_multiplier: float,
        extra_lead_time_days: int,
    ) -> SimulationStateORM:
        state = self.get_simulation_state()
        state.active = active
        state.event_type = event_type
        state.facility_id = facility_id
        state.medicine_id = medicine_id
        state.demand_multiplier = demand_multiplier
        state.extra_lead_time_days = extra_lead_time_days
        self.db.commit()
        return state

    def list_transfers(self, status: str | None = None) -> list[TransferProposalORM]:
        stmt = select(TransferProposalORM)
        if status:
            stmt = stmt.where(TransferProposalORM.status == status)
        stmt = stmt.order_by(
            TransferProposalORM.status.desc(),  # PENDING before APPROVED/REJECTED
            TransferProposalORM.waste_avoided_units.desc(),
            TransferProposalORM.stockout_averted_days.desc(),
            TransferProposalORM.id,
        )
        return list(self.db.scalars(stmt))

    def get_transfer(self, transfer_id: str) -> TransferProposalORM | None:
        return self.db.get(TransferProposalORM, transfer_id)

    def replace_pending_transfers(self, proposals: list[TransferProposalORM]) -> None:
        self.db.query(TransferProposalORM).filter(TransferProposalORM.status == "PENDING").delete()
        if proposals:
            self.db.add_all(proposals)
        self.db.commit()

    def write_audit_log(
        self,
        *,
        entity_type: str,
        entity_id: str,
        action: str,
        actor: str,
        actor_role: str = "NETWORK_ADMIN",
        details: dict[str, object],
    ) -> AuditLogORM:
        entry = AuditLogORM(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            actor_role=actor_role,
            details_json=json.dumps(details),
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def list_audit_logs(self, limit: int = 100) -> list[AuditLogORM]:
        stmt = select(AuditLogORM).order_by(AuditLogORM.id.desc()).limit(limit)
        return list(self.db.scalars(stmt))
