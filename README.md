# Smart EV Battery Intelligence

Smart EV Battery Intelligence is an IoT-enabled electric vehicle (EV) battery monitoring and machine-learning analytics platform. Designed to bridge high-frequency IoT telemetry streams with predictive data intelligence, the platform continuously monitors battery pack dynamics, evaluates energy consumption and remaining driving range, flags operational anomalies and confirmed electrical/thermal safety faults, and delivers actionable analytics via an interactive operator dashboard.

---

## One-Click Quickstart (Windows)

To start the complete Smart EV Battery Intelligence platform (Database, Backend API, Frontend Dashboard, and automatic browser launch):

Double-click `start_smart_ev.bat` in the project root, or execute:

```cmd
start_smart_ev.bat
```

To cleanly terminate all running services and containers:

```cmd
stop_smart_ev.bat
```

---

## Architecture Overview

The system is organized as a modular monorepo comprising five core subsystems:

```
                      +-----------------------------+
                      |   EV Battery Telemetry      |
                      |   Simulator (Python CLI)    |
                      +--------------+--------------+
                                     |
                                     | Telemetry Stream (HTTP Ingestion / Batch)
                                     v
                      +-----------------------------+
                      |   Backend Service (FastAPI) |
                      |   - API Ingestion & Query   |
                      |   - Analytics Orchestration |
                      |   - SQLAlchemy 2.0 ORM      |
                      +-------+-------------+-------+
                              |             |
           Timeseries & State |             | Telemetry Data
                              v             v
             +------------------+         +-------------------------------+
             | PostgreSQL DB    |         | ML & Analytics Engine (ml/)   |
             | Persistent Store |         | - Numerical Energy (kWh)      |
             +------------------+         | - Remaining Range Estimation  |
                                          | - Dual Anomaly Detection      |
                                          | - Temperature Forecasting     |
                                          +---------------+---------------+
                                                          |
                                                          | Metrics & Predictions
                                                          v
                                          +-------------------------------+
                                          | Frontend Dashboard            |
                                          | (React + TypeScript + Vite)   |
                                          +-------------------------------+
```

### Component Roles

1. **Simulator (`simulator/`)**: Emulates physical EV battery pack sensors emitting multi-variable telemetry (pack voltage, load current, module temperature, state-of-charge, speed, odometer) with configurable operational scenarios (driving discharge, regenerative charging, idle rest, and dynamic mixed profiles).
2. **Backend Service (`backend/`)**: Built with FastAPI and SQLAlchemy 2.x; validates incoming battery telemetry with strict Pydantic schemas, persists timeseries records to PostgreSQL (with SQLite compatibility for isolated automated tests), orchestrates analytical computations, and exposes RESTful endpoints with CORS and health monitoring.
3. **ML & Analytics (`ml/`)**: Employs Pandas, NumPy, and scikit-learn for causal feature engineering, trapezoidal power-to-energy integration ($\text{kWh}$), remaining driving range estimation with confidence bounds, dual anomaly detection (engineering safety thresholds + Isolation Forest), and chronological battery temperature forecasting benchmarked against a persistence baseline.
4. **Frontend Dashboard (`frontend/`)**: Modern React application powered by TypeScript and Vite; renders real-time telemetry summary cards, battery monitoring charts (voltage, current, power, temperature, SoC), predictive temperature forecasting, energy and range estimation, confirmed safety alerts, and a paginated historical telemetry table.
5. **Automated Verification (`tests/` & `verify_e2e.py`)**: Comprehensive test suite spanning 81 backend pytest tests and 17 frontend Vitest tests (98 total automated tests), plus a live 14-point end-to-end pipeline verification runner.

---

## Directory Structure

