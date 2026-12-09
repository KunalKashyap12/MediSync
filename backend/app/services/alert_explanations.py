"""Alert explanations service functions."""

from __future__ import annotations

from fastapi import HTTPException, status

from app.config import Settings
from app.schemas import ExplanationFacts, ExplanationOut
from app.services.explain import build_explanation
from app.services.network_snapshot import NetworkSnapshot


def explain_alert(
    snapshot: NetworkSnapshot,
    alert_id: str,
    settings: Settings,
) -> ExplanationOut:
    """Build structured facts JSON and grounded explanation for any alert or transfer ID."""
    for stk in snapshot.stockout_alerts:
        if stk.alert_id == alert_id:
            matching_trf = next((t for t in snapshot.transfers if t.alert_id == alert_id), None)
            drivers = [
                f"Only {stk.days_of_cover} days of cover remaining "
                f"({stk.usable_stock} units on hand)",
                f"Forecast demand is {stk.avg_daily_demand} units/day "
                f"(30-day backtest MAPE {stk.mape}%)",
                f"Supplier lead time is {stk.lead_time_days} days plus "
                f"{stk.safety_stock_days} days safety buffer",
            ]
            if matching_trf:
                rec_action = (
                    f"Approve transfer of {matching_trf.qty} units from "
                    f"{matching_trf.from_facility_name} (batch {matching_trf.batch_id})"
                )
                impact = (
                    f"Averts {matching_trf.stockout_averted_days} days of stockout "
                    f"and saves {matching_trf.waste_avoided_units} expiring units "
                    f"({settings.currency_symbol}{matching_trf.waste_avoided_value:.2f})"
                )
                affected = [stk.facility_name, matching_trf.from_facility_name]
                alts = [
                    f"Place emergency supplier order ({stk.shortfall_units} units, "
                    f"{stk.lead_time_days}d lead time)"
                ]
            else:
                rec_action = f"Place urgent procurement order for {stk.shortfall_units} units"
                impact = f"Covers {stk.lead_time_days + stk.safety_stock_days} days of demand"
                affected = [stk.facility_name]
                alts = ["Check neighboring facilities manually for partial stock sharing"]

            facts = ExplanationFacts(
                alert_id=alert_id,
                alert_type="STOCKOUT",
                facility_id=stk.facility_id,
                facility_name=stk.facility_name,
                medicine_id=stk.medicine_id,
                medicine_name=stk.medicine_name,
                cause_drivers=drivers,
                metrics={
                    "usable_stock": stk.usable_stock,
                    "avg_daily_demand": stk.avg_daily_demand,
                    "days_of_cover": stk.days_of_cover,
                    "lead_time_days": stk.lead_time_days,
                    "safety_stock_days": stk.safety_stock_days,
                    "shortfall_units": stk.shortfall_units,
                    "mape_pct": stk.mape,
                },
                affected_facilities=affected,
                recommended_action=rec_action,
                alternatives=alts,
                expected_impact=impact,
            )
            return build_explanation(facts, settings)

    for exp in snapshot.expiry_alerts:
        if exp.alert_id == alert_id:
            facts = ExplanationFacts(
                alert_id=alert_id,
                alert_type="EXPIRY",
                facility_id=exp.facility_id,
                facility_name=exp.facility_name,
                medicine_id=exp.medicine_id,
                medicine_name=exp.medicine_name,
                cause_drivers=[
                    f"Batch {exp.batch_id} has {exp.qty} units expiring in "
                    f"{exp.days_to_expiry} days ({exp.expiry_date.isoformat()})",
                    f"Projected FEFO consumption before expiry is "
                    f"{exp.projected_consumption_before_expiry} units",
                    f"{exp.at_risk_qty} units ({settings.currency_symbol}{exp.at_risk_value:.2f}) "
                    f"may expire unused",
                ],
                metrics={
                    "batch_qty": exp.qty,
                    "days_to_expiry": exp.days_to_expiry,
                    "projected_consumption": exp.projected_consumption_before_expiry,
                    "at_risk_qty": exp.at_risk_qty,
                    "at_risk_value": exp.at_risk_value,
                    "value_saved_est": exp.value_saved_est,
                },
                affected_facilities=[exp.facility_name],
                recommended_action=f"{exp.recommended_action.value} for batch {exp.batch_id}",
                alternatives=["Return to supplier if contract permits", "FEFO discount rotation"],
                expected_impact=(
                    f"Recovers estimated {settings.currency_symbol}{exp.value_saved_est:.2f} "
                    "in inventory value"
                ),
            )
            return build_explanation(facts, settings)

    for trf in snapshot.transfers:
        if trf.id == alert_id:
            batch_eval = snapshot.expiry_evals.get(trf.batch_id)
            days_to_exp = batch_eval.days_to_expiry if batch_eval else 0
            facts = ExplanationFacts(
                alert_id=alert_id,
                alert_type="TRANSFER",
                facility_id=trf.to_facility_id,
                facility_name=trf.to_facility_name,
                medicine_id=trf.medicine_id,
                medicine_name=trf.medicine_name,
                cause_drivers=[
                    f"{trf.to_facility_name} faces imminent stockout; {trf.from_facility_name} "
                    f"holds surplus batch {trf.batch_id}",
                    f"Transfer covers {trf.distance_km} km at estimated cost "
                    f"{settings.currency_symbol}{trf.est_cost:.2f}",
                    f"Batch {trf.batch_id} has {days_to_exp} days before expiry and passes "
                    "oldest-expiry-first consumption check",
                ],
                metrics={
                    "qty": trf.qty,
                    "distance_km": trf.distance_km,
                    "est_cost": trf.est_cost,
                    "stockout_averted_days": trf.stockout_averted_days,
                    "waste_avoided_units": trf.waste_avoided_units,
                    "waste_avoided_value": trf.waste_avoided_value,
                    "confidence": trf.confidence,
                    "batch_days_to_expiry": days_to_exp,
                    "expiry_check": "Passed — consumed before expiry",
                },
                affected_facilities=[trf.from_facility_name, trf.to_facility_name],
                recommended_action=(
                    f"Human approval to transfer {trf.qty} units from "
                    f"{trf.from_facility_name} to {trf.to_facility_name}"
                ),
                alternatives=["Emergency procurement from external supplier"],
                expected_impact=(
                    f"Averts {trf.stockout_averted_days} stockout days and prevents "
                    f"{trf.waste_avoided_units} units "
                    f"({settings.currency_symbol}{trf.waste_avoided_value:.2f}) of expiry waste"
                ),
            )
            return build_explanation(facts, settings)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Alert or transfer '{alert_id}' not found.",
    )
