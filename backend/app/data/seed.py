"""Deterministic synthetic dataset seeder for MediSync (SIMULATED data only)."""

from __future__ import annotations

import logging
import math
from datetime import timedelta
from typing import Any

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.models import (
    ConsumptionHistoryORM,
    FacilityORM,
    InTransitOrderORM,
    InventoryBatchORM,
    MedicineORM,
    SimulationStateORM,
    TransferProposalORM,
    UserORM,
)

logger = logging.getLogger(__name__)

FACILITIES_DATA: list[dict[str, Any]] = [
    {
        "id": "FAC-A",
        "name": "Metro General Hospital",
        "facility_type": "Hospital",
        "lat": 12.9716,
        "lon": 77.5946,
        "storage_capacity": 5000,
        "cold_chain_capable": True,
    },
    {
        "id": "FAC-B",
        "name": "Northside Clinic",
        "facility_type": "Clinic",
        "lat": 13.0358,
        "lon": 77.5970,
        "storage_capacity": 2500,
        "cold_chain_capable": True,
    },
    {
        "id": "FAC-C",
        "name": "Eastgate PHC",
        "facility_type": "PHC",
        "lat": 12.9698,
        "lon": 77.7500,
        "storage_capacity": 1800,
        "cold_chain_capable": True,
    },
    {
        "id": "FAC-D",
        "name": "Westview Community Hospital",
        "facility_type": "Hospital",
        "lat": 12.9900,
        "lon": 77.5100,
        "storage_capacity": 4200,
        "cold_chain_capable": True,
    },
    {
        "id": "FAC-E",
        "name": "Southpoint Maternal Clinic",
        "facility_type": "Clinic",
        "lat": 12.9050,
        "lon": 77.6000,
        "storage_capacity": 2200,
        "cold_chain_capable": True,
    },
    {
        "id": "FAC-F",
        "name": "Riverside Rural PHC",
        "facility_type": "PHC",
        "lat": 13.1100,
        "lon": 77.6500,
        "storage_capacity": 1500,
        "cold_chain_capable": False,
    },
    {
        "id": "FAC-G",
        "name": "Central District Hub",
        "facility_type": "Hospital",
        "lat": 12.9000,
        "lon": 77.6750,
        "storage_capacity": 6000,
        "cold_chain_capable": True,
    },
]


def _med(
    mid: str,
    generic: str,
    category: str,
    form: str,
    strength: str,
    unit: str,
    pack_size: int,
    unit_cost: float,
    shelf_life_days: int,
    lead_time_days: int,
    cold_chain: bool = False,
    criticality: str = "essential",
    demo_tag: str | None = None,
) -> dict[str, Any]:
    return {
        "id": mid,
        "name": f"{generic} {strength}",
        "generic_name": generic,
        "category": category,
        "form": form,
        "strength": strength,
        "unit": unit,
        "pack_size": pack_size,
        "unit_cost": unit_cost,
        "shelf_life_days": shelf_life_days,
        "lead_time_days": lead_time_days,
        "cold_chain": cold_chain,
        "criticality": criticality,
        "is_critical": criticality == "essential",
        "demo_tag": demo_tag,
    }


