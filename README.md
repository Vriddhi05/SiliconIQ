# SiliconIQ

**GPU Lifecycle Intelligence & Asset Decision Engine** is an independent engineering prototype for inspecting GPU telemetry, exploring degradation signals, evaluating lifecycle choices, and creating tamper-evident diagnostic records. It is an independent project and is not affiliated with Upvalue Tech.

> **Prototype boundary:** the bundled fleet and model evaluation use deterministic synthetic data. Synthetic results demonstrate software behavior and reproducibility. They do not establish real-world GPU failure prediction accuracy. Passports are experimental diagnostic records, not accredited hardware certifications.

## What is implemented

- A seeded fleet digital twin with seven operating scenarios, four GPU model profiles, 30 days of hourly records, and explicit simulation labels.
- Optional NVIDIA NVML discovery via `nvidia-ml-py`. Unsupported device metrics are returned as `null`; absent hardware falls back to the seeded simulation and is called out in the UI.
- A transparent health heuristic with available evidence, completeness, confidence, diagnostic rules, and suggested inspections.
- Baseline-to-recent degradation comparisons and a synthetic RUL experiment with an asset-identity holdout, ridge regression, baseline MAE, and broad prediction intervals.
- Assumption-driven residual value scenarios, ranked lifecycle alternatives, energy-price sensitivity, and an explicitly bounded sustainability scenario.
- SHA-256 evidence records and Ed25519 passport signing and verification, backed by local SQLite.
- Twelve route workspaces, actual filters, asset selection, JSON exports, scenario controls, and responsive layouts.

## Workspace preview

The captures below were taken from the running application with Playwright. The screenshot index includes desktop and mobile captures for all twelve workspaces.

![SiliconIQ fleet overview at desktop width](docs/screenshots/fleet-overview-desktop-chrome.png)

[View the mobile fleet overview](docs/screenshots/fleet-overview-mobile-chrome.png) · [Browse all screenshots](docs/screenshots/README.md)

## Architecture

```mermaid
flowchart LR
  Browser[Next.js TypeScript workspace] -->|JSON API| API[FastAPI]
  API --> Twin[Seeded digital twin]
  API --> Health[Health and degradation services]
  API --> Models[Synthetic RUL experiment]
  API --> Decisions[Valuation and lifecycle services]
  API --> Sign[SHA-256 and Ed25519 passport]
  API --> SQLite[(SQLite evidence and scenario log)]
  API -. optional .-> NVML[NVIDIA NVML collector]
```

See [`docs/architecture.md`](docs/architecture.md), [`docs/health-scoring.md`](docs/health-scoring.md), [`docs/model-evaluation.md`](docs/model-evaluation.md), [`docs/valuation-methodology.md`](docs/valuation-methodology.md), [`docs/security.md`](docs/security.md), and [`docs/demo-guide.md`](docs/demo-guide.md).

## Local development

