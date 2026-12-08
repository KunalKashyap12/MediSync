"""Netted supplier procurement planner respecting redistribution inflows and pack sizes."""

from __future__ import annotations

from app.config import Settings
from app.core.utils import round_to_pack_size
from app.data.models import FacilityORM, MedicineORM, TransferProposalORM
from app.schemas import ProcurementRecommendationOut, ProcurementUrgency
from app.services.forecast import ForecastResult


def _forecast_window_sum(fc: ForecastResult, window_days: int) -> float:
    if window_days <= len(fc.forecast_points):
        return round(sum(p.predicted for p in fc.forecast_points[:window_days]), 2)
    base = sum(p.predicted for p in fc.forecast_points)
    extra_days = window_days - len(fc.forecast_points)
    return round(base + extra_days * fc.avg_daily_demand, 2)


def generate_procurement_plan(
    *,
    facilities: dict[str, FacilityORM],
    medicines: dict[str, MedicineORM],
    forecasts: dict[tuple[str, str], ForecastResult],
    in_transit_map: dict[tuple[str, str], int],
    pending_transfers: list[TransferProposalORM],
    settings: Settings,
) -> list[ProcurementRecommendationOut]:
    """Compute pack-rounded supplier orders after netting stock, transit, and transfers."""
    inflow_map: dict[tuple[str, str], int] = {}
    for trf in pending_transfers:
        if trf.status == "PENDING":
            key = (trf.to_facility_id, trf.medicine_id)
            inflow_map[key] = inflow_map.get(key, 0) + trf.qty

    plan: list[ProcurementRecommendationOut] = []
    for (f_id, m_id), fc in forecasts.items():
        fac = facilities[f_id]
        med = medicines[m_id]

        window_days = fc.effective_lead_time_days + settings.review_period_days
        demand_window = _forecast_window_sum(fc, window_days)
        safety_units = round(settings.safety_stock_days * fc.avg_daily_demand, 1)
        in_transit = in_transit_map.get((f_id, m_id), 0)
        redistribution_inflow = inflow_map.get((f_id, m_id), 0)

        gross_need = demand_window + safety_units - fc.usable_stock - in_transit
        net_need = gross_need - redistribution_inflow
        recommended_qty = round_to_pack_size(net_need, med.pack_size)
        covered_by_redistribution = (
            recommended_qty == 0 and gross_need > 0 and redistribution_inflow > 0
        )

        if recommended_qty <= 0 and not covered_by_redistribution:
            continue

        if recommended_qty > 0 and fc.days_of_cover <= fc.effective_lead_time_days:
            urgency = ProcurementUrgency.IMMEDIATE
        elif (
            recommended_qty > 0
            and fc.days_of_cover <= fc.effective_lead_time_days + settings.safety_stock_days
        ):
            urgency = ProcurementUrgency.SOON
        else:
            urgency = ProcurementUrgency.ROUTINE

        plan.append(
            ProcurementRecommendationOut(
                facility_id=f_id,
                facility_name=fac.name,
                medicine_id=m_id,
                medicine_name=med.name,
                on_hand_usable=fc.usable_stock,
                in_transit_qty=in_transit,
                redistribution_inflow_qty=redistribution_inflow,
                forecast_demand_window=demand_window,
                safety_stock_units=safety_units,
                recommended_qty=recommended_qty,
                pack_size=med.pack_size,
                estimated_cost=round(recommended_qty * med.unit_cost, 2),
                lead_time_days=fc.effective_lead_time_days,
                days_of_cover=fc.days_of_cover,
                urgency=urgency,
                covered_by_redistribution=covered_by_redistribution,
            )
        )

    urgency_rank = {
        ProcurementUrgency.IMMEDIATE: 0,
        ProcurementUrgency.SOON: 1,
        ProcurementUrgency.ROUTINE: 2,
    }
    plan.sort(
        key=lambda r: (
            urgency_rank[r.urgency],
            r.days_of_cover,
            -r.recommended_qty,
        )
    )
    return plan