MEDICINES_DATA: list[dict[str, Any]] = [
    # Canonical Demo X/Y/Z
    _med(
        "MED-X",
        "Amoxicillin",
        "Antibiotics",
        "capsule",
        "500mg",
        "capsules",
        10,
        2.50,
        730,
        7,
        demo_tag="Demo: X",
    ),
    _med(
        "MED-Y",
        "Paracetamol",
        "Analgesics & Antipyretics",
        "tablet",
        "500mg",
        "tablets",
        20,
        0.80,
        1095,
        5,
        demo_tag="Demo: Y",
    ),
    _med(
        "MED-Z",
        "Insulin Glargine",
        "Diabetes",
        "vial",
        "100U/mL",
        "vials",
        5,
        18.00,
        365,
        10,
        cold_chain=True,
        demo_tag="Demo: Z",
    ),
    # 1. Antibiotics (5 more = 6)
    _med("MED-06", "Azithromycin", "Antibiotics", "tablet", "250mg", "tablets", 10, 3.20, 730, 7),
    _med("MED-07", "Ceftriaxone", "Antibiotics", "vial", "1g", "vials", 5, 6.50, 540, 8),
    _med("MED-11", "Ciprofloxacin", "Antibiotics", "tablet", "500mg", "tablets", 10, 2.10, 730, 6),
    _med(
        "MED-15",
        "Doxycycline",
        "Antibiotics",
        "capsule",
        "100mg",
        "capsules",
        10,
        1.75,
        730,
        7,
        criticality="standard",
    ),
    _med(
        "MED-41",
        "Metronidazole",
        "Antibiotics",
        "tablet",
        "400mg",
        "tablets",
        20,
        0.90,
        730,
        5,
        criticality="standard",
    ),
    # 2. Analgesics & Antipyretics (5 more = 6)
    _med(
        "MED-16",
        "Ibuprofen",
        "Analgesics & Antipyretics",
        "tablet",
        "400mg",
        "tablets",
        20,
        0.70,
        1095,
        4,
        criticality="standard",
    ),
    _med(
        "MED-17",
        "Diclofenac",
        "Analgesics & Antipyretics",
        "tablet",
        "50mg",
        "tablets",
        20,
        0.90,
        730,
        5,
        criticality="standard",
    ),
    _med(
        "MED-18",
        "Aspirin",
        "Analgesics & Antipyretics",
        "tablet",
        "75mg",
        "tablets",
        30,
        0.55,
        1095,
        5,
    ),
    _med(
        "MED-19",
        "Tramadol",
        "Analgesics & Antipyretics",
        "capsule",
        "50mg",
        "capsules",
        10,
        1.90,
        730,
        7,
        criticality="standard",
    ),
    _med(
        "MED-42",
        "Ketorolac",
        "Analgesics & Antipyretics",
        "ampoule",
        "30mg/mL",
        "ampoules",
        10,
        2.40,
        730,
        6,
        criticality="standard",
    ),
    # 3. Cardiac (6)
    _med("MED-09", "Amlodipine", "Cardiac", "tablet", "5mg", "tablets", 30, 0.95, 1095, 5),
    _med(
        "MED-14",
        "Atorvastatin",
        "Cardiac",
        "tablet",
        "10mg",
        "tablets",
        30,
        1.40,
        1095,
        6,
        criticality="standard",
    ),
    _med("MED-20", "Enalapril", "Cardiac", "tablet", "5mg", "tablets", 30, 1.15, 1095, 6),
    _med(
        "MED-21",
        "Atenolol",
        "Cardiac",
        "tablet",
        "50mg",
        "tablets",
        30,
        0.85,
        1095,
        5,
        criticality="standard",
    ),
    _med("MED-22", "Furosemide", "Cardiac", "tablet", "40mg", "tablets", 20, 0.75, 1095, 5),
    _med("MED-43", "Clopidogrel", "Cardiac", "tablet", "75mg", "tablets", 14, 2.30, 1095, 6),
    # 4. Diabetes (5 more = 6)
    _med("MED-05", "Metformin", "Diabetes", "tablet", "500mg", "tablets", 30, 1.10, 1095, 6),
    _med(
        "MED-23",
        "Glimepiride",
        "Diabetes",
        "tablet",
        "2mg",
        "tablets",
        30,
        1.30,
        1095,
        6,
        criticality="standard",
    ),
    _med(
        "MED-24",
        "Insulin Regular",
        "Diabetes",
        "vial",
        "100U/mL",
        "vials",
        5,
        14.50,
        365,
        9,
        cold_chain=True,
    ),
    _med(
        "MED-25",
        "Sitagliptin",
        "Diabetes",
        "tablet",
        "100mg",
        "tablets",
        14,
        4.80,
        730,
        7,
        criticality="standard",
    ),
    _med(
        "MED-44",
        "Gliclazide",
        "Diabetes",
        "tablet",
        "80mg",
        "tablets",
        30,
        1.65,
        1095,
        6,
        criticality="standard",
    ),
    # 5. Maternal & Neonatal (6)
    _med(
        "MED-12",
        "Oxytocin",
        "Maternal & Neonatal",
        "ampoule",
        "10 IU",
        "ampoules",
        10,
        4.20,
        365,
        8,
        cold_chain=True,
    ),
    _med(
        "MED-26",
        "Magnesium Sulfate",
        "Maternal & Neonatal",
        "ampoule",
        "500mg/mL",
        "ampoules",
        10,
        2.80,
        730,
        7,
    ),
    _med(
        "MED-27",
        "Misoprostol",
        "Maternal & Neonatal",
        "tablet",
        "200mcg",
        "tablets",
        12,
        3.10,
        730,
        7,
    ),
    _med(
        "MED-28",
        "Ferrous Sulfate",
        "Maternal & Neonatal",
        "tablet",
        "200mg",
        "tablets",
        30,
        0.50,
        1095,
        4,
        criticality="standard",
    ),
    _med(
        "MED-29",
        "Folic Acid",
        "Maternal & Neonatal",
        "tablet",
        "5mg",
        "tablets",
        30,
        0.40,
        1095,
        4,
        criticality="standard",
    ),
    _med(
        "MED-45",
        "Phytomenadione",
        "Maternal & Neonatal",
        "ampoule",
        "1mg/mL",
        "ampoules",
        10,
        3.40,
        730,
        7,
    ),
    # 6. Respiratory (6)
    _med("MED-08", "Salbutamol", "Respiratory", "inhaler", "100mcg", "inhalers", 5, 5.40, 730, 9),
    _med("MED-30", "Budesonide", "Respiratory", "inhaler", "200mcg", "inhalers", 5, 7.20, 730, 8),
    _med(
        "MED-31",
        "Montelukast",
        "Respiratory",
        "tablet",
        "10mg",
        "tablets",
        15,
        1.95,
        730,
        6,
        criticality="standard",
    ),
    _med(
        "MED-32",
        "Cetirizine",
        "Respiratory",
        "tablet",
        "10mg",
        "tablets",
        20,
        0.65,
        1095,
        4,
        criticality="standard",
    ),
    _med("MED-33", "Prednisolone", "Respiratory", "tablet", "5mg", "tablets", 20, 0.80, 1095, 5),
    _med(
        "MED-46",
        "Ipratropium",
        "Respiratory",
        "inhaler",
        "20mcg",
        "inhalers",
        5,
        6.10,
        730,
        8,
        criticality="standard",
    ),
    # 7. Fluids & ORS (6)
    _med(
        "MED-04",
        "Oral Rehydration Salts",
        "Fluids & ORS",
        "sachet",
        "20.5g",
        "sachets",
        25,
        0.45,
        1095,
        4,
    ),
    _med(
        "MED-13",
        "Zinc Sulfate",
        "Fluids & ORS",
        "tablet",
        "20mg",
        "tablets",
        20,
        0.60,
        1095,
        4,
        criticality="standard",
    ),
    _med(
        "MED-34",
        "Normal Saline",
        "Fluids & ORS",
        "bottle",
        "0.9% 500mL",
        "bottles",
        10,
        1.80,
        730,
        5,
    ),
    _med(
        "MED-35", "Ringer's Lactate", "Fluids & ORS", "bottle", "500mL", "bottles", 10, 2.05, 730, 5
    ),
    _med("MED-47", "Dextrose 5%", "Fluids & ORS", "bottle", "500mL", "bottles", 10, 1.95, 730, 5),
    _med(
        "MED-48",
        "Potassium Chloride",
        "Fluids & ORS",
        "ampoule",
        "15% 10mL",
        "ampoules",
        10,
        1.60,
        730,
        6,
    ),
    # 8. Vaccines & Biologicals (6)
    _med(
        "MED-36",
        "Anti-Snake Venom",
        "Vaccines & Biologicals",
        "vial",
        "10mL",
        "vials",
        5,
        22.00,
        540,
        12,
        cold_chain=True,
    ),
    _med(
        "MED-37",
        "Tetanus Toxoid",
        "Vaccines & Biologicals",
        "vial",
        "0.5mL",
        "vials",
        10,
        3.50,
        365,
        10,
        cold_chain=True,
    ),
    _med(
        "MED-38",
        "Hepatitis B Vaccine",
        "Vaccines & Biologicals",
        "vial",
        "1mL",
        "vials",
        10,
        5.20,
        365,
        10,
        cold_chain=True,
    ),
    _med(
        "MED-39",
        "Rabies Vaccine",
        "Vaccines & Biologicals",
        "vial",
        "1mL",
        "vials",
        5,
        12.00,
        365,
        12,
        cold_chain=True,
    ),
    _med(
        "MED-40",
        "Influenza Vaccine",
        "Vaccines & Biologicals",
        "syringe",
        "0.5mL",
        "syringes",
        10,
        9.50,
        365,
        10,
        cold_chain=True,
        criticality="standard",
    ),
    _med(
        "MED-49",
        "BCG Vaccine",
        "Vaccines & Biologicals",
        "vial",
        "0.5mL",
        "vials",
        10,
        4.10,
        365,
        10,
        cold_chain=True,
    ),
    # 9. Gastro (6)
    _med(
        "MED-10",
        "Omeprazole",
        "Gastro",
        "capsule",
        "20mg",
        "capsules",
        20,
        1.25,
        730,
        5,
        criticality="standard",
    ),
    _med("MED-50", "Pantoprazole", "Gastro", "tablet", "40mg", "tablets", 15, 1.60, 730, 5),
    _med("MED-51", "Ondansetron", "Gastro", "tablet", "4mg", "tablets", 10, 1.45, 730, 5),
    _med(
        "MED-52",
        "Domperidone",
        "Gastro",
        "tablet",
        "10mg",
        "tablets",
        20,
        0.75,
        1095,
        4,
        criticality="standard",
    ),
    _med(
        "MED-53",
        "Loperamide",
        "Gastro",
        "capsule",
        "2mg",
        "capsules",
        20,
        0.55,
        1095,
        4,
        criticality="standard",
    ),
    _med(
        "MED-54",
        "Lactulose",
        "Gastro",
        "bottle",
        "100mL",
        "bottles",
        5,
        3.80,
        730,
        6,
        criticality="standard",
    ),
    # 10. Emergency (6)
    _med("MED-55", "Epinephrine", "Emergency", "ampoule", "1mg/mL", "ampoules", 10, 2.90, 540, 7),
    _med("MED-56", "Atropine", "Emergency", "ampoule", "0.6mg/mL", "ampoules", 10, 1.85, 730, 7),
    _med("MED-57", "Naloxone", "Emergency", "ampoule", "0.4mg/mL", "ampoules", 5, 8.50, 730, 9),
    _med("MED-58", "Diazepam", "Emergency", "ampoule", "5mg/mL", "ampoules", 10, 2.15, 730, 8),
    _med("MED-59", "Hydrocortisone", "Emergency", "vial", "100mg", "vials", 10, 3.40, 730, 7),
    _med(
        "MED-60",
        "Tranexamic Acid",
        "Emergency",
        "ampoule",
        "500mg/5mL",
        "ampoules",
        10,
        4.10,
        730,
        7,
    ),
]

