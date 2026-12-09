"""Single source of truth merging config.py defaults with DB-persisted overrides."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings
from app.data.models import AppSettingsORM
from app.data.repo import MediSyncRepository
from app.data.seed import seed_database
from app.schemas import (
    GeneralSettingsUpdate,
    SettingsOut,
    ThresholdSettingsValues,
    UserOut,
)
from app.services.network_snapshot import (
    compute_network_snapshot,
    invalidate_snapshot_cache,
)

_THRESHOLD_KEYS = (
    "safety_stock_days",
    "expiry_warning_window_days",
    "forecast_horizon_days",
    "max_transfer_distance_km",
    "transport_cost_per_km_per_unit",
    "vehicle_capacity_units",
)
_GENERAL_KEYS = ("currency_symbol", "ai_explanations_enabled")


class SettingsService:
    """Persist and merge runtime threshold and display overrides over config.py defaults."""

    def __init__(self, db: Session, base_settings: Settings) -> None:
        self.db = db
        self.base = base_settings

    def _get_row(self) -> AppSettingsORM:
        row = self.db.get(AppSettingsORM, 1)
        if row is None:
            row = AppSettingsORM(id=1, overrides_json="{}", last_recompute_at=None)
            self.db.add(row)
            self.db.commit()
        return row

    def _read_overrides(self) -> dict[str, Any]:
        row = self._get_row()
        try:
            data = json.loads(row.overrides_json)
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def get_effective_settings(self) -> Settings:
        """Return a Settings object merging config defaults with persisted DB overrides."""
        overrides = self._read_overrides()
        if not overrides:
            return self.base
        valid_keys = set(_THRESHOLD_KEYS) | set(_GENERAL_KEYS)
        filtered = {k: v for k, v in overrides.items() if k in valid_keys}
        return self.base.model_copy(update=filtered)

    def _thresholds_from(self, cfg: Settings) -> ThresholdSettingsValues:
        return ThresholdSettingsValues(
            safety_stock_days=cfg.safety_stock_days,
            expiry_warning_window_days=cfg.expiry_warning_window_days,
            forecast_horizon_days=cfg.forecast_horizon_days,
            max_transfer_distance_km=cfg.max_transfer_distance_km,
            transport_cost_per_km_per_unit=cfg.transport_cost_per_km_per_unit,
            vehicle_capacity_units=cfg.vehicle_capacity_units,
        )

    def get_settings_out(self) -> SettingsOut:
        """Return merged settings, defaults, seed version, and last recompute timestamp."""
        row = self._get_row()
        eff = self.get_effective_settings()
        return SettingsOut(
            currency_symbol=eff.currency_symbol,
            ai_explanations_enabled=eff.ai_explanations_enabled,
            gemini_configured=bool(eff.gemini_api_key),
            thresholds=self._thresholds_from(eff),
            defaults=self._thresholds_from(self.base),
            seed_version=eff.seed_version,
            last_recompute_at=row.last_recompute_at,
        )

    def _recompute_and_stamp(self) -> SettingsOut:
        row = self._get_row()
        row.last_recompute_at = datetime.now(timezone.utc)
        self.db.commit()
        eff = self.get_effective_settings()
        invalidate_snapshot_cache(eff.database_url)
        compute_network_snapshot(
            MediSyncRepository(self.db),
            eff,
            force_refresh=True,
            regenerate_transfers=True,
        )
        return self.get_settings_out()

    def update_thresholds(
        self, payload: ThresholdSettingsValues, actor: UserOut
    ) -> SettingsOut:
        """Persist validated threshold overrides, audit log, and recompute network."""
        row = self._get_row()
        overrides = self._read_overrides()
        overrides.update(payload.model_dump())
        row.overrides_json = json.dumps(overrides)
        MediSyncRepository(self.db).write_audit_log(
            entity_type="SETTINGS",
            entity_id="THRESHOLDS",
            action="UPDATE",
            actor=actor.name,
            actor_role=actor.role.value,
            details=payload.model_dump(),
        )
        self.db.commit()
        return self._recompute_and_stamp()

    def reset_thresholds(self, actor: UserOut) -> SettingsOut:
        """Clear threshold overrides back to config.py defaults and recompute."""
        row = self._get_row()
        overrides = self._read_overrides()
        for key in _THRESHOLD_KEYS:
            overrides.pop(key, None)
        row.overrides_json = json.dumps(overrides)
        MediSyncRepository(self.db).write_audit_log(
            entity_type="SETTINGS",
            entity_id="THRESHOLDS",
            action="RESET",
            actor=actor.name,
            actor_role=actor.role.value,
            details={},
        )
        self.db.commit()
        return self._recompute_and_stamp()

    def update_general(
        self, payload: GeneralSettingsUpdate, actor: UserOut
    ) -> SettingsOut:
        """Update general display and AI explanation toggle overrides."""
        row = self._get_row()
        overrides = self._read_overrides()
        overrides.update(payload.model_dump())
        row.overrides_json = json.dumps(overrides)
        MediSyncRepository(self.db).write_audit_log(
            entity_type="SETTINGS",
            entity_id="GENERAL",
            action="UPDATE",
            actor=actor.name,
            actor_role=actor.role.value,
            details=payload.model_dump(),
        )
        self.db.commit()
        invalidate_snapshot_cache(self.base.database_url)
        return self.get_settings_out()

    def reseed_data(self, actor: UserOut) -> SettingsOut:
        """Re-seed simulated SQLite data and recompute network state."""
        eff = self.get_effective_settings()
        seed_database(self.db, settings=eff, force=True)
        MediSyncRepository(self.db).write_audit_log(
            entity_type="DATA",
            entity_id="SEED",
            action="RESEED",
            actor=actor.name,
            actor_role=actor.role.value,
            details={"seed_version": eff.seed_version},
        )
        self.db.commit()
        return self._recompute_and_stamp()
