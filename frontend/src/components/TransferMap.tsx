import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Circle,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";

import { COPY, formatExclusionReason } from "../lib/copy";
import { formatDate, formatNumber } from "../lib/format";
import type { DateFormatOption } from "../lib/preferences";
import type {
  FacilityOut,
  MedicineOut,
  NearbySourceCandidateOut,
  NearbySourcesResponse,
} from "../types/domain";
import { Button, Capsule, StatusBadge } from "./ui";

const DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_URL =
  (import.meta.env.VITE_MAP_TILE_URL as string | undefined) || DEFAULT_TILE_URL;

interface FitBoundsProps {
  points: [number, number][];
}

function FitBoundsController({ points }: FitBoundsProps) {
  const map = useMap();

  useEffect(() => {
    map.invalidateSize();
    if (points.length === 0) return;
    if (points.length === 1) {
      map.setView(points[0], 12);
      return;
    }
    const bounds = L.latLngBounds(points);
    map.fitBounds(bounds, {
      paddingTopLeft: [82, 58],
      paddingBottomRight: [56, 50],
      maxZoom: 13,
    });
  }, [map, points]);

  return null;
}

function OfflineClassSync({ offline }: { offline: boolean }) {
  const map = useMap();

  useEffect(() => {
    map.getContainer().classList.toggle("ms-map-offline", offline);
  }, [map, offline]);

  return null;
}

function createReceiverIcon(): L.DivIcon {
  return L.divIcon({
    className: "ms-marker-reset",
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -18],
    html: `<div class="ms-marker-pin" style="width:32px;height:32px;background:var(--ms-critical-bg);color:var(--ms-critical-text);border:2.5px solid var(--ms-critical-text);">R</div>`,
  });
}

function createCandidateIcon(
  candidate: NearbySourceCandidateOut,
  active: boolean
): L.DivIcon {
  const scale = active ? "transform:scale(1.14);" : "";
  if (candidate.is_recommended) {
    return L.divIcon({
      className: "ms-marker-reset",
      iconSize: [34, 34],
      iconAnchor: [17, 17],
      popupAnchor: [0, -18],
      html: `<div class="ms-marker-pin" style="width:34px;height:34px;background:var(--ms-forest);color:var(--ms-on-forest);border:3px solid var(--ms-forest);box-shadow:0 0 0 3px var(--ms-lime);${scale}">D</div>`,
    });
  }
  if (candidate.eligible) {
    return L.divIcon({
      className: "ms-marker-reset",
      iconSize: [28, 28],
      iconAnchor: [14, 14],
      popupAnchor: [0, -16],
      html: `<div class="ms-marker-pin" style="width:28px;height:28px;background:var(--ms-safe-bg);color:var(--ms-safe-text);border:2px solid var(--ms-safe-text);${scale}">D</div>`,
    });
  }
  return L.divIcon({
    className: "ms-marker-reset",
    iconSize: [24, 24],
    iconAnchor: [12, 12],
    popupAnchor: [0, -14],
    html: `<div class="ms-marker-pin" style="width:24px;height:24px;background:var(--ms-canvas);color:var(--ms-muted);border:2px solid var(--ms-muted);${scale}">×</div>`,
  });
}

function createRingLabelIcon(km: number): L.DivIcon {
  return L.divIcon({
    className: "ms-marker-reset",
    iconSize: [76, 26],
    iconAnchor: [38, 13],
    html: `<div class="ms-ring-label" style="text-align:center;white-space:nowrap;">${km} km</div>`,
  });
}

interface TransferMapProps {
  receiver: FacilityOut;
  medicine: MedicineOut;
  nearby: NearbySourcesResponse;
  hoveredFacilityId: string | null;
  selectedFacilityId: string | null;
  onHoverFacility: (id: string | null) => void;
  onSelectFacility: (id: string | null) => void;
  onOpenExplainDrawer: (transferId: string) => void;
  onCreateProposal: (fromFacilityId: string) => void;
  canCreateProposal: (fromFacilityId: string, toFacilityId: string) => boolean;
  creatingFromId?: string | null;
  dateFormat: DateFormatOption;
}