# Canonical (facility, medicine) batch overrides so the demo scenario is exact.
CANONICAL_BATCHES: dict[tuple[str, str], list[tuple[str, int, int]]] = {
    # (facility_id, medicine_id): [(batch_suffix, qty, days_to_expiry), ...]
    ("FAC-A", "MED-X"): [("A1", 5, 90)],
    ("FAC-B", "MED-X"): [("B1", 60, 25), ("B2", 40, 150)],
    ("FAC-C", "MED-X"): [("C1", 20, 120)],
    ("FAC-A", "MED-Y"): [("A1", 50, 140), ("A2", 30, 35)],
    ("FAC-B", "MED-Y"): [("B1", 10, 80)],
    ("FAC-C", "MED-Y"): [("C1", 15, 100)],
    ("FAC-A", "MED-Z"): [("A1", 20, 95)],
    ("FAC-B", "MED-Z"): [("B1", 15, 75)],
    ("FAC-C", "MED-Z"): [("C1", 70, 28), ("C2", 50, 160)],
    # Additional interesting non-canonical pairs for a rich network heatmap
    ("FAC-D", "MED-04"): [("D1", 12, 60)],
    ("FAC-G", "MED-04"): [("G1", 180, 24), ("G2", 120, 140)],
    ("FAC-E", "MED-12"): [("E1", 6, 45)],
    ("FAC-G", "MED-12"): [("G1", 90, 30), ("G2", 60, 150)],
    ("FAC-F", "MED-07"): [("F1", 4, 70)],
    ("FAC-D", "MED-07"): [("D1", 48, 26), ("D2", 40, 130)],
}

