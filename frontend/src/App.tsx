import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ArrowRightLeft,
  Flame,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Settings as SettingsIcon,
  ShoppingCart,
  X,
} from "lucide-react";

import {
  DemoWalkthroughBanner,
  DemoWalkthroughButton,
  type AppTab,
} from "./components/DemoWalkthrough";
import { ExplainPanel } from "./components/ExplainPanel";
import { Footer } from "./components/Footer";
import {
  Button,
  Drawer,
  MediSyncLogo,
  SkeletonCard,
  SkeletonTable,
  Surface,
} from "./components/ui";
import { api } from "./lib/api";
import { COPY } from "./lib/copy";
import { usePreferences } from "./lib/preferences";
import type { RiskLevel, TransferProposalOut, UserOut, UserRole } from "./types/domain";
import { LoginView } from "./views/LoginView";

const DashboardView = lazy(() =>
  import("./views/DashboardView").then((module) => ({ default: module.DashboardView }))
);
const DetailView = lazy(() =>
  import("./views/DetailView").then((module) => ({ default: module.DetailView }))
);
const ProcurementView = lazy(() =>
  import("./views/ProcurementView").then((module) => ({ default: module.ProcurementView }))
);
const RedistributionView = lazy(() =>
  import("./views/RedistributionView").then((module) => ({ default: module.RedistributionView }))
);
const SettingsView = lazy(() =>
  import("./views/SettingsView").then((module) => ({ default: module.SettingsView }))
);
const SimulatorView = lazy(() =>
  import("./views/SimulatorView").then((module) => ({ default: module.SimulatorView }))
);

const TABS: { id: AppTab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "dashboard", label: COPY.tabs.overview, icon: LayoutDashboard },
  { id: "detail", label: COPY.tabs.inventory, icon: Activity },
  { id: "redistribution", label: COPY.tabs.transfers, icon: ArrowRightLeft },
  { id: "procurement", label: COPY.tabs.orders, icon: ShoppingCart },
  { id: "simulator", label: COPY.tabs.whatIf, icon: Flame },
  { id: "settings", label: COPY.tabs.settings, icon: SettingsIcon },
];

function parseStatusParam(raw: string | null): "ALL" | RiskLevel {
  if (raw === "CRITICAL" || raw === "HIGH" || raw === "MEDIUM" || raw === "LOW") {
    return raw;
  }
  return "ALL";
}

function parseTabParam(raw: string | null): AppTab {
  if (raw === "inventory" || raw === "detail") return "detail";
  if (raw === "transfers" || raw === "redistribution") return "redistribution";
  if (raw === "orders" || raw === "procurement") return "procurement";
  if (raw === "predict" || raw === "what-if" || raw === "simulator") return "simulator";
  if (raw === "settings") return "settings";
  return "dashboard";
}

function formatRoleSentenceCase(role: UserRole): string {
  switch (role) {
    case "NETWORK_ADMIN":
      return "Network admin";
    case "FACILITY_MANAGER":
      return "Facility manager";
    case "PHARMACIST":
      return "Pharmacist";
    default:
      return "Coordinator";
  }
}

