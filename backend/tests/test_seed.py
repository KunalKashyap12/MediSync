"""Tests for deterministic seeding and canonical Medicine X/Y/Z scenario."""

from pathlib import Path

from app.config import Settings
from app.data.repo import MediSyncRepository, create_session_factory
from app.data.seed import seed_database
from app.schemas import RiskLevel
from app.services.network_snapshot import compute_network_snapshot


def test_seed_canonical_scenario(tmp_path: Path) -> None:
    db_file = tmp_path / "test_seed.db"
    settings = Settings(database_url=f"sqlite:///{db_file}")
    factory = create_session_factory(settings)
    with factory() as db:
        seeded = seed_database(db, settings=settings)
        assert seeded is True
        repo = MediSyncRepository(db)

        facilities = repo.list_facilities()
        medicines = repo.list_medicines()
        assert len(facilities) == 7
        assert len(medicines) == 60
        assert len({m.category for m in medicines}) == 10

        def qty(fac: str, med: str) -> int:
            return sum(b.qty for b in repo.list_batches(fac, med))

        # Canonical X, Y, Z quantities
        assert qty("FAC-A", "MED-X") == 5
        assert qty("FAC-B", "MED-X") == 100
        assert qty("FAC-C", "MED-X") == 20

        assert qty("FAC-A", "MED-Y") == 80
        assert qty("FAC-B", "MED-Y") == 10
        assert qty("FAC-C", "MED-Y") == 15

        assert qty("FAC-A", "MED-Z") == 20
        assert qty("FAC-B", "MED-Z") == 15
        assert qty("FAC-C", "MED-Z") == 120

        history = repo.get_history_pair("FAC-A", "MED-X")
        assert len(history) == settings.history_days

        snapshot = compute_network_snapshot(repo, settings, force_refresh=True)
        med_x_a = snapshot.forecasts[("FAC-A", "MED-X")]
        assert round(med_x_a.days_of_cover) == 4
        assert med_x_a.risk_level == RiskLevel.CRITICAL

        critical_covers = [
            round(fc.days_of_cover, 1)
            for fc in snapshot.forecasts.values()
            if fc.risk_level == RiskLevel.CRITICAL and 2.0 <= fc.days_of_cover <= 6.0
        ]
        assert len(set(critical_covers)) >= 3

        at_risk = [
            a
            for a in snapshot.stockout_alerts
            if a.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
        ]
        assert 8 <= len(at_risk) <= 16

        # Realistic facility stocking subsets: hub nearly all, hospitals ~45, clinics/PHCs ~30
        hub_meds = {b.medicine_id for b in repo.list_batches("FAC-G")}
        hosp_meds = {b.medicine_id for b in repo.list_batches("FAC-A")}
        phc_meds = {b.medicine_id for b in repo.list_batches("FAC-F")}
        assert len(hub_meds) >= 55
        assert 40 <= len(hosp_meds) <= 50
        assert 22 <= len(phc_meds) <= 36