# Target recent daily demand rates for canonical pairs so stockout/expiry math aligns cleanly.
CANONICAL_BASE_DEMAND: dict[tuple[str, str], float] = {
    ("FAC-A", "MED-X"): 1.25,  # 5 units / 1.25 = 4.0 days of cover
    ("FAC-B", "MED-X"): 1.10,  # 25d * 1.10 = 27.5 consumed -> ~32.5 units at risk in 60u lot
    ("FAC-C", "MED-X"): 1.10,  # 20 / 1.10 = 18.2 days of cover
    ("FAC-A", "MED-Y"): 1.50,  # 80 / 1.50 = 53.3 days (surplus)
    ("FAC-B", "MED-Y"): 2.20,  # 10 / 2.20 = 4.5 days (critical)
    ("FAC-C", "MED-Y"): 1.15,  # 15 / 1.15 = 13.0 days
    ("FAC-A", "MED-Z"): 1.60,  # 20 / 1.60 = 12.5 days (high)
    ("FAC-B", "MED-Z"): 1.90,  # 15 / 1.90 = 7.9 days (critical)
    ("FAC-C", "MED-Z"): 1.20,  # 28d * 1.20 = 33.6 -> ~36 units at risk in 70u lot
    ("FAC-D", "MED-04"): 5.45,  # 12 / 5.45 = ~2.2 days (critical)
    ("FAC-G", "MED-04"): 2.20,  # surplus + expiring lot
    ("FAC-E", "MED-12"): 1.95,  # 6 / 1.95 = ~3.1 days (critical)
    ("FAC-G", "MED-12"): 1.10,  # surplus + expiring lot
    ("FAC-F", "MED-07"): 0.72,  # 4 / 0.72 = ~5.6 days (critical)
    ("FAC-D", "MED-07"): 0.90,  # surplus + expiring lot
    ("FAC-D", "MED-08"): 2.40,
    ("FAC-G", "MED-20"): 2.60,
    ("FAC-E", "MED-34"): 2.10,
    ("FAC-A", "MED-55"): 1.80,
}