```
Smart-EV-Battery-Intelligence/
├── .venv/                 # Python 3.12.5 virtual environment
├── backend/               # FastAPI application, ORM models, schemas, and routes
│   ├── app/
│   │   ├── api/v1/        # API routes (health, telemetry, analytics)
│   │   ├── core/          # Configuration (pydantic-settings) & logging
│   │   ├── db/            # SQLAlchemy 2.0 session, engine, and DeclarativeBase
│   │   ├── models/        # TelemetryRecord ORM model with compound index
│   │   ├── schemas/       # Pydantic schemas (telemetry, health, analytics)
│   │   ├── services/      # Business logic (TelemetryService, HealthService, AnalyticsService)
│   │   └── main.py        # FastAPI application instance, CORS, and lifespan
│   ├── main.py            # Convenience runner script
│   └── requirements.txt   # Backend dependency reference
├── frontend/              # React + TypeScript + Vite dashboard application
│   ├── src/
│   │   ├── components/    # Modular UI components (Header, OverviewCards, Charts, etc.)
│   │   ├── services/      # Typed API client with timeout and error mapping
│   │   ├── types/         # TypeScript interfaces matching backend schemas
│   │   ├── test/          # Vitest & React Testing Library test suites
│   │   └── App.tsx        # Dashboard orchestrator & polling state management
│   ├── index.html         # Single-page application entry point
│   ├── vite.config.ts     # Vite configuration with API reverse proxy
│   └── package.json       # Frontend scripts and pinned dependencies
├── ml/                    # Machine learning models, pipelines, feature engineering
│   ├── validation.py      # Telemetry profiling, cleaning, bound checking, gap detection
│   ├── features.py        # Causal lag and rolling feature engineering (zero lookahead)
│   ├── energy.py          # Trapezoidal numerical power-to-energy integration (kWh)
│   ├── range.py           # Usable energy & empirical/baseline remaining range estimation
│   ├── anomalies.py       # Dual detection: safety thresholds + Isolation Forest
│   ├── forecasting.py     # Ridge pipeline with chronological evaluation vs persistence baseline
│   └── models/            # Serialized model artifacts (.joblib) and metadata JSON
├── simulator/             # IoT battery telemetry simulation engine
│   ├── config.py          # Operational parameters (voltages, capacities, currents)
│   ├── generator.py       # Physics-based synthetic telemetry generator
│   └── runner.py          # CLI runner for pushing batched/single telemetry over HTTP
├── tests/                 # Automated test suite (81 pytest unit and integration tests)
├── verify_e2e.py          # Live end-to-end 14-point pipeline verification runner
├── requirements.txt       # Pinned dependencies (FastAPI, SQLAlchemy, scikit-learn, psycopg)
├── .env.example           # Environment configuration template
├── .gitignore             # Version control exclusions
└── README.md              # Project documentation and roadmap
```

---

## Analytical Methodologies & Physics Conventions

### 1. Power Sign Convention
$$\text{power\_kw} = \frac{\text{voltage} \times \text{current}}{1000.0}$$
- **Current > 0 A (Discharge)**: Power flows out of the battery pack to the vehicle traction motor. $\text{power\_kw} > 0\text{ kW}$.
- **Current < 0 A (Charge / Regen)**: Power flows into the battery pack from external charging or regenerative braking. $\text{power\_kw} < 0\text{ kW}$.
- **Current = 0 A (Idle)**: Battery pack at rest. $\text{power\_kw} = 0\text{ kW}$.
- *Note*: Instantaneous power is the rate of energy flow at time $t$ ($\text{kW}$), distinct from cumulative energy consumption ($\text{kWh}$).

### 2. Numerical Energy Integration
Energy in kilowatt-hours (kWh) is calculated by trapezoidal numerical integration of instantaneous power:
$$E = \int_{t_0}^{t_1} P(t) \, dt \approx \sum_{i=1}^{N} \frac{P_{i-1} + P_i}{2} \times \frac{\Delta t_i}{3600}$$
- **Zero-crossing resolution**: Intervals transitioning across zero power are split at the exact zero crossing to strictly separate discharge energy ($E_{\text{discharge}} \ge 0\text{ kWh}$) from charging energy ($E_{\text{charge}} \ge 0\text{ kWh}$).
- **Gap handling**: Intervals where $\Delta t_i > \text{max\_gap\_seconds}$ (e.g. key-off or parking) are skipped to prevent phantom energy accumulation.

