# MediSync — AI Medicine Supply Intelligence Platform

> **SIMULATED LOGISTICS PLATFORM**: Demo environment using synthetic data only (`SIMULATED`). Not for clinical use. All 7 facility profiles, 60 essential medicines across 10 categories, consumption histories, batch lots, and lead times are deterministically seeded. Inter-facility transfers are recommendations requiring human approval.

MediSync helps hospital networks detect **medicine stockouts** before wards run dry and prevent **expiry waste** by rebalancing surplus batches across nearby facilities.

---

## Core Screens

| Screen | Purpose |
|---|---|
| **Login** (`/login`) | Email/password sign-in via `HttpOnly` JWT cookies plus one-click demo accounts. |
| **Overview** (`/?tab=overview` or `/`) | Hero summary with medical supply visual, **Facility stock health** segmented bars across all 7 facilities, 4 network KPIs, 10 pastel **Browse by category** cards, top **Needs attention** & **Expiring soon** lists, and transfer CTA banner. |
| **Inventory** (`/?tab=inventory`) | Category pill filters, status chips (`Critical`, `High`, `Watch`, `Safe`), sortable **Table** (25/page) and **Matrix** (`60 × 7` facility-medicine grid), plus a right-side **Drawer** showing demand forecasts, stock depletion curves, and oldest-expiry-first (FEFO) batch lots. |
| **Transfers** (`/?tab=transfers`) | Interactive **Map** (Leaflet + OpenStreetMap with automatic offline canvas fallback) and **Flow** diagram, ranked **Nearest sources** list (`GET /api/v1/transfers/nearby`) with collapsible ineligible reasons, **Create proposal**, role-gated **Approve / Reject**, and **See why** explanation drawer. |
| **Orders** (`/?tab=orders`) | Pack-rounded supplier purchase plan subtracting stock on hand, in-transit shipments, and pending transfer inflows. |
| **Predict** (`/?tab=predict`) | Outbreak demand-surge or supplier-delay simulator comparing untouched baseline vs scenario in a single request (`simulation_comparison`), showing network deltas and per-line **Selected scope impact**. |
| **Settings** (`/?tab=settings`) | 4 tabs: **General** (currency, date format, 16px/18px text size, advanced details, AI explanation toggle), **Thresholds** (`NETWORK_ADMIN`), **Network** facility directory, and **Data & Audit** (admin audit log, re-seed, reset). |

---

## Project Structure