EXTRA_LOW_STOCK_COVER: dict[tuple[str, str], int] = {
    ("FAC-D", "MED-08"): 10,  # ~10d cover (HIGH vs 9d LT + 7d safety)
    ("FAC-G", "MED-20"): 8,  # ~8d cover (HIGH vs 6d LT + 7d safety)
    ("FAC-E", "MED-34"): 7,  # ~7d cover (HIGH vs 5d LT + 7d safety)
    ("FAC-A", "MED-55"): 5,  # ~5d cover (CRITICAL vs 7d LT)
}


def _is_facility_stocked(
    f_id: str,
    fac_type: str,
    fac_cold_chain: bool,
    m_idx: int,
    med: dict[str, Any],
) -> bool:
    m_id = str(med["id"])
    if (f_id, m_id) in CANONICAL_BATCHES or (f_id, m_id) in CANONICAL_BASE_DEMAND:
        return True
    if bool(med["cold_chain"]) and not fac_cold_chain:
        return False
    if f_id == "FAC-G":  # Hub stocks nearly all (~58/60)
        return m_idx < 58
    if fac_type == "Hospital":  # Hospitals stock ~45/60
        return m_idx % 4 != 3 or (f_id, m_id) in EXTRA_LOW_STOCK_COVER
    # Clinics & PHCs stock ~30/60
    return (m_idx + int(ord(f_id[-1]))) % 2 == 0 or (f_id, m_id) in EXTRA_LOW_STOCK_COVER


def _facility_scale(facility_type: str) -> float:
    return {"Hospital": 2.4, "Clinic": 1.4, "PHC": 0.9}.get(facility_type, 1.0)


