# MediSync Execution Plan

- **P1 — Backend Skeleton, Config, Schemas & Seed**: `config.py`, `core/utils.py`, SQLite models, `schemas.py`, deterministic seed (6-8 facilities, 15-25 medicines, 365d history, batches, canonical X/Y/Z scenario). *Accept*: DB seeds cleanly; `pytest` runs; `ruff`/`mypy` pass.
- **P2 — Forecast & Stockout Prediction**: Holt-Winters / ETS + moving-average fallback, prediction intervals, 30d backtest MAPE, days-of-cover, stockout date & risk tiering. *Accept*: unit tests pass for fallback & stockout math.
- **P3 — Expiry Intelligence & Redistribution**: FEFO batch projection, at-risk value ranking, SciPy `linprog` min-cost transfer solver (donor safety floor, expiry feasibility, distance & vehicle capacity). *Accept*: unit tests pass for FEFO, expiry & solver constraints.
- **P4 — Procurement, Explainability & REST API**: Pack-rounded procurement netting out transfers, structured facts JSON + template + validated Gemini rephrase, all `/api/v1/*` routes, approval audit log, scenario simulator. *Accept*: Medicine X integration test + lint/typecheck pass.
- **P5 — Frontend App**: Vite + React + TS + Tailwind + Recharts + TanStack Query, OpenAPI TS types, shared `DataTable`/`KpiCard`/`RiskBadge`/`Chart`, Dashboard, Detail, Redistribution, Procurement, Simulator. *Accept*: `tsc` + `eslint` + build pass.
- **P6 — Demo Mode, Docs & Polish**: Step-by-step Medicine X demo walkthrough, `.env.example`, `Makefile`, 1-page `README.md` with Mermaid diagram & 2-min demo script, full verification. *Accept*: all backend tests, linters, frontend build pass.
