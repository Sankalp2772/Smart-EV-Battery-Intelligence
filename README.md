# Smart EV Battery Intelligence & Electric Buggy Thermal Platform

**Smart EV Battery Intelligence** is an end-to-end **IoT, Machine Learning, Physics-Informed Thermal Forecasting, and Agentic AI** platform built for electric vehicles and electric buggies.

It connects live ESP32 hardware telemetry (via **HiveMQ Cloud MQTT**) and historical battery logs (**CSV / XLS / XLSX**) to a **FastAPI** backend, **XGBoost + Lumped Thermal Physics** forecasting engine, **Dynamic Safe Current** recommender, and a **LangGraph Autonomous Pit-Crew Thermal Triage Agent** with Human-in-the-Loop (HITL) approval.

---

## Why This Project Exists (In Plain English)

When testing an electric vehicle or electric buggy battery pack on a bench or track:
1. **Temperature rises slowly, but damage happens fast:** By the time a driver notices a hot pack, cell temperatures may already be approaching warning (`45°C`) or critical (`55°C`) limits.
2. **Raw alerts are noisy:** Threshold rules fire multiple separate warnings (`high_current`, `rapid_temp_rise`, `excessive_sensor_delta`) without explaining *why* — e.g., whether the pack is genuinely overheating from $I^2R$ load or whether a single thermistor wire came loose.
3. **Messy hardware logs:** Real BMS/logger CSVs often have unit-suffixed headers (`Voltage (V)`, `Temperature (C)`), sparse startup rows, or missing current channels.

This platform solves all three: it **monitors live telemetry**, **predicts battery temperature 5, 10, 15, and 20 minutes ahead**, **calculates the exact safe maximum discharge current**, **audits messy CSV/Excel logs**, and uses an **Autonomous Pit-Crew AI Agent** to correlate alerts, run what-if simulations, and propose verified actions for human sign-off.

---

## System Architecture

```mermaid
flowchart LR
    ESP["ESP32 / Buggy Sensors<br/>(bajacar/motor/#)"] -->|TLS MQTT| HIVEMQ["HiveMQ Cloud Broker"]
    CSV["Historical Logs<br/>(CSV / XLS / XLSX)"] -->|Upload & Map| API

    HIVEMQ -->|Paho MQTT Ingestion| API["FastAPI Backend<br/>(backend/app/)"]
    API -->|Time-Series & Audit| DB[("PostgreSQL / TimescaleDB<br/>(SQLite fallback)")]

    subgraph Engines ["Intelligence & Safety Engines"]
        ML["XGBoost + Physics<br/>5/10/15/20m Forecaster"]
        CURR["Dynamic Safe Current<br/>Recommender"]
        ALERT["Predictive & Sensor<br/>Alert Engine"]
        AGENT["LangGraph Pit-Crew<br/>Thermal Triage Agent"]
    end

    API --> ML & CURR & ALERT
    ALERT -->|Warning / Critical / Sensor Fault| AGENT
    AGENT <-->|Tool Calls + HITL Checkpoint| DB

    API -->|REST + WebSocket /ws/telemetry| UI["React + TypeScript + Recharts<br/>Motorsports Engineering UI"]
```

---

## Autonomous Pit-Crew Thermal Triage Agent (LangGraph + HITL)

Unlike basic `if/else` alerts or chatbots, the **Pit-Crew Thermal Triage Agent** ([triage_graph.py](backend/app/agents/triage_graph.py), [tools.py](backend/app/agents/tools.py)) runs a **stateful, self-critiquing LangGraph workflow** grounded strictly in deterministic Python tools:

```mermaid
flowchart TD
    TRIG["Trigger: Live Alert (Auto) or Engineer Click"] --> N1["1. gather_context<br/>Telemetry window, alerts, +10m drift audit, feedback memory"]
    N1 --> N2["2. diagnose_and_simulate<br/>Root-cause classification + What-If current sweep (5/10/15/20m)"]
    N2 --> N3["3. self_critique<br/>Verifies 20m safety margins, drift MAE >= 2°C, & feedback"]
    N3 -->|"'refine' (needs tighter 20m cap or wider drift margin)"| N2
    N3 -->|"'finalize' (verified)"| N4["4. synthesize_proposal<br/>Groq LLaMA 3.3 / Gemini / OpenAI or offline deterministic brief"]
    N4 --> HITL{"HITL Gate: awaiting_approval<br/>(Stored in AgentTriageRun)"}
    HITL -->|Approve| APP["Acknowledge linked alerts + log audit note"]
    HITL -->|Re-run with Feedback| N1
    HITL -->|Reject| REJ["Keep alerts active + log engineer override"]
```

### Key Agentic Guardrails
- **Zero Hallucinated Physics:** All temperatures, drift MAE, and safe current caps are computed deterministically in Python (`simulate_physics_temperature`, `recommend_safe_discharge_current`).
- **Root-Cause Separation:** Distinguishes `electrical_heating` ($I^2R$ load), `cooling_bottleneck` (low-speed airflow stall), `sensor_fault` (thermistor spread under moderate load), `telemetry_gap`, and `nominal`.
- **Advisory-Only Hardware Safety:** Never sends automatic throttle-cut MQTT commands or overrides BMS protections.
- **Offline Resilience:** Works with **Groq (`llama-3.3-70b-versatile`)**, **Gemini**, or **OpenAI** when configured in `.env`, and falls back cleanly to `deterministic_reflective` mode offline.

---

## Core Platform Capabilities