def _generate_daily_series(
    rng: np.random.Generator,
    base_rate: float,
    history_days: int,
    facility_idx: int,
    medicine_idx: int,
    category: str,
    preserve_recent_level: bool,
) -> list[float]:
    """Generate 365d synthetic consumption with category seasonality, trend, noise, and spikes."""
    series: list[float] = []
    trend_slope = 0.0 if preserve_recent_level else 0.0004 * ((medicine_idx % 3) + 1)

    spikes = [
        (history_days - 240, history_days - 228, 1.55),
        (history_days - 130, history_days - 120, 1.65),
        (history_days - 48, history_days - 40, 1.45 if not preserve_recent_level else 1.25),
    ]

    for day_idx in range(history_days):
        dow = day_idx % 7
        weekly = 1.0 + (
            0.05 if category in ("Maternal & Neonatal", "Cardiac") else 0.14
        ) * math.sin(2.0 * math.pi * dow / 7.0)
        annual_phase = 2.0 * math.pi * day_idx / 365.0
        cat_wave = 1.0
        if not preserve_recent_level:
            if category == "Respiratory":
                cat_wave = 1.0 + 0.25 * math.cos(annual_phase)
            elif category == "Fluids & ORS":
                cat_wave = 1.0 + 0.22 * math.sin(annual_phase)
            elif category == "Vaccines & Biologicals" and day_idx % 60 < 5:
                cat_wave = 1.35

        trend = 1.0 + trend_slope * (day_idx - history_days + 30)
        spike_mult = 1.0
        if (facility_idx + medicine_idx) % 2 == 0 and category != "Maternal & Neonatal":
            for start, end, mult in spikes:
                if start <= day_idx <= end:
                    spike_mult = mult
                    break

        noise_scale = 0.04 if category == "Maternal & Neonatal" else 0.08
        noise = float(rng.normal(0.0, noise_scale * base_rate))
        val = max(0.2, base_rate * weekly * cat_wave * trend * spike_mult + noise)
        series.append(round(val, 2))
    return series


DEMO_USERS: list[dict[str, str | None]] = [
    {
        "id": "USR-ADMIN",
        "email": "priya.sharma@medisync.demo",
        "name": "Priya Sharma",
        "role": "NETWORK_ADMIN",
        "facility_id": None,
    },
    {
        "id": "USR-MGR-A",
        "email": "rahul.verma@medisync.demo",
        "name": "Rahul Verma",
        "role": "FACILITY_MANAGER",
        "facility_id": "FAC-A",
    },
    {
        "id": "USR-PHARM-B",
        "email": "anita.singh@medisync.demo",
        "name": "Anita Singh",
        "role": "PHARMACIST",
        "facility_id": "FAC-B",
    },
]


def _seed_demo_users(session: Session, cfg: Settings) -> None:
    from app.services.auth import hash_password, verify_password

    passwords_by_role = {
        "NETWORK_ADMIN": cfg.demo_admin_password or cfg.demo_password,
        "FACILITY_MANAGER": cfg.demo_manager_password or cfg.demo_password,
        "PHARMACIST": cfg.demo_password,
    }
    for u in DEMO_USERS:
        password = passwords_by_role[str(u["role"])]
        if not password:
            continue
        existing = session.get(UserORM, str(u["id"]))
        if existing is None:
            session.add(
                UserORM(
                    id=str(u["id"]),
                    email=str(u["email"]),
                    name=str(u["name"]),
                    role=str(u["role"]),
                    facility_id=u["facility_id"],
                    password_hash=hash_password(password),
                    is_active=True,
                )
            )
        elif not verify_password(password, existing.password_hash):
            existing.password_hash = hash_password(password)
    session.commit()