export function TransferMap({
  receiver,
  medicine,
  nearby,
  hoveredFacilityId,
  selectedFacilityId,
  onHoverFacility,
  onSelectFacility,
  onOpenExplainDrawer,
  onCreateProposal,
  canCreateProposal,
  creatingFromId,
  dateFormat,
}: TransferMapProps) {
  const loadedRef = useRef(0);
  const errorRef = useRef(0);
  const [tilesOffline, setTilesOffline] = useState(false);

  const boundsPoints = useMemo<[number, number][]>(() => {
    const eligiblePts = nearby.candidates
      .filter((c) => c.eligible)
      .map((c): [number, number] => [c.lat, c.lon]);
    return eligiblePts.length > 0
      ? [[receiver.lat, receiver.lon], ...eligiblePts]
      : [
          [receiver.lat, receiver.lon],
          ...nearby.candidates.map((c): [number, number] => [c.lat, c.lon]),
        ];
  }, [receiver.lat, receiver.lon, nearby.candidates]);

  const receiverIcon = useMemo(() => createReceiverIcon(), []);

  return (
    <div className="space-y-3">
      <div className="relative h-[360px] w-full overflow-hidden rounded-control border border-line lg:h-[440px]">
        <MapContainer
          center={[receiver.lat, receiver.lon]}
          zoom={11}
          scrollWheelZoom={false}
          zoomControl={true}
          keyboard={true}
          className="h-full w-full"
        >
          <OfflineClassSync offline={tilesOffline} />
          <TileLayer
            url={TILE_URL}
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
            eventHandlers={{
              tileload: () => {
                loadedRef.current += 1;
                if (tilesOffline) setTilesOffline(false);
              },
              tileerror: () => {
                errorRef.current += 1;
                if (loadedRef.current === 0 || errorRef.current >= 4) {
                  setTilesOffline(true);
                }
              },
            }}
          />

          <FitBoundsController points={boundsPoints} />

          {/* Distance rings around receiver */}
          {nearby.distance_rings_km.map((km) => (
            <Circle
              key={`ring-${km}`}
              center={[receiver.lat, receiver.lon]}
              radius={km * 1000}
              interactive={false}
              pathOptions={{
                color: "var(--ms-muted)",
                weight: 1.25,
                dashArray: "4 4",
                opacity: 0.45,
                fill: false,
              }}
            />
          ))}

          {nearby.distance_rings_km.map((km) => (
            <Marker
              key={`ring-lbl-${km}`}
              position={[receiver.lat + km / 111.32, receiver.lon]}
              icon={createRingLabelIcon(km)}
              interactive={false}
              keyboard={false}
            />
          ))}

          {/* Route lines */}
          {nearby.candidates.map((c) => {
            if (!c.eligible) return null;
            const isActive =
              hoveredFacilityId === c.facility_id || selectedFacilityId === c.facility_id;
            if (!c.is_recommended && !isActive) return null;

            const pillQty = c.recommended_qty ?? c.feasible_transfer_qty;
            return (
              <Polyline
                key={`line-${c.facility_id}`}
                positions={[
                  [c.lat, c.lon],
                  [receiver.lat, receiver.lon],
                ]}
                pathOptions={
                  c.is_recommended
                    ? { color: "var(--ms-forest)", weight: 5, opacity: 0.92 }
                    : {
                        color: "var(--ms-safe-text)",
                        weight: 2.5,
                        dashArray: "6 5",
                        opacity: 0.85,
                      }
                }
              >
                {c.is_recommended && (
                  <Tooltip permanent direction="center" className="ms-leaflet-tooltip ms-line-pill">
                    {formatNumber(pillQty)} u, {Math.round(c.distance_km)} km
                  </Tooltip>
                )}
              </Polyline>
            );
          })}

          {/* Receiver marker */}
          <Marker
            position={[receiver.lat, receiver.lon]}
            icon={receiverIcon}
            title={`Receiver: ${receiver.name}`}
            alt={`Receiver: ${receiver.name}`}
            eventHandlers={{
              add: (e) => {
                e.target.getElement()?.setAttribute("aria-label", `Receiver: ${receiver.name}`);
              },
            }}
          >
            <Tooltip permanent direction="top" offset={[0, -18]} className="ms-leaflet-tooltip">
              Receiver: {receiver.name}
            </Tooltip>
            <Popup>
              <div className="min-w-[200px] space-y-1.5">
                <div className="font-medium text-ink">{receiver.name}</div>
                <div className="text-secondary text-critical">
                  Receiving facility for {medicine.name}
                </div>
                <div className="text-secondary text-muted tabular-nums">
                  Simulated coordinates ({receiver.lat.toFixed(3)}, {receiver.lon.toFixed(3)})
                </div>
              </div>
            </Popup>
          </Marker>

          {/* Candidate donor / ineligible stockist markers */}
          {nearby.candidates.map((c) => {
            const isActive =
              hoveredFacilityId === c.facility_id || selectedFacilityId === c.facility_id;
            const labelPrefix = c.is_recommended
              ? "Recommended source"
              : c.eligible
              ? "Eligible source"
              : "Ineligible stockist";
            const markerAria = `${labelPrefix}: ${c.name} (${c.distance_km} km)`;

            return (
              <Marker
                key={c.facility_id}
                position={[c.lat, c.lon]}
                icon={createCandidateIcon(c, isActive)}
                title={markerAria}
                alt={markerAria}
                eventHandlers={{
                  add: (e) => {
                    e.target.getElement()?.setAttribute("aria-label", markerAria);
                  },
                  mouseover: () => onHoverFacility(c.facility_id),
                  mouseout: () => onHoverFacility(null),
                  click: () => onSelectFacility(c.facility_id),
                }}
              >
                <Popup>
                  <div className="min-w-[220px] space-y-2">
                    <div>
                      <div className="font-medium text-ink">{c.name}</div>
                      <div className="text-secondary text-muted tabular-nums">
                        {c.distance_km.toFixed(1)} km, est. {Math.round(c.est_travel_min)} min
                      </div>
                    </div>

                    <div className="space-y-0.5 text-secondary text-ink tabular-nums">
                      <div>Surplus: {formatNumber(c.surplus_qty)} u</div>
                      <div>
                        Usable expiry:{" "}
                        {c.nearest_usable_expiry
                          ? formatDate(c.nearest_usable_expiry, dateFormat)
                          : "—"}
                      </div>
                      {medicine.cold_chain && (
                        <div>
                          Cold chain: {c.cold_chain_ok ? "Capable" : "Unsupported"}
                        </div>
                      )}
                    </div>

                    {!c.eligible && (
                      <div className="rounded-control border border-line bg-canvas p-2 text-secondary text-muted">
                        {formatExclusionReason(c.exclusion_reason)}
                      </div>
                    )}

                    <div className="flex flex-wrap gap-2 pt-1">
                      {c.recommended_transfer_id && (
                        <Button
                          variant="text"
                          size="sm"
                          onClick={() => onOpenExplainDrawer(c.recommended_transfer_id!)}
                        >
                          {COPY.actions.seeWhy}
                        </Button>
                      )}
                      {c.eligible &&
                        !c.recommended_transfer_id &&
                        canCreateProposal(c.facility_id, receiver.id) && (
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={creatingFromId === c.facility_id}
                            onClick={() => onCreateProposal(c.facility_id)}
                          >
                            {creatingFromId === c.facility_id
                              ? "Creating..."
                              : COPY.actions.createProposal}
                          </Button>
                        )}
                    </div>
                  </div>
                </Popup>
              </Marker>
            );
          })}
        </MapContainer>
      </div>

      {/* Legend with capsule/status swatches + Simulated locations badge */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-4 text-minimum text-ink">
          <span className="inline-flex items-center gap-2">
            <Capsule tone="CRITICAL" size="sm" />
            <span>Receiver</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <Capsule tone="SAFE" size="sm" />
            <span>Eligible donor</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <Capsule tone="FOREST" size="sm" className="ring-2 ring-lime ring-offset-1 ring-offset-surface" />
            <span>Recommended</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <Capsule tone="WATCH" size="sm" />
            <span>Ineligible stockist</span>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {tilesOffline && (
            <StatusBadge status="ROUTINE" label="Offline map surface" />
          )}
          <StatusBadge status="SIMULATED" label="Simulated locations" />
        </div>
      </div>
    </div>
  );
}