export default function App() {
  const queryClient = useQueryClient();
  const { setActiveUserKey } = usePreferences();
  const initialParams = new URLSearchParams(window.location.search);
  const [tab, setTab] = useState<AppTab>(() => parseTabParam(initialParams.get("tab")));
  const [inventoryStatusFilter, setInventoryStatusFilter] = useState<"ALL" | RiskLevel>(() =>
    parseStatusParam(initialParams.get("status"))
  );
  const [inventoryCategoryFilter, setInventoryCategoryFilter] = useState<string>("ALL");
  const [selectedFacility, setSelectedFacility] = useState("FAC-A");
  const [selectedMedicine, setSelectedMedicine] = useState("MED-X");
  const [openInventoryDrawerOnMount, setOpenInventoryDrawerOnMount] = useState(false);
  const [selectedExplainId, setSelectedExplainId] = useState<string | null>(null);
  const [explainDrawerOpen, setExplainDrawerOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState("");
  const [demoStep, setDemoStep] = useState<number | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: api.getMe,
    retry: false,
  });

  const user: UserOut | null = meQuery.data ?? null;

  useEffect(() => {
    setActiveUserKey(user?.id ?? null);
  }, [user?.id, setActiveUserKey]);

  useEffect(() => {
    if (meQuery.isLoading) return;
    if (!user && window.location.pathname !== "/login") {
      window.history.replaceState(null, "", "/login");
    } else if (user && window.location.pathname === "/login") {
      window.history.replaceState(null, "", "/");
    }
  }, [meQuery.isLoading, user]);

  // Focus top search bar with '/' shortcut
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName;
      if (
        tag === "INPUT" ||
        tag === "TEXTAREA" ||
        tag === "SELECT" ||
        target?.isContentEditable
      ) {
        return;
      }
      e.preventDefault();
      searchInputRef.current?.focus();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const logoutMutation = useMutation({
    mutationFn: api.logout,
    onSuccess: () => {
      queryClient.setQueryData(["auth-me"], null);
      queryClient.clear();
      void queryClient.invalidateQueries({ queryKey: ["auth-me"] });
    },
  });

  const summaryQuery = useQuery({
    queryKey: ["dashboard"],
    queryFn: api.getDashboardSummary,
    enabled: Boolean(user),
  });

  if (meQuery.isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-secondary text-muted">
        Checking session...
      </div>
    );
  }

  if (!user) {
    return (
      <LoginView
        onSuccess={(loggedInUser, startDemo) => {
          queryClient.setQueryData(["auth-me"], loggedInUser);
          void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
          if (startDemo) {
            setTab("dashboard");
            setDemoStep(0);
          }
        }}
      />
    );
  }

  const canApprovePair = (fromId: string, toId: string): boolean => {
    if (user.role === "NETWORK_ADMIN") return true;
    if (user.role === "FACILITY_MANAGER") {
      return user.facility_id === fromId || user.facility_id === toId;
    }
    return false;
  };

  const canApproveTransfer = (trf: TransferProposalOut): boolean =>
    canApprovePair(trf.from_facility_id, trf.to_facility_id);

  const startDemoAsFacilityManager = async () => {
    if (user.role !== "FACILITY_MANAGER" || user.facility_id !== "FAC-A") {
      const accounts = await api.getDemoAccounts();
      const mgr = accounts.find(
        (a) => a.role === "FACILITY_MANAGER" && a.facility_id === "FAC-A"
      );
      if (mgr) {
        const loggedIn = await api.login({ email: mgr.email, password: mgr.password });
        queryClient.setQueryData(["auth-me"], loggedIn);
      }
    }
  };

  const openExplainDrawer = (alertId: string) => {
    setSelectedExplainId(alertId);
    setExplainDrawerOpen(true);
  };

  const navigateToTab = (
    nextTab: AppTab,
    nextStatus: "ALL" | RiskLevel = "ALL",
    nextCategory = "ALL"
  ) => {
    setTab(nextTab);
    setInventoryStatusFilter(nextTab === "detail" ? nextStatus : "ALL");
    setInventoryCategoryFilter(nextTab === "detail" ? nextCategory : "ALL");
    if (nextTab !== "detail") {
      setOpenInventoryDrawerOnMount(false);
    }
    const url = new URL(window.location.href);
    if (nextTab === "detail") {
      url.searchParams.set("tab", "inventory");
      if (nextStatus !== "ALL") {
        url.searchParams.set("status", nextStatus);
      } else {
        url.searchParams.delete("status");
      }
    } else if (nextTab === "dashboard") {
      url.searchParams.delete("tab");
      url.searchParams.delete("status");
    } else {
      const slug =
        nextTab === "redistribution"
          ? "transfers"
          : nextTab === "procurement"
            ? "orders"
            : nextTab === "simulator"
              ? "predict"
              : "settings";
      url.searchParams.set("tab", slug);
      url.searchParams.delete("status");
    }
    window.history.replaceState(null, "", `${url.pathname}${url.search}`);
  };

  const handleGlobalSearchSubmit = (value: string) => {
    setGlobalSearch(value);
    if (value.trim()) {
      setOpenInventoryDrawerOnMount(false);
      navigateToTab("detail");
    }
  };

  const roleSummary = `${formatRoleSentenceCase(user.role)}${
    user.facility_id ? `, ${user.facility_id}` : ""
  }`;

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      {/* Top pill navigation */}
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-[1240px] items-center justify-between gap-2 px-4 py-2 sm:gap-4 sm:px-6">
          <div className="flex shrink-0 items-center gap-2">
            <Button
              variant="text"
              size="sm"
              className="lg:hidden"
              aria-label="Open navigation"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu className="h-5 w-5" strokeWidth={1.6} aria-hidden="true" />
            </Button>

            <button
              type="button"
              onClick={() => navigateToTab("dashboard")}
              className="inline-flex items-center gap-2 rounded-pill py-1 pr-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
            >
              <MediSyncLogo size="sm" />
              <span className="font-display text-card-title font-bold tracking-tight text-ink">
                {COPY.brand.name}
              </span>
            </button>
          </div>

          <nav
            aria-label="Primary navigation"
            className="hidden items-center gap-0.5 rounded-pill border border-line bg-canvas p-1 lg:flex"
          >
            {TABS.map(({ id, label }) => {
              const active = tab === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => {
                    setOpenInventoryDrawerOnMount(false);
                    navigateToTab(id);
                  }}
                  className={`min-h-[2.25rem] whitespace-nowrap rounded-pill px-3 py-1 text-minimum font-medium transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest ${
                    active
                      ? "bg-forest text-on-forest"
                      : "text-muted hover:bg-surface hover:text-ink"
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </nav>

          <div className="flex shrink-0 items-center gap-2">
            <div className="relative hidden xl:block">
              <Search
                className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted"
                strokeWidth={1.6}
                aria-hidden="true"
              />
              <input
                ref={searchInputRef}
                type="search"
                value={globalSearch}
                onChange={(e) => handleGlobalSearchSubmit(e.target.value)}
                placeholder="Search"
                aria-label="Global medicine search"
                className="h-9 w-32 rounded-pill border border-line bg-canvas pl-8 pr-2.5 text-minimum text-ink focus:border-forest focus:bg-surface focus:outline-none focus:ring-2 focus:ring-forest"
              />
            </div>

            <DemoWalkthroughButton
              activeStep={demoStep}
              onStepChange={setDemoStep}
              onStartDemo={startDemoAsFacilityManager}
              onApplyStep={(step) => {
                setTab(step.tab);
                if (step.focusFacility) setSelectedFacility(step.focusFacility);
                if (step.focusMedicine) setSelectedMedicine(step.focusMedicine);
                if (step.focusAlertId) setSelectedExplainId(step.focusAlertId);
              }}
            />

            <div
              title={roleSummary}
              className="hidden h-9 items-center gap-1 rounded-pill border border-line bg-canvas pl-3 pr-1 sm:flex"
            >
              <span className="max-w-[8.5rem] truncate text-minimum font-medium text-ink">
                {user.name}
              </span>
              <Button
                variant="text"
                size="sm"
                className="!min-h-7 !px-2"
                onClick={() => logoutMutation.mutate()}
                aria-label="Sign out"
                title={`Sign out (${roleSummary})`}
              >
                <LogOut className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
              </Button>
            </div>
          </div>
        </div>
      </header>

      {/* Mobile slide-over nav */}
      {mobileNavOpen && (
        <div
          className="fixed inset-0 z-50 flex bg-backdrop lg:hidden"
          onClick={() => setMobileNavOpen(false)}
        >
          <aside
            className="flex h-full w-72 flex-col border-r border-line bg-surface shadow-float"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <div className="flex items-center gap-2.5">
                <MediSyncLogo size="sm" />
                <span className="font-display text-section text-ink">
                  {COPY.brand.name}
                </span>
              </div>
              <Button
                variant="text"
                size="sm"
                aria-label="Close menu"
                onClick={() => setMobileNavOpen(false)}
              >
                <X className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
              </Button>
            </div>
            <nav aria-label="Mobile navigation" className="flex-1 space-y-1 p-3">
              {TABS.map(({ id, label, icon: Icon }) => {
                const active = tab === id;
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => {
                      setOpenInventoryDrawerOnMount(false);
                      navigateToTab(id);
                      setMobileNavOpen(false);
                    }}
                    className={`flex min-h-[2.5rem] w-full items-center gap-3 rounded-pill px-4 py-2 text-secondary font-medium transition ${
                      active
                        ? "bg-forest text-on-forest"
                        : "text-muted hover:bg-canvas hover:text-ink"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" strokeWidth={1.6} aria-hidden="true" />
                    <span>{label}</span>
                  </button>
                );
              })}
            </nav>
            <div className="space-y-2 border-t border-line p-4">
              <p className="text-minimum text-muted">{COPY.brand.simulatedNote}</p>
              <div className="flex items-center justify-between gap-2 rounded-control bg-canvas px-3 py-2">
                <div>
                  <div className="text-minimum font-medium text-ink">{user.name}</div>
                  <div className="text-minimum text-muted">{roleSummary}</div>
                </div>
                <Button
                  variant="text"
                  size="sm"
                  onClick={() => logoutMutation.mutate()}
                  aria-label="Sign out"
                >
                  <LogOut className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
                </Button>
              </div>
            </div>
          </aside>
        </div>
      )}

      <DemoWalkthroughBanner
        activeStep={demoStep}
        onStepChange={setDemoStep}
        onApplyStep={(step) => {
          setTab(step.tab);
          if (step.focusFacility) setSelectedFacility(step.focusFacility);
          if (step.focusMedicine) setSelectedMedicine(step.focusMedicine);
          if (step.focusAlertId) setSelectedExplainId(step.focusAlertId);
        }}
      />

      <main className="mx-auto w-full max-w-[1240px] flex-1 px-4 py-8 sm:px-6">
        {summaryQuery.isLoading && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
              <SkeletonCard />
              <SkeletonCard />
              <SkeletonCard />
              <SkeletonCard />
            </div>
            <SkeletonTable rows={6} />
          </div>
        )}

        {summaryQuery.error && (
          <Surface padding="md" variant="critical">
            <div className="flex flex-wrap items-center justify-between gap-3 text-secondary text-critical">
              <span>Backend connection failed: {summaryQuery.error.message}</span>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void summaryQuery.refetch()}
              >
                Retry
              </Button>
            </div>
          </Surface>
        )}

        {summaryQuery.data && (
          <Suspense
            fallback={
              <div role="status" className="py-8 text-secondary text-muted">
                Loading section...
              </div>
            }
          >
            {tab === "dashboard" && (
              <DashboardView
                summary={summaryQuery.data}
                onNavigateTab={(nextTab, fId, mId, statusFilter, categoryFilter) => {
                  if (fId) setSelectedFacility(fId);
                  if (mId) setSelectedMedicine(mId);
                  setOpenInventoryDrawerOnMount(false);
                  navigateToTab(nextTab, statusFilter ?? "ALL", categoryFilter ?? "ALL");
                }}
                onOpenInventoryPair={(fId, mId) => {
                  setSelectedFacility(fId);
                  setSelectedMedicine(mId);
                  setOpenInventoryDrawerOnMount(true);
                  navigateToTab("detail");
                }}
                onExplain={openExplainDrawer}
              />
            )}

            {tab === "detail" && (
              <DetailView
                facilities={summaryQuery.data.facilities}
                medicines={summaryQuery.data.medicines}
                heatmap={summaryQuery.data.heatmap}
                facilityId={selectedFacility}
                medicineId={selectedMedicine}
                initialSearch={globalSearch}
                initialStatus={inventoryStatusFilter}
                initialCategory={inventoryCategoryFilter}
                openDrawerOnMount={
                  openInventoryDrawerOnMount || demoStep === 1 || demoStep === 2
                }
                onChangePair={(f, m) => {
                  setSelectedFacility(f);
                  setSelectedMedicine(m);
                }}
              />
            )}

            {tab === "redistribution" && (
              <RedistributionView
                summary={summaryQuery.data}
                selectedExplainId={selectedExplainId}
                onSelectExplainId={setSelectedExplainId}
                onOpenExplainDrawer={openExplainDrawer}
                canApproveTransfer={canApproveTransfer}
                canApprovePair={canApprovePair}
              />
            )}

            {tab === "procurement" && (
              <ProcurementView medicines={summaryQuery.data.medicines} />
            )}

            {tab === "simulator" && <SimulatorView summary={summaryQuery.data} />}

            {tab === "settings" && (
              <SettingsView
                user={user}
                facilities={summaryQuery.data.facilities}
              />
            )}
          </Suspense>
        )}
      </main>

      <Footer onNavigateTab={(nextTab) => navigateToTab(nextTab)} />

      <Drawer
        open={explainDrawerOpen}
        onClose={() => setExplainDrawerOpen(false)}
        title="Why this recommendation"
        subtitle="Grounded logistics rationale computed from simulated network data"
      >
        <ExplainPanel alertId={selectedExplainId} />
      </Drawer>
    </div>
  );
}