def seed_database(session: Session, settings: Settings | None = None, force: bool = False) -> bool:
    """Seed SQLite database deterministically if empty (or when force=True)."""
    cfg = settings or get_settings()
    _seed_demo_users(session, cfg)
    existing_count = session.scalar(select(func.count(FacilityORM.id))) or 0
    if existing_count > 0 and not force:
        return False

    if force:
        session.query(ConsumptionHistoryORM).delete()
        session.query(InventoryBatchORM).delete()
        session.query(InTransitOrderORM).delete()
        session.query(TransferProposalORM).delete()
        session.query(FacilityORM).delete()
        session.query(MedicineORM).delete()
        session.query(SimulationStateORM).delete()
        session.commit()

    rng = np.random.default_rng(cfg.seed_random_state)
    ref_date = cfg.reference_date
    start_date = ref_date - timedelta(days=cfg.history_days - 1)

    for fac in FACILITIES_DATA:
        session.add(FacilityORM(**fac))
    for med in MEDICINES_DATA:
        session.add(MedicineORM(**med))

    session.add(
        SimulationStateORM(
            id=1,
            active=False,
            event_type=None,
            facility_id=None,
            medicine_id=None,
            demand_multiplier=1.0,
            extra_lead_time_days=0,
        )
    )
    session.flush()

    history_rows: list[dict[str, Any]] = []
    batch_rows: list[dict[str, Any]] = []
    transit_rows: list[dict[str, Any]] = []

    for f_idx, fac in enumerate(FACILITIES_DATA):
        f_id = str(fac["id"])
        f_scale = _facility_scale(str(fac["facility_type"]))

        for m_idx, med in enumerate(MEDICINES_DATA):
            m_id = str(med["id"])
            if not _is_facility_stocked(
                f_id, str(fac["facility_type"]), bool(fac["cold_chain_capable"]), m_idx, med
            ):
                continue
            unit_cost = float(med["unit_cost"])
            key = (f_id, m_id)

            if key in CANONICAL_BASE_DEMAND:
                base_rate = CANONICAL_BASE_DEMAND[key]
                preserve_recent = True
            else:
                base_rate = round(
                    max(0.6, f_scale * (0.9 + 0.25 * ((m_idx * 3 + f_idx) % 5))),
                    2,
                )
                preserve_recent = False

            daily_vals = _generate_daily_series(
                rng=rng,
                base_rate=base_rate,
                history_days=cfg.history_days,
                facility_idx=f_idx,
                medicine_idx=m_idx,
                category=str(med["category"]),
                preserve_recent_level=preserve_recent,
            )

            for d_offset, qty_val in enumerate(daily_vals):
                history_rows.append(
                    {
                        "facility_id": f_id,
                        "medicine_id": m_id,
                        "date": start_date + timedelta(days=d_offset),
                        "qty": qty_val,
                    }
                )

            if key in CANONICAL_BATCHES:
                for suffix, qty, exp_days in CANONICAL_BATCHES[key]:
                    batch_rows.append(
                        {
                            "batch_id": f"B-{m_id.split('-')[1]}-{suffix}",
                            "facility_id": f_id,
                            "medicine_id": m_id,
                            "qty": qty,
                            "expiry_date": ref_date + timedelta(days=exp_days),
                            "unit_cost": unit_cost,
                        }
                    )
            else:
                # Realistic safe stock profiles (44-85d) with 2-4 batches & varied expiry
                cover_days = EXTRA_LOW_STOCK_COVER.get(key, 44 + ((f_idx * 11 + m_idx * 13) % 42))
                total_qty = max(10, int(round(base_rate * cover_days)))
                num_batches = 2 + ((f_idx + m_idx) % 3)  # 2 to 4 batches
                weights = [0.40, 0.35, 0.15, 0.10][:num_batches]
                w_sum = sum(weights)
                allocated = 0
                for b_idx, w in enumerate(weights):
                    if b_idx == num_batches - 1:
                        b_qty = max(1, total_qty - allocated)
                    else:
                        b_qty = max(1, int(round(total_qty * (w / w_sum))))
                        allocated += b_qty
                    if b_idx == 0 and (f_idx + m_idx) % 7 == 0 and key not in EXTRA_LOW_STOCK_COVER:
                        exp_days = 26 + ((f_idx + m_idx) % 16)
                    else:
                        exp_days = 85 + b_idx * 65 + ((f_idx * 3 + m_idx) % 55)
                    batch_rows.append(
                        {
                            "batch_id": f"B-{f_id[-1]}{m_id[-2:]}-{b_idx + 1}",
                            "facility_id": f_id,
                            "medicine_id": m_id,
                            "qty": b_qty,
                            "expiry_date": ref_date + timedelta(days=exp_days),
                            "unit_cost": unit_cost,
                        }
                    )

            # Seed realistic in-transit orders on select non-canonical pairs
            if (f_idx + m_idx) % 13 == 0 and key not in CANONICAL_BATCHES:
                transit_rows.append(
                    {
                        "facility_id": f_id,
                        "medicine_id": m_id,
                        "qty": int(med["pack_size"]) * 2,
                        "expected_arrival_date": ref_date + timedelta(days=3),
                    }
                )

    session.bulk_insert_mappings(ConsumptionHistoryORM, history_rows)
    session.bulk_insert_mappings(InventoryBatchORM, batch_rows)
    if transit_rows:
        session.bulk_insert_mappings(InTransitOrderORM, transit_rows)
    session.commit()
    logger.info(
        "Seeded MediSync DB: %d facilities, %d medicines, %d history rows, %d batches",
        len(FACILITIES_DATA),
        len(MEDICINES_DATA),
        len(history_rows),
        len(batch_rows),
    )
    return True
