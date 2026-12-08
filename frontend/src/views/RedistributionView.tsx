import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, RefreshCw, Snowflake } from "lucide-react";

import { MedicineName } from "../components/MedicineName";
import { TransferFlowGraph } from "../components/TransferFlowGraph";
import { TransferMap } from "../components/TransferMap";
import {
  Button,
  CapsuleGauge,
  Chip,
  EmptyState,
  Field,
  PageHeader,
  Segmented,
  SkeletonCard,
  StatusBadge,
  Surface,
} from "../components/ui";
import { EmptyNoTransfers, TransferApproved } from "../illustrations";
import { api } from "../lib/api";
import { COPY, formatExclusionReason } from "../lib/copy";
import { formatCover, formatCurrency, formatDate, formatNumber } from "../lib/format";
import { usePreferences } from "../lib/preferences";
import type { DashboardSummaryOut, TransferProposalOut } from "../types/domain";

interface RedistributionViewProps {
  summary: DashboardSummaryOut;
  selectedExplainId: string | null;
  onSelectExplainId: (id: string | null) => void;
  onOpenExplainDrawer: (id: string) => void;
  canApproveTransfer?: (trf: TransferProposalOut) => boolean;
  canApprovePair?: (fromFacilityId: string, toFacilityId: string) => boolean;
}