```text
PromptWars/
├── .env.example                 # Environment template (demo password, Gemini key)
├── Makefile                     # Convenience setup/dev/test targets
├── README.md                    # Platform documentation
├── docs/
│   ├── ASSUMPTIONS.md           # Forecasting, FEFO, and MILP modeling assumptions
│   ├── PLAN.md                  # Engineering design & verification plan
│   └── screens/                 # Automated Playwright screenshots (desktop, mobile, before/)
├── backend/
│   ├── pyproject.toml           # Python dependencies, ruff, mypy, pytest config
│   ├── openapi.json             # Generated OpenAPI schema (source of truth for TS types)
│   ├── app/
│   │   ├── main.py              # FastAPI app, lifespan seeding, CORS, routers
│   │   ├── config.py            # Settings (thresholds, road factor, speeds, demo coords)
│   │   ├── schemas.py           # Pydantic v2 request/response contracts
│   │   ├── api/
│   │   │   ├── auth_routes.py   # /api/v1/auth/* (login, logout, me, demo-accounts)
│   │   │   └── routes.py        # /api/v1/* (dashboard, inventory, transfers, orders, simulate, settings)
│   │   ├── core/
│   │   │   └── utils.py         # Shared Haversine distance & date helpers
│   │   ├── data/
│   │   │   ├── models.py        # SQLAlchemy ORM tables
│   │   │   ├── repo.py          # Repository queries & persistence
│   │   │   └── seed.py          # Deterministic 7-facility / 60-medicine seeder
│   │   └── services/
│   │       ├── auth.py          # Password hashing, JWT cookies, RBAC dependencies
│   │       ├── network_snapshot.py # Forecast, expiry, transfer, and procurement snapshot
│   │       ├── network_views.py # Dashboard, inventory, and forecast response builders
│   │       ├── transfers.py     # Proposal creation, approval, and nearby sources
│   │       ├── simulation.py   # What-if simulation and before/after comparison
│   │       ├── alert_explanations.py # Structured, grounded alert explanations
│   │       ├── forecast.py      # Holt-Winters ETS + Moving Average fallback & MAPE
│   │       ├── expiry.py        # FEFO batch depletion & waste reconciliation
│   │       ├── redistribution.py# HiGHS MILP optimizer & nearby-donor eligibility
│   │       ├── procurement.py   # Netted, pack-rounded order plan
│   │       ├── explain.py       # Grounded facts JSON + deterministic / Gemini explanations
│   │       └── settings_service.py # Runtime threshold overrides & re-seed controls
│   └── tests/                   # Pytest suite (auth, seed, forecast, expiry, nearby, simulation)
└── frontend/
    ├── package.json             # Vite, React 19, Tailwind, Playwright, axe-core scripts
    ├── tailwind.config.js       # Design system tokens mapped from theme.css
    ├── scripts/
    │   └── check-ui.mjs         # Automated Playwright + axe-core + DOM audit (1440px & 390px)
    └── src/
        ├── App.tsx              # Top pill navigation, search ('/'), Demo Mode, routing
        ├── index.css            # Base typography, hero/banner gradients, Leaflet muted filter
        ├── styles/theme.css     # Single source of truth for all light-mode color tokens
        ├── types/               # OpenAPI-generated api.d.ts & domain.ts aliases
        ├── lib/                 # API client, status map, category map, copy, formatters, prefs
        ├── illustrations/       # Inline SVG visuals (HeroScene, LoginScene, empty states, TransferApproved)
        ├── components/          # Feature components (Chart, TransferMap, TransferFlowGraph, Footer, etc.)
        │   └── ui/              # Shared primitives (Button, Surface, Pill, StatCard, Table, Drawer, etc.)
        └── views/               # Page views (Dashboard, Detail, Redistribution, Procurement, Simulator, Settings, Login)
```

---

## Architecture

```mermaid
flowchart LR
  SQLite[(SQLite DB<br/>Simulated Seed)] --> Repo[data/repo.py]
  Repo --> SettingsSvc[services/settings_service.py]
  SettingsSvc --> Forecast[services/forecast.py<br/>Holt-Winters ETS + MA]
  SettingsSvc --> Expiry[services/expiry.py<br/>FEFO + Waste Reconcile]
  Forecast --> Expiry
  Forecast --> Redist[services/redistribution.py<br/>HiGHS MILP + Cold-Chain]
  Expiry --> Redist
  Redist --> Orders[services/procurement.py]
  Redist --> Explain[services/explain.py<br/>Facts JSON + Template / Gemini]
  Auth[services/auth.py<br/>JWT Cookie + RBAC] --> API[api/routes.py]
  Orders --> API
  Explain --> API
  API -->|OpenAPI -> TS Types| UI[React + Vite + Tailwind + Leaflet + Recharts]
```

---

## Key Engineering & Modeling Details