### API

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn siliconiq.app:app --reload --port 8000
```

The API initializes a local SQLite file on startup. API schema: <http://localhost:8000/docs>. Readiness: <http://localhost:8000/api/readyz>. To apply the schema revision explicitly, from `backend/` run `alembic -c alembic.ini upgrade head`; the migration is idempotent with startup table creation.

### Web application

```powershell
cd frontend
npm ci
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000/api"
npm run dev
```

Open <http://localhost:3000>. The fleet view is `/` and the twelve workspaces are `/fleet`, `/assets`, `/diagnostics`, `/degradation`, `/rul`, `/valuation`, `/lifecycle`, `/sustainability`, `/passports`, `/scenarios`, `/evidence`, and `/docs`.

### Docker Compose

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The API is exposed on port 8000, the web app on port 3000, and signing key / SQLite state live in the `siliconiq_data` named volume. Set `CORS_ORIGINS`, `SILICONIQ_SEED`, and `NEXT_PUBLIC_API_URL` for the target environment. The client API URL is compiled into the Next.js bundle during its build.

## Tests and quality checks

```powershell
$env:PYTHONPATH = "backend"
pytest backend/tests -q
cd frontend
npm run typecheck
npm run lint
npm run build
npx playwright install chromium
npm run test:e2e
```

Automated backend coverage targets deterministic simulation, evidence completeness, grade boundaries, degradation, RUL reproducibility, valuation, lifecycle ranking, sustainability, API validation, persistence, and tamper rejection. Playwright covers all twelve routes at desktop and mobile widths, checks document overflow, exercises filtering and diagnostic inspection, recalculates assumptions, runs and exports a scenario, and verifies both valid and tampered passports. The screenshot run writes real browser captures under `docs/screenshots/`.

## Method notes

### Collection and simulation

Hardware discovery probes NVML at request time. Simulation data is deterministic with respect to the configured seed and uses a fixed UTC timestamp anchor. Each synthetic record remains explicitly marked `simulation`; it is never merged with hardware readings. Fields the NVML driver does not support return `null`.

### Health and degradation

Health contributions currently cover thermal stability, ECC memory errors, performance index, and power efficiency. Missing measurements are omitted from the average, reduce completeness, and lower the confidence label. Under 75% evidence completeness the condition is reported as insufficient evidence. Rules and suggested inspections accompany the score. Trend comparison contrasts the first and second halves of the history with documented heuristic thresholds. This is a screening signal, not a causal diagnosis.

### RUL experiment

The lab generates 120 synthetic assets, holds out every fifth asset identity, fits a standardized scikit-learn ridge model on the remaining synthetic cohort (with a deterministic dependency-free fallback for offline smoke checks), and compares mean absolute error with a simple age-only baseline. Prediction intervals use 1.96 times held-out residual standard deviation; they are not validated or calibrated for real assets. The API returns the executed MAE values and supports downloading its evaluation JSON.

### Valuation and lifecycle

The reference amount starts from the simulator's illustrative acquisition-price assumption. Depreciation, condition, performance retention, repair allowance, resale expense, and market uncertainty produce low/base/high estimates. These are not market quotes. Lifecycle scores are transparent USD-equivalent scenario scores using energy price, operating hours, failure-risk heuristic, replacement and disposition allowances. Their ordering is sensitive to assumptions; low-health/high-risk recommendations request human review.

### Sustainability

Energy assumes a 55% average utilization factor, 12 hours/day, and a configurable grid intensity. The illustrative avoided embodied-carbon amount is a parameter, not a certified product footprint. The estimate compares operational energy during the extension period against that avoided embodied assumption and excludes facility overhead, transport, repair parts, and end-of-life processing.

## Data and API

Key routes: `GET /api/assets`, `GET /api/assets/{id}/diagnostic`, `GET /api/assets/{id}/degradation`, `GET /api/rul`, `GET|POST /api/assets/{id}/valuation`, `GET /api/assets/{id}/lifecycle`, `GET /api/assets/{id}/sustainability`, `POST /api/scenarios/run`, `POST /api/passports`, `POST /api/passports/verify`, `GET /api/evidence`, `GET /api/audit`, `GET /api/system`, and `GET /api/readyz`.

The local SQLite schema stores content-hashed evidence and scenario runs. An Alembic migration is included under `backend/migrations`. The live app also applies idempotent table creation at startup. The fleet itself is regenerated from the configured seed on process start; telemetry rows are not persisted as a production inventory system.

## Security and privacy

The prototype performs no account authentication or role-based access control. Keep it on a trusted local network. CORS is restricted to configured origins; inputs have Pydantic bounds; identifiers are matched against the generated fleet; SQLite queries are parameterized. The Ed25519 private key is generated locally and stored under `.data/` by default. Back it up securely if passport verification across deployments is needed. No telemetry is sent to an external service by this code. The bundled frontend uses local system fonts.

See [`docs/security.md`](docs/security.md) for boundaries. This prototype usage term means no operational warranty: review the MIT license for the exact software license.

## Limitations and next work

- No NVIDIA hardware was available in the implementation environment, so NVML readings have not been verified on a physical GPU.
- No real fleet, repair, resale, energy, or embodied-carbon dataset is bundled.
- RUL results use synthetic labels and have no demonstrated predictive validity on production hardware.
- SQLite is intended for local demonstration, not concurrent fleet ingestion at scale.
- There is no authentication, multi-user tenancy, role separation, background job queue, or production deployment.
- A full database-backed, multi-user production deployment is not included.

## License

MIT. See [`LICENSE`](LICENSE).