| Module | What It Does | Key Files |
|---|---|---|
| **Auth & Profiles** | JWT + Argon2 auth (`register`, `login`, `forgot-password`, `reset-password`), multi-pack `BatteryProfile` specs (series/parallel, electrical & thermal limits, cooling config). | [auth.py](backend/app/api/buggy/auth.py), [batteries.py](backend/app/api/buggy/batteries.py) |
| **HiveMQ Live MQTT + WS** | Backend-only TLS MQTT client subscribing to `bajacar/motor/#`, configurable battery temp topics (`battery_temp_1..3`), never mistaking `motor_temp`/`ctrl_temp` for pack temp, plus `/ws/telemetry` push. | [hivemq_manager.py](backend/app/mqtt/hivemq_manager.py), [mqtt_routes.py](backend/app/api/buggy/mqtt_routes.py) |
| **Thermal Prediction Engine** | Hybrid lumped thermal physics ($C_{th}\frac{dT}{dt} = I^2 R - h(T - T_{amb})$) + **XGBoost** 5/10/15/20m forecasting with chronological validation (MAE, RMSE, R²). | [thermal_engine.py](backend/app/prediction/thermal_engine.py) |
| **Safe Current Engine** | Simulates candidate discharge currents against thermal + BMS + power limits to recommend maximum safe continuous current (`A`). | [current_recommender.py](backend/app/thermal/current_recommender.py) |
| **Historical CSV / Excel Lab** | Parses `.csv`, `.xls`, `.xlsx` (including sparse startup rows & unit-suffixed headers like `Voltage (V)`), interactive column mapping, aggressiveness score (0–100), and Markdown reports. | [historical_analyzer.py](backend/app/analysis/historical_analyzer.py), [analysis_routes.py](backend/app/api/buggy/analysis_routes.py) |
| **Legacy `/api/v1` & 2-Page Lab** | Preserved `/api/v1/*` telemetry, SoH, BMS power limit, and `/lab` Simulation vs. Live Integration views. | [analytics.py](backend/app/api/v1/endpoints/analytics.py), [TwoPageLabApp.tsx](frontend/src/TwoPageLabApp.tsx) |

---

## Frontend Pages (`frontend/src/pages/`)

- **`/login`, `/register`, `/forgot-password`** — Engineer authentication ([AuthPages.tsx](frontend/src/pages/AuthPages.tsx))
- **`/dashboard`** — Main Engineering Overview + live Pit-Crew Agent Brief ([DashboardAndLivePages.tsx](frontend/src/pages/DashboardAndLivePages.tsx))
- **`/live`** — Real-time WebSocket telemetry & Recharts graphs (`1m / 5m / 15m / 30m / Session`) ([DashboardAndLivePages.tsx](frontend/src/pages/DashboardAndLivePages.tsx))
- **`/predictions`** — 5/10/15/20m thermal forecasts, model metrics, and safe current advisory ([PredictionAndAlertsPages.tsx](frontend/src/pages/PredictionAndAlertsPages.tsx))
- **`/alerts`** — Predictive & immediate safety alerts with **"Diagnose with Agent"** ([PredictionAndAlertsPages.tsx](frontend/src/pages/PredictionAndAlertsPages.tsx))
- **`/triage`** — **Pit-Crew AI Triage Console** with What-If matrix, LangGraph tool trace, forecast drift audit, and HITL Approve/Reject/Feedback Re-run ([AgentTriagePage.tsx](frontend/src/pages/AgentTriagePage.tsx))
- **`/upload`, `/historical`, `/sessions/:id`** — CSV/Excel upload, column mapper, and session analytics ([HistoricalPages.tsx](frontend/src/pages/HistoricalPages.tsx))
- **`/batteries`, `/battery-setup`, `/mqtt`, `/model`, `/settings`** — Pack profiles, HiveMQ TLS config + simulator burst, XGBoost training ([BatteryConfigPages.tsx](frontend/src/pages/BatteryConfigPages.tsx), [SystemPages.tsx](frontend/src/pages/SystemPages.tsx))

---

## Quickstart

### 1. Local Development (Backend + Frontend)
```powershell
# Backend (uses .venv, auto-falls back to smart_ev_battery.db if PostgreSQL is offline)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Frontend (in another terminal)
npm --prefix frontend run dev -- --host 0.0.0.0 --port 5173
```
Open `http://localhost:5173` (API docs at `http://127.0.0.1:8000/docs`).

### 2. Docker Compose (PostgreSQL + Backend + Frontend)
```bash
cp .env.example .env
docker compose up --build
```

### 3. Optional Environment Variables (`.env`)
- `HIVEMQ_HOST`, `HIVEMQ_USERNAME`, `HIVEMQ_PASSWORD` — HiveMQ Cloud TLS credentials (kept strictly backend-only).
- `GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY` — Optional LLM key for natural-language synthesis in the Pit-Crew Triage Agent (works offline without any key).

---

## Automated Testing

- **Backend (`pytest`):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest
  ```
  Verified: **`140 passed, 4 skipped`** (`tests/test_postgres_integration.py` skips automatically when local PostgreSQL is not running).
- **Frontend (`tsc && vite build` + `Vitest`):**
  ```powershell
  npm --prefix frontend run build
  npm --prefix frontend test -- --run --pool=forks --poolOptions.forks.minForks=1 --poolOptions.forks.maxForks=2
  ```
  Verified: **`14 test files passed, 38 tests passed`**.

---

## Known Limitations & Real-World Validation Notes
- **Battery Temperature Sensors:** `bajacar/motor/` must explicitly publish pack temperature topics (`battery_temp` / `battery_temp_1..3`); `motor_temp` and `ctrl_temp` are never substituted for battery temperature.
- **Physics & ML Calibration:** Default thermal parameters (`R_internal`, `C_th`, `h`) are provisional until calibrated against real bench/track test logs for your specific cell pack, and XGBoost accuracy improves as more labeled multi-sensor sessions are uploaded and trained.
