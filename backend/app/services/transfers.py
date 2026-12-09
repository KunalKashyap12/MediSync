"""Transfers service functions."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.config import Settings
from app.data.models import InventoryBatchORM
from app.data.repo import MediSyncRepository
from app.schemas import (
    CreateTransferProposalRequest,
    NearbySourcesResponse,
    TransferDecisionRequest,
    TransferDecisionResponse,
    TransferProposalOut,
    TransferStatus,
    UserOut,
    UserRole,
)
from app.services.network_snapshot import (
    NetworkSnapshot,
    compute_network_snapshot,
    invalidate_snapshot_cache,
    proposal_to_schema,
    unique_proposal_ids,
)
from app.services.redistribution import (
    build_transfer_proposal_from_arc,
    evaluate_donor_to_receiver,
    evaluate_nearby_sources,
)


def decide_transfer(
    repo: MediSyncRepository,
    transfer_id: str,
    decision: TransferStatus,
    req: TransferDecisionRequest,
    settings: Settings,
    acting_user: UserOut | None = None,
) -> TransferDecisionResponse:
    """Approve or reject a pending transfer proposal, updating simulated stock & audit log."""
    proposal = repo.get_transfer(transfer_id)
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transfer proposal {transfer_id} not found.",
        )
    if (
        acting_user is not None
        and acting_user.role == UserRole.FACILITY_MANAGER
        and acting_user.facility_id not in (proposal.from_facility_id, proposal.to_facility_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Facility managers may only decide transfers involving their own facility.",
        )
    if proposal.status != TransferStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transfer proposal {transfer_id} already {proposal.status}.",
        )

    now_utc = datetime.now(timezone.utc)
    if decision == TransferStatus.APPROVED:
        src_batch = repo.db.get(InventoryBatchORM, proposal.batch_id)
        if src_batch is None or src_batch.qty < proposal.qty:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Source batch {proposal.batch_id} has insufficient stock.",
            )
        src_batch.qty -= proposal.qty
        dest_batch_id = f"{proposal.batch_id}-T-{proposal.to_facility_id.split('-')[-1]}"
        dest_batch = repo.db.get(InventoryBatchORM, dest_batch_id)
        if dest_batch is None:
            repo.db.add(
                InventoryBatchORM(
                    batch_id=dest_batch_id,
                    facility_id=proposal.to_facility_id,
                    medicine_id=proposal.medicine_id,
                    qty=proposal.qty,
                    expiry_date=src_batch.expiry_date,
                    unit_cost=src_batch.unit_cost,
                )
            )
        else:
            dest_batch.qty += proposal.qty

    actor_name = acting_user.name if acting_user else req.decided_by
    actor_role = acting_user.role.value if acting_user else UserRole.NETWORK_ADMIN.value

    proposal.status = decision.value
    proposal.decided_at = now_utc
    proposal.decided_by = f"{actor_name} ({actor_role})"

    audit = repo.write_audit_log(
        entity_type="TRANSFER",
        entity_id=proposal.id,
        action=decision.value,
        actor=actor_name,
        actor_role=actor_role,
        details={
            "from_facility_id": proposal.from_facility_id,
            "to_facility_id": proposal.to_facility_id,
            "medicine_id": proposal.medicine_id,
            "batch_id": proposal.batch_id,
            "qty": proposal.qty,
            "note": req.note,
        },
    )
    repo.db.commit()
    invalidate_snapshot_cache(settings.database_url)

    facilities = {f.id: f for f in repo.list_facilities()}
    medicines = {m.id: m for m in repo.list_medicines()}
    return TransferDecisionResponse(
        proposal=proposal_to_schema(proposal, facilities, medicines),
        audit_log_id=audit.id,
        message=f"Transfer {proposal.id} {decision.value.lower()} by {actor_name} ({actor_role}).",
    )


def get_nearby_sources(
    snapshot: NetworkSnapshot,
    facility_id: str,
    medicine_id: str,
    settings: Settings,
) -> NearbySourcesResponse:
    """Return all candidate donor stockists for a receiver facility and medicine."""
    if facility_id not in snapshot.facilities or medicine_id not in snapshot.medicines:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown facility ({facility_id}) or medicine ({medicine_id}).",
        )

    med = snapshot.medicines[medicine_id]
    receiver_fac = snapshot.facilities[facility_id]
    batches_by_fac: dict[str, list[InventoryBatchORM]] = {}
    for b in snapshot.batches:
        if b.medicine_id == medicine_id and b.qty > 0:
            batches_by_fac.setdefault(b.facility_id, []).append(b)

    forecasts_by_fac = {
        f_id: fc for (f_id, m_id), fc in snapshot.forecasts.items() if m_id == medicine_id
    }

    candidates = evaluate_nearby_sources(
        receiver_facility=receiver_fac,
        medicine=med,
        facilities=snapshot.facilities,
        batches_by_fac=batches_by_fac,
        forecasts_by_fac=forecasts_by_fac,
        expiry_evals=snapshot.expiry_evals,
        current_proposals=snapshot.transfers,
        settings=settings,
    )

    return NearbySourcesResponse(
        receiver_facility_id=receiver_fac.id,
        receiver_name=receiver_fac.name,
        medicine_id=med.id,
        medicine_name=med.name,
        distance_rings_km=list(settings.distance_rings_km),
        candidates=candidates,
    )


def create_transfer_proposal(
    repo: MediSyncRepository,
    req: CreateTransferProposalRequest,
    settings: Settings,
    acting_user: UserOut | None = None,
) -> TransferProposalOut:
    """Create a pending human-reviewed transfer proposal from an eligible candidate source."""
    if (
        acting_user is not None
        and acting_user.role == UserRole.FACILITY_MANAGER
        and acting_user.facility_id not in (req.from_facility_id, req.to_facility_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Facility managers may only propose transfers involving their own facility.",
        )

    if req.from_facility_id == req.to_facility_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source and receiving facilities must differ.",
        )

    snapshot = compute_network_snapshot(repo, settings)
    if (
        req.from_facility_id not in snapshot.facilities
        or req.to_facility_id not in snapshot.facilities
        or req.medicine_id not in snapshot.medicines
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown facility or medicine for transfer proposal.",
        )

    for existing in repo.list_transfers(status=TransferStatus.PENDING.value):
        if (
            existing.from_facility_id == req.from_facility_id
            and existing.to_facility_id == req.to_facility_id
            and existing.medicine_id == req.medicine_id
        ):
            return proposal_to_schema(existing, snapshot.facilities, snapshot.medicines)

    med = snapshot.medicines[req.medicine_id]
    donor_fac = snapshot.facilities[req.from_facility_id]
    receiver_fac = snapshot.facilities[req.to_facility_id]
    donor_batches = [
        b
        for b in snapshot.batches
        if b.facility_id == req.from_facility_id and b.medicine_id == req.medicine_id and b.qty > 0
    ]
    receiver_batches = [
        b
        for b in snapshot.batches
        if b.facility_id == req.to_facility_id and b.medicine_id == req.medicine_id and b.qty > 0
    ]
    donor_fc = snapshot.forecasts.get((req.from_facility_id, req.medicine_id))
    receiver_fc = snapshot.forecasts.get((req.to_facility_id, req.medicine_id))
    receiver_deficit = receiver_fc.target_shortfall_units if receiver_fc else 0

    result = evaluate_donor_to_receiver(
        medicine=med,
        donor_facility=donor_fac,
        receiver_facility=receiver_fac,
        donor_fc=donor_fc,
        receiver_fc=receiver_fc,
        donor_batches=donor_batches,
        receiver_batches=receiver_batches,
        receiver_deficit=receiver_deficit,
        expiry_evals=snapshot.expiry_evals,
        settings=settings,
    )
    if not result.eligible or not result.arcs:
        reason = result.exclusion_reason.value if result.exclusion_reason else "INELIGIBLE"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Candidate source {req.from_facility_id} is ineligible ({reason}).",
        )

    arc = result.arcs[0]
    qty = min(req.qty, arc.max_qty) if req.qty is not None else arc.max_qty
    if qty < settings.min_transfer_qty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transfer quantity must be at least {settings.min_transfer_qty} units.",
        )

    proposal = build_transfer_proposal_from_arc(
        arc=arc,
        qty=qty,
        medicine=med,
        receiver_fc=receiver_fc,
        settings=settings,
    )
    existing_ids = {t.id for t in repo.list_transfers()}
    proposal = unique_proposal_ids([proposal], existing_ids)[0]

    repo.db.add(proposal)
    actor_name = acting_user.name if acting_user else "Network Coordinator"
    actor_role = acting_user.role.value if acting_user else UserRole.NETWORK_ADMIN.value
    repo.write_audit_log(
        entity_type="TRANSFER",
        entity_id=proposal.id,
        action="PROPOSED",
        actor=actor_name,
        actor_role=actor_role,
        details={
            "from_facility_id": proposal.from_facility_id,
            "to_facility_id": proposal.to_facility_id,
            "medicine_id": proposal.medicine_id,
            "batch_id": proposal.batch_id,
            "qty": proposal.qty,
        },
    )
    repo.db.commit()
    invalidate_snapshot_cache(settings.database_url)
    return proposal_to_schema(proposal, snapshot.facilities, snapshot.medicines)