- **Forecasting (`services/forecast.py`)**: Uses Holt-Winters Exponential Smoothing (`statsmodels`) when sufficient history is available, falling back to Moving Average for short series, with 30-day rolling backtest MAPE and 90% confidence intervals.
- **Expiry & Redistribution (`services/expiry.py`, `services/redistribution.py`)**: Depletes batches in oldest-expiry-first (FEFO) order and solves a HiGHS MILP optimization problem enforcing safety-stock donor floors, cold-chain (`2–8°C`) compatibility, expiry feasibility, max transfer distance, and vehicle capacity.
- **Nearby Sources & Map (`GET /api/v1/transfers/nearby`)**: Reuses the exact redistribution eligibility function and shared `core/utils.py` Haversine helper. Estimated travel time is `distance * ROAD_FACTOR / AVG_SPEED` (labeled `est.`). Map tiles use OpenStreetMap with `© OpenStreetMap contributors` attribution and fall back cleanly to an offline ring canvas if tiles are unreachable.
- **Predict Simulator (`POST /api/v1/simulate`)**: Computes the untouched baseline and active scenario in the same request through `compute_network_snapshot`, returning both network-wide deltas and per-line `simulation_comparison.affected_lines`.

---

## Roles & Demo Credentials

Local development uses `Demo@1234` for synthetic demo users. In production, Render generates separate `DEMO_PASSWORD`, `DEMO_MANAGER_PASSWORD`, and `DEMO_ADMIN_PASSWORD` values. The public demo-account endpoint deliberately returns credentials for all three demo roles so judges can enter directly or autofill the login form. These are public demo credentials, not private secrets: anyone can use the pharmacist, facility-manager, or network-admin demo account and access that role's features. Keep this deployment backed by synthetic data only; never use these accounts with real operational or patient data. Production deployments must set `APP_ENV=production`, provide a unique `JWT_SECRET` of at least 32 characters, and enable secure cookies.

| User | Email | Role | Permissions |
|---|---|---|---|
| Priya Sharma | `priya.sharma@medisync.demo` | `NETWORK_ADMIN` | Full access across all 7 facilities, edit thresholds, re-seed data, view audit logs |
| Rahul Verma | `rahul.verma@medisync.demo` | `FACILITY_MANAGER` (`FAC-A`) | Read all screens, run Predict, approve/reject/create transfers involving Metro General (`FAC-A`) |
| Anita Singh | `anita.singh@medisync.demo` | `PHARMACIST` (`FAC-B`) | Read all screens; cannot run simulations, change transfers, or edit admin settings |

---

## Quick Start

1. **Start Backend** (from `backend/`):
   ```bash
   python -m uvicorn app.main:app --reload --port 8000
   ```
2. **Start Frontend** (from `frontend/`):
   ```bash
   npm run dev
   ```
   Open `http://127.0.0.1:5173`.

*(First-time install: `pip install -e .` or `pip install pydantic-settings ruff mypy` in `backend/`, and `npm install` in `frontend/`.)*

---

## Verification & Quality Checks

**Backend** (from `backend/`):
- `python -m ruff check app tests`
- `python -m mypy app`
- `python -m pytest -v`

**Frontend** (from `frontend/`, with backend & Vite dev server running for `check:ui`):
- `npx eslint src --max-warnings=0`
- `npx tsc --noEmit`
- `npm run build`
- `npm run check:ui` (Playwright + `axe-core` WCAG A/AA + DOM checks across `1440px`, `390px`, `18px` Large text mode, offline map, and all 3 roles)

---

## Screenshots

| Overview (Desktop) | Overview (Mobile) |
|---|---|
| ![Overview Desktop](docs/screens/overview-desktop.png) | ![Overview Mobile](docs/screens/overview-mobile.png) |
| **Transfers (Map & Nearest Sources)** | **Login (Split Forest Layout)** |
| ![Transfers Map](docs/screens/transfers-desktop.png) | ![Login](docs/screens/login-desktop.png) |
| **Inventory (Table)** | **Predict (Scenario & Scope Impact)** |
| ![Inventory Table](docs/screens/inventory-table-desktop.png) | ![Predict](docs/screens/whatif-desktop.png) |

---

## Assumptions & Limitations

- See [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) for all modeling assumptions.
- **Limitations**: Single-period deterministic transport cost (no multi-stop routing); local SQLite single-node persistence; simulated notifications only.