### 3. Remaining Driving Range Estimation
$$E_{\text{usable}} = C_{\text{pack}} \times \frac{\max(0.0, \text{SoC} - \text{Reserve})}{100.0}$$
$$\text{Estimated Range} = \frac{E_{\text{usable}}}{\text{Consumption Rate}}$$
- **Empirical rate**: Derived from recent active driving telemetry ($\Delta E_{\text{discharge}} / \Delta d$).
- **Baseline fallback**: If driving history is $< 1.0\text{ km}$, a documented standard rate ($0.18\text{ kWh/km}$) is applied with an explicit diagnostic note.
- **Uncertainty bounds**: $\pm 15\%$ band representing variations in ambient temperature, HVAC load, and driving terrain.

### 4. Dual Anomaly Detection
- **Engineering Safety Thresholds**: Hard safety violations (over-temp $\ge 55^\circ\text{C}$, under-voltage $< 280\text{V}$, over-voltage $> 430\text{V}$, excessive current, rapid temperature surge $> 0.5^\circ\text{C/s}$).
- **Machine Learning**: `IsolationForest` on multivariate electrical/thermal features (`voltage`, `current`, `battery_temperature`, `power`) flagging statistical outliers.
- An operational anomaly is clearly distinguished from a confirmed safety fault (`is_fault: bool`).

### 5. Temperature Forecasting & Baselines
- **Model**: `Pipeline(StandardScaler, Ridge(alpha=1.0))` using causal lag and rolling features.
- **Evaluation**: Strict chronological split (first 80% train, last 20% test); prevents future data leakage.
- **Benchmarking**: Explicitly evaluated against a **Persistence Baseline** ($\hat{T}_{t+H} = T_t$).

---

## API Endpoints Summary

Interactive Swagger UI documentation is available at `/docs` and ReDoc at `/redoc`.

| Method | Endpoint | Query / Body Parameters | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | None | Root health check reporting API status and database connectivity | 200 |
| `GET` | `/api/v1/health` | None | Versioned health check reporting API and database status | 200 |
| `POST` | `/api/v1/telemetry` | JSON `TelemetryCreate` | Ingest single validated telemetry record & compute power | 201, 409, 422 |
| `POST` | `/api/v1/telemetry/batch` | JSON `TelemetryBatchCreate` | Ingest batch of telemetry records (max 500) with duplicate reporting | 201, 400, 422 |
| `GET` | `/api/v1/telemetry/latest` | `vehicle_id` (optional) | Retrieve most recent recorded telemetry record | 200, 404 |
| `GET` | `/api/v1/telemetry` | `vehicle_id`, `start_time`, `end_time`, `page`, `page_size` | Query historical telemetry with pagination and time filters | 200, 400 |
| `POST` | `/api/v1/analytics/temperature-forecast` | JSON `{ vehicle_id, horizon_steps }` | Forecast battery temperature H steps ahead vs persistence baseline | 200, 400, 500 |
| `GET` | `/api/v1/analytics/energy-summary` | `vehicle_id`, `start_time`, `end_time`, `max_gap_seconds` | Integrated discharge, charge, and net energy (kWh) over time range | 200, 400, 404 |
| `GET` | `/api/v1/analytics/remaining-range` | `vehicle_id`, `pack_capacity_kwh`, `window_minutes` | Remaining driving range (km) with usable kWh and $\pm 15\%$ uncertainty | 200, 500 |
| `POST` | `/api/v1/analytics/anomalies` | JSON `{ vehicle_id }` | Scan telemetry for safety threshold breaches and statistical outliers | 200, 400, 500 |

---

## System Requirements & Prerequisites

- **Operating System**: Windows (PowerShell) / Linux / macOS
- **Python**: 3.12.5 (virtual environment recommended: `.venv`)
- **Node.js**: 24.16+ & **npm**: 11.13+
- **Database**: PostgreSQL 16 (via Docker or native service)
- **Git**: 2.40+