export function RedistributionView({
  summary,
  selectedExplainId,
  onSelectExplainId,
  onOpenExplainDrawer,
  canApproveTransfer = () => true,
  canApprovePair = () => true,
}: RedistributionViewProps) {
  const queryClient = useQueryClient();
  const { prefs } = usePreferences();
  const [feedback, setFeedback] = useState<string | null>(null);
  const [approvedAuditId, setApprovedAuditId] = useState<number | null>(null);
  const [selectedMedicineId, setSelectedMedicineId] = useState<string | null>(null);
  const [selectedReceiverId, setSelectedReceiverId] = useState<string | null>(null);
  const [visualMode, setVisualMode] = useState<"map" | "flow">("map");
  const [hoveredSourceId, setHoveredSourceId] = useState<string | null>(null);
  const [selectedSourceId, setSelectedSourceId] = useState<string | null>(null);
  const [showIneligible, setShowIneligible] = useState(false);

  const transfersQuery = useQuery({
    queryKey: ["transfers"],
    queryFn: () => api.getTransfers({ page_size: 100 }),
  });

  const transfers = useMemo(() => transfersQuery.data?.items ?? [], [transfersQuery.data]);
  const medMap = useMemo(
    () => new Map(summary.medicines.map((m) => [m.id, m])),
    [summary.medicines]
  );
  const facMap = useMemo(
    () => new Map(summary.facilities.map((f) => [f.id, f])),
    [summary.facilities]
  );

  const medicinesWithTransfers = useMemo(() => {
    const coverByPair = new Map(
      summary.heatmap.map((c) => [`${c.facility_id}::${c.medicine_id}`, c.days_of_cover])
    );
    const urgencyByMed = new Map<string, number>();
    for (const trf of transfers) {
      const cover = coverByPair.get(`${trf.to_facility_id}::${trf.medicine_id}`) ?? 999;
      const prev = urgencyByMed.get(trf.medicine_id);
      if (prev === undefined || cover < prev) {
        urgencyByMed.set(trf.medicine_id, cover);
      }
    }
    return Array.from(urgencyByMed.entries())
      .sort((a, b) => a[1] - b[1])
      .map(([mId]) => medMap.get(mId))
      .filter((m): m is NonNullable<typeof m> => Boolean(m));
  }, [transfers, summary.heatmap, medMap]);

  const orderedAllMedicines = useMemo(() => {
    const transferMedIds = new Set(medicinesWithTransfers.map((m) => m.id));
    const remaining = summary.medicines.filter((m) => !transferMedIds.has(m.id));
    return [...medicinesWithTransfers, ...remaining];
  }, [medicinesWithTransfers, summary.medicines]);

  const activeMedicineId = useMemo(() => {
    if (selectedMedicineId && medMap.has(selectedMedicineId)) {
      return selectedMedicineId;
    }
    return medicinesWithTransfers[0]?.id ?? summary.medicines[0]?.id ?? null;
  }, [selectedMedicineId, medMap, medicinesWithTransfers, summary.medicines]);

  const activeMedicine = activeMedicineId ? medMap.get(activeMedicineId) ?? null : null;

  const receiverOptions = useMemo(() => {
    if (!activeMedicineId) return [];
    const cellByFac = new Map(
      summary.heatmap
        .filter((c) => c.medicine_id === activeMedicineId)
        .map((c) => [c.facility_id, c])
    );
    return [...summary.facilities]
      .map((fac) => {
        const cell = cellByFac.get(fac.id);
        return {
          facility: fac,
          stocked: cell?.stocked ?? false,
          daysOfCover: cell?.stocked ? cell.days_of_cover : 9999,
        };
      })
      .sort((a, b) => a.daysOfCover - b.daysOfCover);
  }, [activeMedicineId, summary.facilities, summary.heatmap]);

  const defaultReceiverId = receiverOptions[0]?.facility.id ?? summary.facilities[0]?.id ?? null;
  const activeReceiverId = useMemo(() => {
    if (selectedReceiverId && facMap.has(selectedReceiverId)) {
      return selectedReceiverId;
    }
    return defaultReceiverId;
  }, [selectedReceiverId, facMap, defaultReceiverId]);

  const activeReceiver = activeReceiverId ? facMap.get(activeReceiverId) ?? null : null;

  const medicineTransfers = useMemo(
    () =>
      activeMedicineId
        ? transfers.filter((t) => t.medicine_id === activeMedicineId)
        : [],
    [transfers, activeMedicineId]
  );

  useEffect(() => {
    if (medicineTransfers.length === 0) return;
    if (!medicineTransfers.some((t) => t.id === selectedExplainId)) {
      onSelectExplainId(medicineTransfers[0].id);
    }
  }, [medicineTransfers, selectedExplainId, onSelectExplainId]);

  const headlineTransfer =
    medicineTransfers.find((t) => t.id === selectedExplainId) ?? medicineTransfers[0] ?? null;

  const headlineExplainQuery = useQuery({
    queryKey: ["explain", headlineTransfer?.id],
    queryFn: () => api.getExplanation(headlineTransfer!.id),
    enabled: Boolean(headlineTransfer?.id),
  });

  const nearbyQuery = useQuery({
    queryKey: ["transfers-nearby", activeReceiverId, activeMedicineId],
    queryFn: () => api.getNearbySources(activeReceiverId!, activeMedicineId!),
    enabled: Boolean(activeReceiverId && activeMedicineId),
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["transfers"] });
    void queryClient.invalidateQueries({ queryKey: ["transfers-nearby"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["procurement"] });
    void queryClient.invalidateQueries({ queryKey: ["forecast"] });
  };

  const regenMutation = useMutation({
    mutationFn: () => api.generateTransfers(),
    onSuccess: () => {
      setFeedback("Re-solved min-cost transfer proposals.");
      invalidateAll();
    },
  });

  const createProposalMutation = useMutation({
    mutationFn: (fromFacilityId: string) =>
      api.createTransferProposal({
        from_facility_id: fromFacilityId,
        to_facility_id: activeReceiverId!,
        medicine_id: activeMedicineId!,
      }),
    onSuccess: (created) => {
      setFeedback(
        `Created pending transfer proposal from ${created.from_facility_name} to ${created.to_facility_name} (${created.qty} u).`
      );
      onSelectExplainId(created.id);
      invalidateAll();
    },
    onError: (err) => {
      setFeedback(err instanceof Error ? err.message : "Could not create proposal.");
    },
  });

  const approveMutation = useMutation({
    mutationFn: (id: string) => api.approveTransfer(id),
    onSuccess: (res) => {
      setFeedback(res.message);
      setApprovedAuditId(res.audit_log_id);
      invalidateAll();
    },
  });

  const rejectMutation = useMutation({
    mutationFn: (id: string) => api.rejectTransfer(id),
    onSuccess: (res) => {
      setFeedback(res.message);
      setApprovedAuditId(null);
      invalidateAll();
    },
  });

  const topChips = medicinesWithTransfers.slice(0, 6);
  const candidates = nearbyQuery.data?.candidates ?? [];
  const eligibleCandidates = candidates.filter((c) => c.eligible);
  const ineligibleCandidates = candidates.filter((c) => !c.eligible);

  const handleSelectMedicine = (medId: string) => {
    setSelectedMedicineId(medId);
    setSelectedReceiverId(null);
    setSelectedSourceId(null);
    setHoveredSourceId(null);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        pill="Inter-facility moves"
        title="Transfers"
        subtitle="Proposals require human approval. Approving updates simulated stock and records an audit entry."
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => regenMutation.mutate()}
            disabled={regenMutation.isPending}
          >
            <RefreshCw
              className={`h-4 w-4 ${regenMutation.isPending ? "animate-spin" : ""}`}
              strokeWidth={1.5}
              aria-hidden="true"
            />
            <span>{COPY.actions.reOptimize}</span>
          </Button>
        }
      />

      {/* Plain-English rationale */}
      <Surface padding="md" variant="mint-soft" className="border-forest/30">
        <p className="max-w-[70ch] text-body font-medium text-ink">
          {headlineExplainQuery.data?.explanation_text ??
            (activeReceiver && activeMedicine
              ? `Inspecting nearby simulated sources for ${activeMedicine.name} into ${activeReceiver.name}.`
              : "Select a medicine and receiving facility to evaluate nearby supply options.")}
        </p>
      </Surface>

      {feedback && (
        <Surface padding="md" variant="mint-soft" className="border-safe/30">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              {approvedAuditId !== null && <TransferApproved />}
              <div className="space-y-1">
                <div className="font-display text-card-title text-safe">
                  {approvedAuditId !== null ? "Transfer approved" : "Transfer updated"}
                </div>
                <p className="text-secondary text-ink">{feedback}</p>
                {approvedAuditId !== null && (
                  <p className="text-minimum tabular-nums text-muted">
                    Audit entry #{approvedAuditId} recorded in Settings.
                  </p>
                )}
              </div>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setFeedback(null);
                setApprovedAuditId(null);
              }}
            >
              Dismiss
            </Button>
          </div>
        </Surface>
      )}

      {/* Medicine chips + Medicine select + Receiving facility select */}
      {orderedAllMedicines.length > 0 && (
        <Surface padding="sm">
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              {topChips.map((med) => (
                <Chip
                  key={med.id}
                  label={med.name}
                  suffix={med.demo_tag ?? undefined}
                  active={med.id === activeMedicineId}
                  onClick={() => handleSelectMedicine(med.id)}
                />
              ))}
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <Field label="Medicine" htmlFor="transfer-med-select">
                <select
                  id="transfer-med-select"
                  value={activeMedicineId ?? ""}
                  onChange={(e) => handleSelectMedicine(e.target.value)}
                  aria-label="Show all medicines"
                  className="w-full rounded-control border border-line bg-surface px-3 py-2 text-secondary font-medium text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
                >
                  {orderedAllMedicines.map((med) => (
                    <option key={med.id} value={med.id}>
                      {med.name}
                      {med.demo_tag ? ` (${med.demo_tag})` : ""}
                    </option>
                  ))}
                </select>
              </Field>

              <Field label="Receiving facility" htmlFor="transfer-recv-select">
                <select
                  id="transfer-recv-select"
                  value={activeReceiverId ?? ""}
                  onChange={(e) => {
                    setSelectedReceiverId(e.target.value);
                    setSelectedSourceId(null);
                    setHoveredSourceId(null);
                  }}
                  aria-label="Receiving facility"
                  className="w-full rounded-control border border-line bg-surface px-3 py-2 text-secondary font-medium text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
                >
                  {receiverOptions.map((opt) => (
                    <option key={opt.facility.id} value={opt.facility.id}>
                      {opt.facility.name} (
                      {opt.stocked ? `${formatCover(opt.daysOfCover)} left` : "Not stocked"})
                    </option>
                  ))}
                </select>
              </Field>
            </div>
          </div>
        </Surface>
      )}

      {/* Two columns on >=1024px: 60% Map/Flow Card + 40% Nearest sources list */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <Surface padding="md" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-section text-ink">Source network</h2>
                <p className="text-minimum text-muted">
                  {activeReceiver
                    ? `Distances and straight-line rings from ${activeReceiver.name}`
                    : "Select a receiving facility"}
                </p>
              </div>

              <Segmented
                value={visualMode}
                onChange={setVisualMode}
                ariaLabel="Transfer view mode"
                options={[
                  { value: "map", label: "Map" },
                  { value: "flow", label: "Flow" },
                ]}
              />
            </div>

            {visualMode === "map" ? (
              nearbyQuery.isLoading ? (
                <SkeletonCard />
              ) : nearbyQuery.error ? (
                <Surface padding="md" variant="critical" className="border-line">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-secondary text-critical">
                    <span>Error loading map sources: {nearbyQuery.error.message}</span>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void nearbyQuery.refetch()}
                    >
                      Retry
                    </Button>
                  </div>
                </Surface>
              ) : activeReceiver && activeMedicine && nearbyQuery.data ? (
                nearbyQuery.data.candidates.length === 0 ? (
                  <EmptyState message="No other facility stocks this medicine." />
                ) : (
                  <TransferMap
                    receiver={activeReceiver}
                    medicine={activeMedicine}
                    nearby={nearbyQuery.data}
                    hoveredFacilityId={hoveredSourceId}
                    selectedFacilityId={selectedSourceId}
                    onHoverFacility={setHoveredSourceId}
                    onSelectFacility={setSelectedSourceId}
                    onOpenExplainDrawer={(trfId) => {
                      onSelectExplainId(trfId);
                      onOpenExplainDrawer(trfId);
                    }}
                    onCreateProposal={(fromId) => createProposalMutation.mutate(fromId)}
                    canCreateProposal={canApprovePair}
                    creatingFromId={
                      createProposalMutation.isPending ? createProposalMutation.variables : null
                    }
                    dateFormat={prefs.dateFormat}
                  />
                )
              ) : null
            ) : activeMedicineId ? (
              <TransferFlowGraph
                facilities={summary.facilities}
                transfers={medicineTransfers}
                heatmap={summary.heatmap}
                medicineId={activeMedicineId}
                selectedTransferId={selectedExplainId}
                onSelectTransfer={(t) => {
                  onSelectExplainId(t.id);
                  onOpenExplainDrawer(t.id);
                }}
              />
            ) : null}
          </Surface>
        </div>

        {/* Right column: Nearest sources ranked list */}
        <div className="lg:col-span-5">
          <Surface padding="md" className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="font-display text-section text-ink">Nearest sources</h2>
                <p className="text-minimum text-muted">
                  Ranked by distance, travel time is est.
                </p>
              </div>
              {nearbyQuery.data && (
                <StatusBadge
                  status={eligibleCandidates.length > 0 ? "SAFE" : "ROUTINE"}
                  label={`${eligibleCandidates.length} eligible`}
                />
              )}
            </div>

            {nearbyQuery.isLoading && <SkeletonCard />}

            {nearbyQuery.error && (
              <Surface padding="md" variant="critical" className="border-line">
                <div className="flex flex-wrap items-center justify-between gap-2 text-secondary text-critical">
                  <span>Error loading nearby sources: {nearbyQuery.error.message}</span>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void nearbyQuery.refetch()}
                  >
                    Retry
                  </Button>
                </div>
              </Surface>
            )}

            {!nearbyQuery.isLoading && !nearbyQuery.error && candidates.length === 0 && (
              <EmptyState message="No other facility stocks this medicine." />
            )}

            {!nearbyQuery.isLoading && !nearbyQuery.error && eligibleCandidates.length > 0 && (
              <ul className="space-y-3" aria-label="Eligible nearby sources">
                {eligibleCandidates.map((cand) => {
                  const isHighlighted =
                    hoveredSourceId === cand.facility_id || selectedSourceId === cand.facility_id;
                  const canCreate =
                    activeReceiverId !== null && canApprovePair(cand.facility_id, activeReceiverId);

                  return (
                    <li
                      key={cand.facility_id}
                      onMouseEnter={() => setHoveredSourceId(cand.facility_id)}
                      onMouseLeave={() => setHoveredSourceId(null)}
                      onClick={() => setSelectedSourceId(cand.facility_id)}
                      className={`cursor-pointer rounded-control border p-3.5 transition duration-150 ease-out ${
                        isHighlighted
                          ? "border-forest bg-mint-soft"
                          : cand.is_recommended
                          ? "border-ink bg-surface"
                          : "border-line bg-surface hover:border-muted"
                      }`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="break-words font-medium text-secondary text-ink">
                              {cand.name}
                            </span>
                            {activeMedicine?.cold_chain && (
                              <span
                                className="inline-flex items-center text-forest-text"
                                title={COPY.tooltips.coldChain}
                              >
                                <Snowflake className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
                                <span className="sr-only">Cold-chain capable</span>
                              </span>
                            )}
                          </div>
                          <div className="mt-1 text-minimum text-muted tabular-nums">
                            {cand.distance_km.toFixed(1)} km, est.{" "}
                            {Math.round(cand.est_travel_min)} min
                          </div>
                        </div>

                        {cand.is_recommended && (
                          <StatusBadge status="TRANSFER" label="Recommended" />
                        )}
                      </div>

                      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-minimum tabular-nums">
                        <CapsuleGauge
                          riskLevel="LOW"
                          label={`${formatNumber(cand.surplus_qty)} u surplus`}
                        />
                        <span className="text-muted">
                          Expires{" "}
                          {cand.nearest_usable_expiry
                            ? formatDate(cand.nearest_usable_expiry, prefs.dateFormat)
                            : "—"}
                        </span>
                      </div>

                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        {cand.recommended_transfer_id ? (
                          <Button
                            variant="text"
                            size="sm"
                            onClick={(e) => {
                              e.stopPropagation();
                              onSelectExplainId(cand.recommended_transfer_id!);
                              onOpenExplainDrawer(cand.recommended_transfer_id!);
                            }}
                          >
                            {COPY.actions.seeWhy}
                          </Button>
                        ) : (
                          canCreate && (
                            <Button
                              variant="primary"
                              size="sm"
                              disabled={
                                createProposalMutation.isPending &&
                                createProposalMutation.variables === cand.facility_id
                              }
                              onClick={(e) => {
                                e.stopPropagation();
                                createProposalMutation.mutate(cand.facility_id);
                              }}
                            >
                              {createProposalMutation.isPending &&
                              createProposalMutation.variables === cand.facility_id
                                ? "Creating..."
                                : COPY.actions.createProposal}
                            </Button>
                          )
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}

            {!nearbyQuery.isLoading &&
              !nearbyQuery.error &&
              candidates.length > 0 &&
              eligibleCandidates.length === 0 && (
                <EmptyState
                  illustration={<EmptyNoTransfers />}
                  message="No eligible nearby donor meets safety, expiry, cold-chain, and distance rules."
                />
              )}

            {!nearbyQuery.isLoading && !nearbyQuery.error && ineligibleCandidates.length > 0 && (
              <div className="border-t border-line pt-3">
                <button
                  type="button"
                  onClick={() => setShowIneligible((v) => !v)}
                  aria-expanded={showIneligible}
                  className="flex min-h-[2.5rem] w-full items-center justify-between rounded-control px-2 py-2 text-left text-secondary font-medium text-muted transition duration-150 ease-out hover:bg-canvas hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
                >
                  <span>Can&apos;t supply ({ineligibleCandidates.length})</span>
                  {showIneligible ? (
                    <ChevronDown className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
                  )}
                </button>

                {showIneligible && (
                  <ul className="mt-2 space-y-2" aria-label="Ineligible stockists">
                    {ineligibleCandidates.map((cand) => (
                      <li
                        key={cand.facility_id}
                        onMouseEnter={() => setHoveredSourceId(cand.facility_id)}
                        onMouseLeave={() => setHoveredSourceId(null)}
                        onClick={() => setSelectedSourceId(cand.facility_id)}
                        className="cursor-pointer rounded-control border border-line bg-canvas p-3 text-minimum"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <span className="break-words font-medium text-ink">{cand.name}</span>
                          <span className="text-muted tabular-nums">
                            {cand.distance_km.toFixed(1)} km, est.{" "}
                            {Math.round(cand.est_travel_min)} min
                          </span>
                        </div>
                        <div className="mt-1 text-muted">
                          {formatExclusionReason(cand.exclusion_reason)}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </Surface>
        </div>
      </div>

      {/* Proposal approval cards */}
      {medicineTransfers.length > 0 && (
        <div className="space-y-3">
          <h2 className="font-display text-section text-ink">Proposals for approval</h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {medicineTransfers.map((trf: TransferProposalOut) => {
              const isSelected = trf.id === selectedExplainId;
              const allowed = canApproveTransfer(trf);
              return (
                <Surface
                  key={trf.id}
                  padding="md"
                  className={`flex flex-col justify-between gap-4 transition duration-150 ease-out ${
                    isSelected ? "border-forest ring-1 ring-forest" : "hover:border-muted"
                  }`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <MedicineName
                          name={trf.medicine_name}
                          medicine={medMap.get(trf.medicine_id)}
                        />
                        <div className="mt-1 text-minimum text-muted">
                          From {trf.from_facility_name} to {trf.to_facility_name}
                        </div>
                      </div>
                      <StatusBadge status={trf.status} />
                    </div>

                    <div className="mt-3 grid grid-cols-3 gap-2 rounded-control border border-line bg-canvas p-3 text-minimum">
                      <div>
                        <div className="text-muted">Lot and qty</div>
                        <div className="font-medium tabular-nums text-ink">
                          {trf.qty} u ({trf.batch_id})
                        </div>
                      </div>
                      <div>
                        <div className="text-muted">Stockout averted</div>
                        <div className="font-medium tabular-nums text-safe">
                          +{trf.stockout_averted_days} days
                        </div>
                      </div>
                      <div>
                        <div className="text-muted">Waste avoided</div>
                        <div className="font-medium tabular-nums text-forest-text">
                          {trf.waste_avoided_units} u (
                          {formatCurrency(trf.waste_avoided_value, prefs.currencySymbol)})
                        </div>
                      </div>
                    </div>

                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-minimum text-muted tabular-nums">
                      <span>
                        {trf.distance_km} km, est. cost{" "}
                        {formatCurrency(trf.est_cost, prefs.currencySymbol)}
                      </span>
                      <span>Confidence {Math.round(trf.confidence * 100)}%</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
                    <Button
                      variant="text"
                      size="sm"
                      onClick={() => {
                        onSelectExplainId(trf.id);
                        onOpenExplainDrawer(trf.id);
                      }}
                    >
                      {COPY.actions.seeWhy}
                    </Button>

                    {trf.status === "PENDING" ? (
                      <div className="flex items-center gap-2">
                        <Button
                          variant="danger"
                          size="sm"
                          disabled={
                            !allowed || rejectMutation.isPending || approveMutation.isPending
                          }
                          title={
                            allowed
                              ? "Reject transfer"
                              : "Your role cannot approve or reject this facility's transfers"
                          }
                          onClick={() => rejectMutation.mutate(trf.id)}
                        >
                          {COPY.actions.reject}
                        </Button>
                        <Button
                          variant="primary"
                          size="sm"
                          disabled={
                            !allowed || approveMutation.isPending || rejectMutation.isPending
                          }
                          title={
                            allowed
                              ? "Approve transfer"
                              : "Your role cannot approve or reject this facility's transfers"
                          }
                          onClick={() => approveMutation.mutate(trf.id)}
                        >
                          {COPY.actions.approve}
                        </Button>
                      </div>
                    ) : (
                      <span className="text-minimum text-muted">
                        Decided by {trf.decided_by ?? "Coordinator"}
                      </span>
                    )}
                  </div>
                </Surface>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