---

## Complete Step-by-Step Run Instructions

### 1. Database Setup (PostgreSQL via Docker)

Start a local PostgreSQL 16 container (recommended):

```powershell
docker run --name smart-ev-postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_USER=postgres -e POSTGRES_DB=smart_ev_battery -p 5432:5432 -d postgres:16-alpine
```

Verify that the database is accepting connections:
```powershell
docker exec smart-ev-postgres pg_isready -U postgres
```

Configure your local `.env` file (copied from `.env.example`):
```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/smart_ev_battery
```

Initialize database tables:
```powershell
& ".\.venv\Scripts\python.exe" -c "from backend.app.db.session import engine; from backend.app.db.base import Base; import backend.app.models; Base.metadata.create_all(bind=engine); print('Database initialized successfully.')"
```

### 2. Start the FastAPI Backend Server

```powershell
& ".\.venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Verify health at: [http://localhost:8000/health](http://localhost:8000/health) or explore API docs at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. Run the Telemetry Simulator

Generate and push synthetic battery telemetry to the live backend:

- **Batch ingestion (60 records in mixed driving/charging scenario)**:
  ```powershell
  & ".\.venv\Scripts\python.exe" -m simulator.runner --vehicle-id SIM-EV-001 --count 60 --mode mixed --batch-size 30
  ```

- **Driving discharge scenario**:
  ```powershell
  & ".\.venv\Scripts\python.exe" -m simulator.runner --vehicle-id SIM-EV-001 --count 40 --mode driving
  ```

- **Charging scenario**:
  ```powershell
  & ".\.venv\Scripts\python.exe" -m simulator.runner --vehicle-id SIM-EV-001 --count 30 --mode charging
  ```

- **Single-record ingestion mode**:
  ```powershell
  & ".\.venv\Scripts\python.exe" -m simulator.runner --vehicle-id SIM-EV-001 --count 10 --single
  ```

### 4. Start the React Frontend Dashboard

In a new terminal window:

```powershell
cd frontend
npm install
npm run dev
```

Open your browser to [http://localhost:5173](http://localhost:5173) (or port 5174 if 5173 is occupied). The dashboard connects via Vite's proxy directly to the FastAPI backend.

### 5. Execute Full Automated Test Suite

- **Run all 81 Python backend & ML tests**:
  ```powershell
  & ".\.venv\Scripts\python.exe" -m pytest -v
  ```

- **Run all 17 React & Vitest frontend tests**:
  ```powershell
  cd frontend
  npm test -- --run
  ```

- **Build frontend for production**:
  ```powershell
  cd frontend
  npm run build
  ```

### 6. Run the Live End-to-End Verification Runner

With PostgreSQL and the backend server running, execute the 14-point live pipeline verification:

```powershell
& ".\.venv\Scripts\python.exe" verify_e2e.py
```

---

## Data Provenance & Limitations Notice

> [!IMPORTANT]
> **Data Integrity Statement**:
> No physical EV hardware was connected and no private vehicle fleet data was scraped. All telemetry records and model benchmarks are produced using the **physics-based synthetic telemetry simulator** (`simulator/`).
>
> - **Synthetic Scope**: Telemetry signals (voltage, current, temperature, SoC, speed) conform to realistic physical bounds and differential equations, but do not capture complex electrochemical degradation phenomena (e.g. lithium plating, SEI layer growth, or internal micro-shorting).
> - **Evaluation Metrics**: Regression errors (MAE, RMSE) and Isolation Forest scores reflect simulation physics; field testing against empirical fleet logs is necessary prior to production automotive deployment.
> - **State of Health (SoH)**: Battery cell capacity loss and cycle degradation modeling are intentionally excluded because physical cycling laboratory labels are required for authentic SoH calibration.

---

## CSV Telemetry Ingestion & Data Sources

The platform supports importing external battery test bench and on-vehicle data via CSV uploads (`POST /api/v1/telemetry/upload-csv`).

### Supported CSV Format & Column Aliases
The CSV parser automatically normalizes column names using flexible case-insensitive aliases:

| Standard Field | Supported Header Aliases | Required | Notes |
| :--- | :--- | :--- | :--- |
| **`timestamp`** | `timestamp`, `timestamp (utc)`, `timestamp_utc`, `datetime`, `time`, `ts`, `iso_timestamp` | Yes | Parsed and standardized to UTC ISO 8601. |
| **`voltage`** | `voltage`, `voltage (v)`, `voltage_v`, `pack_voltage`, `battery_voltage`, `v_pack`, `volts`, `v` | Yes | Pack voltage in Volts ($>0\text{V}$). |
| **`current`** | `current`, `current (a)`, `current_a`, `pack_current`, `battery_current`, `i_pack`, `amps`, `a` | Yes | Load current in Amperes ($>0$ discharge, $<0$ charge). |
| **`battery_temperature`** | `battery_temperature`, `temperature`, `temperature (c)`, `temperature_c`, `temp`, `temp_c`, `cell_temperature`, `batt_temp` | Yes | Pack temperature in °C ($-50^\circ\text{C}$ to $120^\circ\text{C}$). |
| **`soc`** | `soc`, `soc (%)`, `state_of_charge`, `state_of_charge (%)`, `soc_pct`, `battery_soc` | Yes | State of Charge percentage ($0.0\%$ to $100.0\%$). |
| **`speed`** | `speed`, `speed (km/h)`, `speed_kmh`, `ground_speed`, `vehicle_speed`, `velocity` | No | Vehicle speed in km/h. Defaults to `0.0` if omitted (e.g. bench tests). |
| **`odometer`** | `odometer`, `odometer (km)`, `odometer_km`, `distance`, `odo` | No | Optional cumulative distance traveled in km. |
| **`ambient_temperature`** | `ambient_temperature`, `ambient_temperature (c)`, `ambient_temp`, `outside_temp` | No | Optional ambient air temperature in °C. |
| **`vehicle_id`** | `vehicle_id`, `vehicle`, `vehicle_name`, `pack_id`, `battery_id`, `device_id` | No | Overridden if `vehicle_id` parameter is specified during upload. |

### Ingestion Safety & Integrity
* **Deterministic Power Calculation**: Instantaneous power ($kW$) is computed automatically via $P = \frac{V \times I}{1000.0}$. External power columns in the CSV are ignored to prevent fabricated or inconsistent power metrics.
* **Row-Level Error Isolation**: Malformed, empty, or unparseable lines are logged in diagnostic error summaries and do not prevent valid rows from importing.
* **Batch Ingestion & Deduplication**: Records are committed in chunks through nested transactions (`db.begin_nested()`), skipping exact `(vehicle_id, timestamp)` duplicates.
* **Vehicle Profile Sync**: If an unknown vehicle ID is uploaded, a minimal vehicle profile identity is registered without fabricating unknown pack capacity or voltage thresholds.

---

## Development Milestones & Completion Status

| Milestone | Phase | Scope | Status |
| :--- | :--- | :--- | :--- |
| **M1** | **Project Foundation** | Monorepo scaffolding, environment verification, git initialization, configuration templates | **Completed** |
| **M2** | **Backend & Telemetry Pipeline** | FastAPI REST API, SQLAlchemy 2.0 ORM, Pydantic validation, power calculations, duplicate handling | **Completed** |
| **M3** | **ML & Battery Analytics** | Numerical energy (kWh), remaining range estimation, dual anomaly detection, temperature forecasting | **Completed** |
| **M4** | **Frontend Dashboard** | React + TypeScript + Vite UI with real-time telemetry streaming, battery charts, and alert feeds | **Completed** |
| **M5** | **Integration & E2E Testing**| PostgreSQL database integration, simulator runner CLI, live end-to-end verification, 98 passing tests | **Completed** |
